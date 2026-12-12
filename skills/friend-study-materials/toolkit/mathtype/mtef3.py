# -*- coding: utf-8 -*-
"""MTEF v3 (Equation Editor 3.x) parser -> LaTeX, stdlib only.

Record tag byte: low 4 bits = record type, high 4 bits = options.
Sub-object lists are terminated by an END record.
"""
import struct

END, LINE, CHAR, TMPL, PILE, MATRIX, EMBELL, RULER, FONT, SIZE = 0, 1, 2, 3, 4, 5, 6, 7, 8, 9
FULL, SUB, SUB2, SYM, SUBSYM, FUTURE = 10, 11, 12, 13, 14, 15

OPT_NUDGE = 0x08
OPT_CHAR_FUNC = 0x01     # xfAUTO on CHAR
OPT_EMBELL = 0x02        # xfEMBELL on CHAR
OPT_LINE_NULL = 0x01     # xfNULL on LINE
OPT_LINE_RULER = 0x02
OPT_LINE_LSPACE = 0x04

OLE_HEADER_SIZE = 28

SELECTORS = {
    0: "ANGLE", 1: "PAREN", 2: "BRACE", 3: "BRACK", 4: "BAR", 5: "DBAR",
    6: "FLOOR", 7: "CEILING", 8: "LBLB", 9: "RBRB", 10: "RBLB", 11: "LBRP",
    12: "LPRB", 13: "ROOT", 14: "FRACT", 15: "SCRIPT", 16: "UBAR", 17: "OBAR",
    18: "LARROW", 19: "RARROW", 20: "BARROW", 21: "SINT", 22: "DINT", 23: "TINT",
    24: "SSINT", 25: "DSINT", 26: "TSINT", 27: "UHBRACE", 28: "LHBRACE",
    29: "SUM", 30: "ISUM", 31: "PROD", 32: "IPROD", 33: "COPROD", 34: "ICOPROD",
    35: "UNION", 36: "IUNION", 37: "INTER", 38: "IINTER", 39: "LIM", 40: "LDIV",
    41: "SLFRACT", 42: "INTOP", 43: "SUMOP", 44: "LSCRIPT", 45: "DIRAC",
    46: "UARROW", 47: "OARROW", 48: "OARC",
}

TMPL_CLASS = {}
for _i in range(0, 13):
    TMPL_CLASS[_i] = "ParBox"
TMPL_CLASS[13] = "RootBox"
TMPL_CLASS[14] = "FracBox"
TMPL_CLASS[15] = "ScrBox"
TMPL_CLASS[16] = TMPL_CLASS[17] = "BarBox"
for _i in (18, 19, 20):
    TMPL_CLASS[_i] = "ArroBox"
for _i in (21, 22, 23, 24, 25, 26, 29, 30, 31, 32, 33, 34, 35, 36, 37, 38, 42, 43):
    TMPL_CLASS[_i] = "BigOp"
TMPL_CLASS[27] = TMPL_CLASS[28] = "HBrBox"
TMPL_CLASS[39] = "LimBox"
TMPL_CLASS[40] = "LDivBox"
TMPL_CLASS[41] = "SlashBox"
TMPL_CLASS[44] = "ScrBox"
TMPL_CLASS[45] = "DiracBox"
TMPL_CLASS[46] = TMPL_CLASS[47] = "VectorBox"
TMPL_CLASS[48] = "ArcBox"
del _i

SCRIPT_VAR = {0: "SUP", 1: "SUB", 2: "SUBSUP"}


class Stream(object):
    def __init__(self, data):
        self.d = data
        self.p = 0

    @property
    def left(self):
        return len(self.d) - self.p

    def u8(self):
        if self.p >= len(self.d):
            raise EOFError("eof")
        v = self.d[self.p]
        self.p += 1
        return v

    def i8(self):
        v = self.u8()
        return v - 256 if v >= 128 else v

    def u16(self):
        lo = self.u8()
        hi = self.u8()
        return (hi << 8) | lo

    def mt_uint(self):
        f = self.u8()
        if f < 0xFF:
            return f
        lo = self.u8()
        hi = self.u8()
        return (hi << 8) | lo

    def skip(self, n):
        if self.p + n > len(self.d):
            raise EOFError("eof")
        self.p += n


class Parser(object):
    def __init__(self, body):
        self.s = Stream(body)
        self.errors = []

    def header(self):
        return {
            "mtef": self.s.u8(), "platform": self.s.u8(), "product": self.s.u8(),
            "version": self.s.u8(), "subversion": self.s.u8(),
        }

    def nudge(self):
        a, b = self.s.u8(), self.s.u8()
        if a == 128 and b == 128:
            return (self.s.u16(), self.s.u16())
        return (a - 128, b - 128)

    def ruler(self):
        n = self.s.i8()
        n = 0 if n < 0 else min(n, 32)
        for _ in range(n):
            self.s.i8()
            self.s.u16()
        return n

    def parts(self, rows, cols):
        s = self.s

        def take(n):
            nb = (n * 2 + 7) // 8
            raw = [s.u8() for _ in range(nb)]
            bits = "".join(format(b, "08b") for b in raw)
            return [int(bits[2 * i:2 * i + 2], 2) for i in range(n)]
        return take(max(0, rows) + 1), take(max(0, cols) + 1)

    def objlist(self):
        out = []
        while self.s.left > 0:
            tag = self.s.u8()
            typ = tag & 0x0F
            opts = (tag >> 4) & 0x0F
            if typ == END:
                return out
            try:
                rec = self.record(tag, typ, opts)
            except EOFError:
                self.errors.append("eof in record type %d" % typ)
                return out
            if rec is not None:
                out.append(rec)
        self.errors.append("missing END")
        return out

    def record(self, tag, typ, opts):
        s = self.s
        if typ == CHAR:
            nd = self.nudge() if opts & OPT_NUDGE else None
            tf = s.i8() + 128
            code = s.u16()
            rec = {"t": "c", "tf": tf, "code": code, "opts": opts, "nudge": nd, "emb": []}
            if opts & OPT_EMBELL:
                rec["emb"] = self.objlist()
            return rec
        if typ == TMPL:
            nd = self.nudge() if opts & OPT_NUDGE else None
            idx = s.i8()
            var = s.u8()
            top = s.u8()
            rec = {"t": "tmpl", "idx": idx, "var": var, "topts": top, "opts": opts,
                   "nudge": nd, "cls": TMPL_CLASS.get(idx, "?"),
                   "name": SELECTORS.get(idx, "?%d" % idx), "slots": []}
            rec["slots"] = self.objlist()
            return rec
        if typ == LINE:
            nd = self.nudge() if opts & OPT_NUDGE else None
            lsp = s.u16() if opts & OPT_LINE_LSPACE else None
            if opts & OPT_LINE_RULER:
                self.ruler()
            rec = {"t": "line", "opts": opts, "nudge": nd, "lsp": lsp, "objs": []}
            if not (opts & OPT_LINE_NULL):
                rec["objs"] = self.objlist()
            return rec
        if typ == PILE:
            nd = self.nudge() if opts & OPT_NUDGE else None
            ha = s.i8()
            va = s.i8()
            if opts & OPT_LINE_RULER:
                self.ruler()
            return {"t": "pile", "ha": ha, "va": va, "opts": opts, "nudge": nd,
                    "lines": self.objlist()}
        if typ == MATRIX:
            nd = self.nudge() if opts & OPT_NUDGE else None
            va = s.i8()
            hj = s.i8()
            vj = s.i8()
            rows = max(0, s.i8())
            cols = max(0, s.i8())
            rp, cp = self.parts(rows, cols)
            return {"t": "matrix", "rows": rows, "cols": cols, "va": va, "hj": hj,
                    "vj": vj, "rp": rp, "cp": cp, "opts": opts, "nudge": nd,
                    "cells": self.objlist()}
        if typ == EMBELL:
            return {"t": "emb", "code": s.u8(), "opts": opts}
        if typ == FONT:
            tf = s.i8() + 128
            style = s.i8()
            buf = bytearray()
            while s.left > 0:
                b = s.u8()
                if b == 0:
                    break
                buf.append(b)
            return {"t": "font", "tf": tf, "style": style,
                    "name": bytes(buf).decode("latin-1")}
        if typ == SIZE:
            sel = s.i8()
            if sel == 101:
                return {"t": "size", "sel": 101, "pt": s.u16()}
            if sel == 100:
                return {"t": "size", "sel": 100, "lsize": s.u8(), "dsize": s.u16()}
            return {"t": "size", "sel": sel, "lsize": sel, "dsize": s.u8() - 128}
        if typ in (FULL, SUB, SUB2, SYM, SUBSYM, RULER):
            return {"t": "mark", "typ": typ}
        if typ == FUTURE:
            n = s.mt_uint()
            s.skip(n)
            return {"t": "future", "len": n}
        self.errors.append("unknown record type %d at %d" % (typ, s.p - 1))
        return None


def parse_body(body):
    p = Parser(body)
    hdr = p.header()
    recs = p.objlist()
    return {"header": hdr, "records": recs, "consumed": p.s.p, "total": len(body),
            "errors": p.errors, "bytes": body}


def parse_stream(stream):
    """Full Equation Native stream (28-byte EQNOLEFILEHDR + body)."""
    if len(stream) < OLE_HEADER_SIZE:
        raise ValueError("stream too short: %d" % len(stream))
    cb_hdr = struct.unpack_from("<H", stream, 0)[0]
    cb_size = struct.unpack_from("<I", stream, 8)[0]
    if cb_hdr != OLE_HEADER_SIZE:
        raise ValueError("bad EQNOLEFILEHDR size %d" % cb_hdr)
    body = stream[cb_hdr:cb_hdr + cb_size]
    return parse_body(body)


def walk(recs):
    for r in recs:
        yield r
        for k in ("objs", "slots", "lines", "cells", "emb"):
            ch = r.get(k) if isinstance(r, dict) else None
            if ch:
                for x in walk(ch):
                    yield x


def codes(recs):
    return [r["code"] for r in walk(recs) if r["t"] == "c"]


def describe(recs, depth=0):
    out = []
    for r in recs:
        pad = "  " * depth
        t = r["t"]
        if t == "c":
            out.append("%sCHAR tf=%d code=0x%04X %r%s" % (
                pad, r["tf"], r["code"], chr(r["code"]) if r["code"] < 0x110000 else "?",
                " opts=%X" % r["opts"] if r["opts"] else ""))
            if r["emb"]:
                out.append(pad + " EMBELL->")
                out.extend(describe(r["emb"], depth + 2))
        elif t == "tmpl":
            out.append("%sTMPL %s idx=%d var=%d cls=%s topts=0x%02X" % (
                pad, r["name"], r["idx"], r["var"], r["cls"], r["topts"]))
            out.extend(describe(r["slots"], depth + 1))
        elif t == "line":
            out.append("%sLINE opts=%02X" % (pad, r["opts"]))
            out.extend(describe(r["objs"], depth + 1))
        elif t == "pile":
            out.append("%sPILE" % pad)
            out.extend(describe(r["lines"], depth + 1))
        elif t == "matrix":
            out.append("%sMATRIX %dx%d" % (pad, r["rows"], r["cols"]))
            out.extend(describe(r["cells"], depth + 1))
        elif t == "emb":
            out.append("%sEMBELL code=%d" % (pad, r["code"]))
        elif t == "font":
            out.append("%sFONT tf=%d %r" % (pad, r["tf"], r["name"]))
        elif t == "size":
            out.append("%sSIZE %s" % (pad, r))
        elif t == "mark":
            out.append("%sMARK %d" % (pad, r["typ"]))
        else:
            out.append("%s%s" % (pad, r))
    return out
