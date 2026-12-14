#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""probe.py — 无损探测学习/题库材料的真实结构（只读，不改文件）。

用法:
    python3 probe.py FILE [FILE ...] [--json]
    python3 probe.py --dir DIR

输出：文件类型、页数/段数/字符数、是否含文字层、公式对象数量、
      图片数量、表格数量、是否疑似扫描件。供后续提取方案决策用。
仅依赖 Python 标准库；PDF 部分调用 bin/pdfprobe（Swift + PDFKit）。
"""
import sys, os, json, struct, zipfile, subprocess, re
import xml.etree.ElementTree as ET

HERE = os.path.dirname(os.path.abspath(__file__))
BIN = os.path.join(HERE, "bin", "pdfprobe")
SRC = os.path.join(HERE, "pdfprobe.swift")
W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"


# ---------------- OLE2 (Word 97-2003 .doc) ----------------
class OLE:
    def __init__(self, data):
        self.d = data
        if data[:8] != b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1":
            raise ValueError("not OLE2")
        self.ssz = 1 << struct.unpack_from("<H", data, 30)[0]
        self.mssz = 1 << struct.unpack_from("<H", data, 32)[0]
        self.nfat = struct.unpack_from("<I", data, 44)[0]
        self.dirstart = struct.unpack_from("<I", data, 48)[0]
        self.cutoff = struct.unpack_from("<I", data, 56)[0]
        self.minifat_start = struct.unpack_from("<I", data, 60)[0]
        self.n_minifat = struct.unpack_from("<I", data, 64)[0]
        self.difat_start = struct.unpack_from("<I", data, 68)[0]
        self.n_difat = struct.unpack_from("<I", data, 72)[0]
        self._load_fat()
        self._load_dir()

    def _sector(self, n):
        off = (n + 1) * self.ssz
        return self.d[off:off + self.ssz]

    def _load_fat(self):
        difat = list(struct.unpack_from("<109I", self.d, 76))
        sec = self.difat_start
        for _ in range(self.n_difat):
            if sec >= 0xFFFFFFFA:
                break
            buf = self._sector(sec)
            vals = struct.unpack_from("<%dI" % (self.ssz // 4), buf, 0)
            difat.extend(vals[:-1])
            sec = vals[-1]
        seen, fat = set(), []
        for s in difat:
            if s >= 0xFFFFFFFA or s in seen or len(seen) >= self.nfat:
                continue
            seen.add(s)
            fat.extend(struct.unpack_from("<%dI" % (self.ssz // 4), self._sector(s), 0))
        self.fat = fat

    def chain(self, start):
        out, cur, guard = [], start, 0
        while cur < 0xFFFFFFFA and guard < 1_000_000:
            out.append(cur)
            cur = self.fat[cur] if cur < len(self.fat) else 0xFFFFFFFE
            guard += 1
        return out

    def read_stream(self, start, size):
        if size < self.cutoff:
            return self._read_mini(start, size)
        return b"".join(self._sector(s) for s in self.chain(start))[:size]

    def _read_mini(self, start, size):
        if not hasattr(self, "_mini"):
            raw = self._root_stream()
            self._mini = raw
            self._minifat = []
            for s in self.chain(self.minifat_start)[:self.n_minifat]:
                self._minifat.extend(struct.unpack_from("<%dI" % (self.ssz // 4), self._sector(s), 0))
        out, cur, guard = [], start, 0
        while cur < 0xFFFFFFFA and guard < 1_000_000:
            off = cur * self.mssz
            out.append(self._mini[off:off + self.mssz])
            cur = self._minifat[cur] if cur < len(self._minifat) else 0xFFFFFFFE
            guard += 1
        return b"".join(out)[:size]

    def _root_stream(self):
        for e in self.entries:
            if e["type"] == 5:
                return b"".join(self._sector(s) for s in self.chain(e["start"]))[:e["size"]]
        return b""

    def _load_dir(self):
        raw = b"".join(self._sector(s) for s in self.chain(self.dirstart))
        self.entries = []
        for i in range(0, len(raw), 128):
            e = raw[i:i + 128]
            if len(e) < 128:
                break
            nlen = struct.unpack_from("<H", e, 64)[0]
            name = e[:max(0, nlen - 2)].decode("utf-16-le", "ignore")
            typ = e[66]
            if typ == 0:
                continue
            self.entries.append({
                "name": name, "type": typ,
                "start": struct.unpack_from("<I", e, 116)[0],
                "size": struct.unpack_from("<Q", e, 120)[0] & 0xFFFFFFFF,
            })

    def get(self, name):
        for e in self.entries:
            if e["name"] == name and e["type"] == 2:
                return self.read_stream(e["start"], e["size"])
        return None


def probe_doc(path):
    data = open(path, "rb").read()
    try:
        ole = OLE(data)
    except Exception as ex:
        return {"type": "doc?", "error": "OLE2 解析失败: %s" % ex}
    names = [e["name"] for e in ole.entries]
    eq = [n for n in names if n == "Equation Native"]
    wd = ole.get("WordDocument") or b""
    info = {"type": "doc", "size": len(data), "ole_entries": len(ole.entries),
            "equation_native": len(eq), "has_worddocument": bool(wd),
            "objectpool_storages": sum(1 for e in ole.entries if e["type"] == 1 and e["name"].startswith("_"))}
    if len(wd) >= 0x50:
        info["nFib"] = struct.unpack_from("<H", wd, 2)[0]
        info["ccpText"] = struct.unpack_from("<I", wd, 0x4C)[0]
        info["table_stream"] = "1Table" if (struct.unpack_from("<H", wd, 10)[0] & 0x0200) else "0Table"
    info["verdict"] = ("含 %d 个 Equation Native → 必须走 OLE2+MTEF 解析，禁止只用 textutil" % len(eq)
                       if eq else "无公式对象，textutil 可安全提取")
    return info


# ---------------- .docx ----------------
def probe_docx(path):
    z = zipfile.ZipFile(path)
    names = z.namelist()
    media = [n for n in names if n.startswith("word/media/")]
    out = {"type": "docx", "size": os.path.getsize(path),
           "media": len(media), "media_bytes": sum(z.getinfo(n).file_size for n in media)}
    doc = z.read("word/document.xml")
    root = ET.fromstring(doc)
    paras = root.iter(W + "p")
    n_par = 0
    chars = 0
    for p in paras:
        n_par += 1
        chars += sum(len(t.text or "") for t in p.iter(W + "t"))
    out.update(paragraphs=n_par, text_chars=chars,
               tables=len(list(root.iter(W + "tbl"))),
               omml_math=len(list(root.iter("{http://schemas.openxmlformats.org/officeDocument/2006/math}oMath"))),
               drawings=len(list(root.iter(W + "drawing"))),
               objects=len(list(root.iter(W + "object"))))
    out["has_styles"] = "word/styles.xml" in names
    out["verdict"] = "有文字层，可直接解析 XML"
    return out


# ---------------- .pdf ----------------
def ensure_pdfprobe():
    if os.path.exists(BIN) and os.path.getmtime(BIN) >= os.path.getmtime(SRC):
        return BIN
    os.makedirs(os.path.dirname(BIN), exist_ok=True)
    subprocess.run(["/usr/bin/swiftc", "-O", "-module-cache-path", "/tmp/swift-cache",
                    SRC, "-o", BIN], check=True)
    return BIN


def probe_pdf(path):
    binp = ensure_pdfprobe()
    r = subprocess.run([binp, path], capture_output=True, text=True, timeout=300)
    if r.returncode != 0:
        return {"type": "pdf", "error": r.stderr.strip()[:500]}
    info = json.loads(r.stdout)
    info["type"] = "pdf"
    info["size"] = os.path.getsize(path)
    tp = info.get("text_pages", 0)
    info["verdict"] = ("有文字层（%d/%d 页）→ 直接提文本" % (tp, info.get("pages", 0))
                       if tp else "纯图片/截图 → 需离线 Vision OCR + 颜色识答案")
    return info


def probe(path):
    path = os.path.abspath(path)
    if not os.path.isfile(path):
        return {"path": path, "error": "not a file"}
    with open(path, "rb") as f:
        head = f.read(8)
    try:
        if head[:4] == b"%PDF":
            r = probe_pdf(path)
        elif head[:4] == b"PK\x03\x04":
            r = probe_docx(path) if path.lower().endswith(".docx") else {"type": "zip"}
        elif head[:8] == b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1":
            r = probe_doc(path)
        else:
            r = {"type": "unknown"}
    except Exception as ex:
        r = {"type": "error", "error": repr(ex)}
    r["path"] = path
    return r


def main(argv):
    if len(argv) < 2:
        print(__doc__)
        return 1
    as_json = "--json" in argv
    targets = []
    it = iter(argv[1:])
    for a in it:
        if a == "--json":
            continue
        if a == "--dir":
            d = next(it, ".")
            for n in sorted(os.listdir(d)):
                p = os.path.join(d, n)
                if os.path.isfile(p) and n.lower().endswith((".doc", ".docx", ".pdf")):
                    targets.append(p)
        else:
            targets.append(a)
    results = [probe(t) for t in targets]
    if as_json:
        print(json.dumps(results, ensure_ascii=False, indent=2))
        return 0
    for r in results:
        print("=" * 70)
        print(os.path.basename(r["path"]), "|", r.get("type"), "|", r.get("size", ""), "bytes")
        for k, v in r.items():
            if k in ("path", "type"):
                continue
            if k in ("per_page", "page_chars") and isinstance(v, list):
                continue
            if k == "sample":
                v = (v.splitlines()[0][:60] + ("…" if len(v) > 60 else "")) if v else ""
            print("  %-14s %s" % (k, v))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
