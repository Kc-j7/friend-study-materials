"""Word97 .doc text extraction: FIB + piece table + CHPX."""
import struct, sys
sys.path.insert(0, __file__.rsplit('/',1)[0])
from probe import OLE

SPRA_LEN = {0:1, 1:1, 2:2, 3:4, 4:2, 5:2, 7:3}

def parse_sprms(buf):
    """Yield (sprm, operand_bytes)."""
    i = 0
    n = len(buf)
    while i + 1 < n:
        sprm = struct.unpack_from('<H', buf, i)[0]
        i += 2
        spra = (sprm >> 13) & 7
        if spra == 6:
            if sprm in (0xD608, 0xD606, 0xD609):
                # variable with 2-byte length for table sprms
                ln = struct.unpack_from('<H', buf, i)[0]; i += 2
            else:
                ln = buf[i] if i < n else 0; i += 1
        else:
            ln = SPRA_LEN.get(spra, 0)
        yield sprm, buf[i:i+ln]
        i += ln

class Doc:
    def __init__(self, path):
        self.data = open(path, 'rb').read()
        self.ole = OLE(self.data)
        self.wd = self.ole.get('WordDocument')
        if self.wd is None:
            raise ValueError('no WordDocument')
        self.flags = struct.unpack_from('<H', self.wd, 10)[0]
        self.nfib = struct.unpack_from('<H', self.wd, 2)[0]
        self.ccp_text = struct.unpack_from('<I', self.wd, 0x4C)[0]
        self.tbl_name = '1Table' if (self.flags & 0x0200) else '0Table'
        self.tbl = self.ole.get(self.tbl_name) or b''
        self.fcClx, self.lcbClx = struct.unpack_from('<II', self.wd, 0x01A2)
        self.fcPlcBteChpx, self.lcbPlcBteChpx = struct.unpack_from('<II', self.wd, 0x00FA)
        self._pieces()
        self._fkp_cache = {}

    # ---- piece table ----
    def _pieces(self):
        clx = self.tbl[self.fcClx:self.fcClx+self.lcbClx]
        p = 0
        while p < len(clx) and clx[p] == 0x01:
            cb = struct.unpack_from('<H', clx, p+1)[0]
            p += 3 + cb
        if p >= len(clx) or clx[p] != 0x02:
            raise ValueError('bad Clx at %d (byte %r)' % (p, clx[p:p+4]))
        lcb = struct.unpack_from('<I', clx, p+1)[0]
        plc = clx[p+5:p+5+lcb]
        n = (lcb - 4) // 12
        cps = list(struct.unpack_from('<%dI' % (n+1), plc, 0))
        off = 4 * (n + 1)
        self.pieces = []
        for i in range(n):
            pcd = plc[off + 8*i: off + 8*i + 8]
            fc = struct.unpack_from('<I', pcd, 2)[0]
            comp = bool(fc & 0x40000000)
            fcv = fc & 0x3FFFFFFF
            if comp:
                fcv //= 2
            self.pieces.append({'cp0': cps[i], 'cp1': cps[i+1], 'fc': fcv, 'comp': comp})

    def text_and_fcs(self):
        out = []
        for pc in self.pieces:
            a, b = pc['cp0'], pc['cp1']
            if pc['comp']:
                raw = self.wd[pc['fc']: pc['fc'] + (b - a)]
                for k, byte in enumerate(raw):
                    out.append((chr(byte) if byte >= 32 or byte in (9, 10, 11, 12, 13, 7, 1, 19, 20, 21, 30, 31) else chr(byte), pc['fc'] + k))
            else:
                raw = self.wd[pc['fc']: pc['fc'] + 2*(b-a)]
                for k in range(b - a):
                    out.append((raw[2*k:2*k+2].decode('utf-16-le', 'replace'), pc['fc'] + 2*k))
        return out[:self.ccp_text]

    # ---- CHPX ----
    def _fkps(self):
        plc = self.tbl[self.fcPlcBteChpx: self.fcPlcBteChpx + self.lcbPlcBteChpx]
        n = (self.lcbPlcBteChpx - 4) // 8
        out = []
        for i in range(n):
            pn = struct.unpack_from('<I', plc, 4*(n+1) + 4*i)[0]
            pn &= 0x003FFFFF
            off = pn * 512
            page = self.wd[off:off+512]
            out.append(page)
        return out

    def chpx_at(self, fc):
        if not hasattr(self, '_pages'):
            self._pages = self._fkps()
        for page in self._pages:
            if len(page) < 8:
                continue
            crun = page[511]
            if crun == 0 or crun > 100:
                # derive from rgb area heuristic: rgfc occupies 4*(crun+1)
                continue
            rgfc = struct.unpack_from('<%dI' % (crun+1), page, 0)
            if not (rgfc[0] <= fc < rgfc[-1]):
                continue
            for i in range(crun):
                if rgfc[i] <= fc < rgfc[i+1]:
                    off = page[4*(crun+1) + i] * 2
                    cb = page[off]
                    grp = page[off+1: off+1+cb] if cb else b''
                    return grp
        return b''

    def chpx_sprms(self, fc):
        return list(parse_sprms(self.chpx_at(fc))) if self.chpx_at(fc) else []

def dump(path, limit=0):
    d = Doc(path)
    print('nFib=%d flags=0x%04x tbl=%s ccpText=%d pieces=%d' % (d.nfib, d.flags, d.tbl_name, d.ccp_text, len(d.pieces)))
    print('fcClx=%d lcbClx=%d fcChpx=%d lcb=%d' % (d.fcClx, d.lcbClx, d.fcPlcBteChpx, d.lcbPlcBteChpx))
    tf = d.text_and_fcs()
    print('chars', len(tf))
    txt = ''.join(c for c, _ in tf)
    print('ctl chars:', {hex(ord(c)): txt.count(c) for c in set(txt) if ord(c) < 32})
    # anchor info
    anch = [(i, fc) for i, (c, fc) in enumerate(tf) if c == '\x01']
    print('anchors(\\x01)=', len(anch))
    for i, fc in anch[:12]:
        sp = d.chpx_sprms(fc)
        info = []
        for sprm, op in sp:
            if sprm == 0x6A03:
                info.append('PIC=%d' % struct.unpack_from('<I', op, 0)[0])
            elif sprm in (0x0802, 0x080A, 0x0806):
                info.append('F%04X=%d' % (sprm, op[0] if op else -1))
            elif sprm == 0x2A48:
                info.append('ISS=%d' % (op[0] if op else -1))
        print('  anchor cp=%d fc=%d %s' % (i, fc, ' '.join(info) or 'no-sprm'))
    if limit:
        print(repr(txt[:limit]))

if __name__ == '__main__':
    dump(sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 0)
