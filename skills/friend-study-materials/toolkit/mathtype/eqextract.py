# -*- coding: utf-8 -*-
"""Extract every Equation Native stream from a Word97 .doc and parse it."""
import os
import struct
import sys
import json
from collections import Counter

HERE = os.path.dirname(os.path.abspath(__file__))
TOOLKIT = os.path.dirname(HERE)
sys.path.insert(0, TOOLKIT)
sys.path.insert(0, HERE)

import mtef3


class Dir(object):
    """OLE directory tree with sibling/child links."""

    def __init__(self, data, ole):
        self.d = data
        self.ole = ole
        raw = b"".join(ole._sector(s) for s in ole.chain(ole.dirstart))
        self.e = []
        for i in range(0, len(raw), 128):
            b = raw[i:i + 128]
            if len(b) < 128:
                break
            nlen = struct.unpack_from("<H", b, 64)[0]
            typ = b[66]
            self.e.append({
                "name": b[:max(0, nlen - 2)].decode("utf-16-le", "ignore"),
                "type": typ,
                "left": struct.unpack_from("<I", b, 68)[0],
                "right": struct.unpack_from("<I", b, 72)[0],
                "child": struct.unpack_from("<I", b, 76)[0],
                "start": struct.unpack_from("<I", b, 116)[0],
                "size": struct.unpack_from("<Q", b, 120)[0] & 0xFFFFFFFF,
            })
        self.paths = {}
        self._visit(0, "", set())

    def _visit(self, idx, prefix, seen):
        """In-order tree walk (left subtree, node, right subtree), descending storages."""
        if idx is None or idx >= len(self.e) or idx in seen:
            return
        seen.add(idx)
        ent = self.e[idx]
        self._visit(ent["left"], prefix, seen)
        path = prefix + "/" + ent["name"] if prefix else ent["name"]
        self.paths[path] = idx
        if ent["type"] in (1, 5):  # storage / root: descend into child tree
            self._visit(ent["child"], path, seen)
        self._visit(ent["right"], prefix, seen)

    def stream(self, path):
        idx = self.paths.get(path)
        if idx is None:
            return None
        ent = self.e[idx]
        return self.ole.read_stream(ent["start"], ent["size"])


def load(path):
    from probe import OLE
    data = open(path, "rb").read()
    ole = OLE(data)
    d = Dir(data, ole)
    objs = {}
    for p in d.paths:
        if "/Equation Native" in p:
            key = p.split("/Equation Native")[0].rsplit("/", 1)[-1].lstrip("_")
            objs[key] = d.stream(p)
    return ole, d, objs


def main(path, out_json=None, show=0):
    import doctext
    doc = doctext.Doc(path)
    ole, d, objs = load(path)
    tf = doc.text_and_fcs()
    txt = "".join(c for c, _ in tf)
    # field ranges: \x13 ... \x14 ... \x15
    anchors = []
    depth = 0
    start = None
    for i, (c, fc) in enumerate(tf):
        if c == "\x13":
            if depth == 0:
                start = i
            depth += 1
        elif c == "\x15":
            depth = max(0, depth - 1)
            if depth == 0 and start is not None:
                anchors.append((start, i))
                start = None
    eqs = []
    for a, b in anchors:
        oid = None
        for i in range(a, b + 1):
            for sprm, op in doc.chpx_sprms(tf[i][1]):
                if sprm == 0x6A03 and len(op) >= 4:
                    v = struct.unpack_from("<I", op, 0)[0]
                    if str(v) in objs:
                        oid = str(v)
                        break
            if oid:
                break
        eq = {"anchor": [a, b], "ctx": txt[max(0, a - 40):b + 10].replace("\r", " "), "id": oid}
        if oid:
            try:
                rec = mtef3.parse_stream(objs[oid])
                eq["rec"] = rec
                eq["codes"] = mtef3.codes(rec["records"])
                eq["err"] = rec["errors"]
            except Exception as ex:
                eq["err"] = ["%s: %s" % (type(ex).__name__, ex)]
        eqs.append(eq)

    print("fields=%d unique_storages=%d" % (len(anchors), len(objs)))
    missing = [e for e in eqs if not e.get("id")]
    print("unmatched=%d" % len(missing))
    ok = [e for e in eqs if e.get("rec")]
    print("parsed=%d  parse_errors=%d" % (len(ok), sum(1 for e in ok if e["err"])))
    bad = [e for e in ok if e["err"]]
    for e in bad[:10]:
        print("  ERR", e["id"], e["err"], e["ctx"][:60].replace("\n", " "))
    hist = Counter()
    for e in ok:
        hist.update(e["codes"])
    print("distinct codes=%d" % len(hist))
    items = sorted(hist.items(), key=lambda kv: -kv[1])
    for code, n in items[:80]:
        ch = chr(code)
        print("  0x%04X %-6s n=%d" % (code, repr(ch)[1:-1], n))
    if show:
        for e in ok[:show]:
            print("---", e["id"], e["ctx"][:80].replace("\n", " "))
            print("\n".join(mtef3.describe(e["rec"]["records"])))
    if out_json:
        dump = []
        for e in eqs:
            r = e.get("rec")
            dump.append({
                "id": e["id"], "anchor": e["anchor"], "ctx": e["ctx"],
                "codes": e.get("codes"), "errors": e.get("err", []),
                "tree": mtef3.describe(r["records"]) if r else None,
                "bytes": r["bytes"].hex() if r else None,
            })
        json.dump(dump, open(out_json, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        print("wrote", out_json)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else None,
         int(sys.argv[3]) if len(sys.argv) > 3 else 0)
