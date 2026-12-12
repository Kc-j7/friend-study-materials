# -*- coding: utf-8 -*-
"""Turn the .doc into a chapter/question model with inline math tokens."""
import json
import os
import re
import struct
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
TOOLKIT = os.path.join(os.path.dirname(HERE), "toolkit")
sys.path.insert(0, TOOLKIT)
sys.path.insert(0, os.path.join(TOOLKIT, "mathtype"))

import doctext
import mtef3
import render
import eqextract

PH_OPEN, PH_CLOSE = "\ue000", "\ue001"


def build(path):
    doc = doctext.Doc(path)
    tf = doc.text_and_fcs()
    ole, dr, objs = eqextract.load(path)

    # map field range -> object id
    fields = []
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
                fields.append((start, i))
                start = None

    def eq_id(a, b):
        for i in range(a, b + 1):
            for sprm, op in doc.chpx_sprms(tf[i][1]):
                if sprm == 0x6A03 and len(op) >= 4:
                    v = str(struct.unpack_from("<I", op, 0)[0])
                    if v in objs:
                        return v
        return None

    eqs = []
    fmap = {}
    for a, b in fields:
        oid = eq_id(a, b)
        toks = []
        err = None
        if oid:
            try:
                rec = mtef3.parse_stream(objs[oid])
                toks = render.flatten(rec["records"])
            except Exception as ex:
                err = "%s: %s" % (type(ex).__name__, ex)
        fmap[(a, b)] = len(eqs)
        eqs.append({"id": oid, "tokens": toks, "plain": render.plain(toks),
                    "err": err})

    skip = [False] * len(tf)
    for (a, b) in fields:
        for i in range(a, b):
            skip[i] = True

    fstart = {a: (a, b, idx) for (a, b), idx in fmap.items()}
    parts = []
    i = 0
    n = len(tf)
    while i < n:
        hit = fstart.get(i)
        if hit is not None:
            a, b, idx = hit
            parts.append("%s%d%s" % (PH_OPEN, idx, PH_CLOSE))
            i = b + 1
            continue
        if not skip[i]:
            parts.append(tf[i][0])
        i += 1
    text = "".join(parts)
    return {"text": text, "eqs": eqs}


def chapters(text):
    """Split by 第X章 headings."""
    idx = [m.start() for m in re.finditer(r"第[一二三四五六七八九十]+章", text)]
    out = []
    for k, s in enumerate(idx):
        e = idx[k + 1] if k + 1 < len(idx) else len(text)
        out.append(text[s:e])
    return out


if __name__ == "__main__":
    src = sys.argv[1]
    out_json = sys.argv[2]
    d = build(src)
    open(out_json, "w", encoding="utf-8").write(
        json.dumps({"text": d["text"], "eqs": d["eqs"]}, ensure_ascii=False))
    print("chars", len(d["text"]), "eqs", len(d["eqs"]))
    chs = chapters(d["text"])
    print("chapters", len(chs))
    for c in chs:
        head = re.match(r"第[一二三四五六七八九十]+章\s*\S*", c)
        print("  %-28s len=%d" % (head.group(0) if head else "?", len(c)))
