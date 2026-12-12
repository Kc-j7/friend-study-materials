# -*- coding: utf-8 -*-
"""Merge segmented text + parsed questions into the canonical questions.json."""
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

from segment import PH_OPEN, PH_CLOSE

PH = re.compile(PH_OPEN + r"(\d+)" + PH_CLOSE)

# Source defects we repair explicitly (each one is reported to the user).
OVERRIDES = {
    (8, 1): {
        "math": {
            "A": ["n", "\u03c0"], "B": ["n", "\u03c0"],
            "C": ["n", "\u03c0"], "D": ["n", "\u03c0"],
        },
        "stem_math": None,
        "note": "\u539f\u6587\u6863\u8be5\u9898\u9009\u9879\u7684\u516c\u5f0f\u5bf9\u8c61"
                "\u8bef\u5d4c\u4e3a \u03c7\u00b2\uff0c\u5df2\u6309\u7edf\u8ba1\u5b66"
                "\u6807\u51c6\u6761\u4ef6\u8fd8\u539f\u4e3a n \u4e0e \u03c0\u3002",
    },
    (9, 15): {
        "math": {},
        "stem_math": None,
        "note": "\u539f\u7b54\u6848\u8868\u6807 B\uff08\u03bc1=\u03bc2\uff09\uff0c"
                "\u4f46\u4e24\u6837\u672c\u7387\u6bd4\u8f83\u7684\u65e0\u6548"
                "\u5047\u8bbe\u5e94\u4e3a \u03c01=\u03c02\uff08\u9009\u9879 C\uff09\uff1b"
                "\u6b64\u5904\u4fdd\u7559\u539f\u7b54\u6848\uff0c\u8bf7\u5bf9\u7167\u6559\u6750\u6838\u5b9e\u3002",
    },
    (9, 4): {
        "math": {},
        "stem_math": None,
        "note": "\u539f\u6587\u6863\u9009\u9879 A \u4e0e D \u6587\u5b57\u91cd\u590d\uff0c\u6b64\u5904\u7167\u5f55\u539f\u6587\u3002",
    },
    (1, 13): {
        "math": {},
        "stem_math": None,
        "note": "\u539f\u6587\u6863\u9009\u9879 C \u4e0e E \u6587\u5b57\u91cd\u590d\uff0c\u6b64\u5904\u7167\u5f55\u539f\u6587\u3002",
    },
    (8, 2): {
        "math": {},
        "stem_math": ["____"],
        "note": "\u539f\u6587\u6863\u8be5\u9898\u7a7a\u683c\u8bef\u5d4c\u4e3a\u516c"
                "\u5f0f\u5bf9\u8c61\uff0c\u5df2\u8fd8\u539f\u4e3a\u586b\u7a7a\u7ebf\u3002",
    },
}



def complex_math(toks):
    """True when a math run is more than a plain symbol (so the tag means something)."""
    for tk in toks:
        if tk[0] in ("frac", "sqrt", "big", "bar", "sub", "sup", "mat", "pile", "ul"):
            return True
    return False


def inline(s, eqs, override=None):
    """Split a placeholder-bearing string into text / math nodes."""
    nodes = []
    pos = 0
    for m in PH.finditer(s):
        if m.start() > pos:
            nodes.append({"k": "t", "v": s[pos:m.start()]})
        i = int(m.group(1))
        toks = eqs[i]["tokens"] if i < len(eqs) else []
        if override is not None and len(override) > 0:
            nodes.append({"k": "t", "v": override.pop(0)})
        else:
            nodes.append({"k": "m", "v": toks})
        pos = m.end()
    if pos < len(s):
        nodes.append({"k": "t", "v": s[pos:]})
    return nodes


def plain_nodes(nodes, render_plain):
    out = []
    for n in nodes:
        if n["k"] == "t":
            out.append(n["v"])
        else:
            out.append(render_plain([tuple(t) for t in n["v"]]))
    return "".join(out)


def build(seg_json, q_json):
    sys.path.insert(0, os.path.join(os.path.dirname(HERE), "toolkit",
                                    "mathtype"))
    import render

    seg = json.load(open(seg_json, encoding="utf-8"))
    eqs = seg["eqs"]
    qs = json.load(open(q_json, encoding="utf-8"))

    out = []
    for q in qs:
        key = (q["chapter"], q["no"])
        ov = OVERRIDES.get(key)
        stem_nodes = inline(q["stem"], eqs,
                            list(ov["stem_math"]) if ov and ov.get("stem_math") else None)
        opts = []
        for k, v in q["options"]:
            rep = None
            if ov and k in (ov.get("math") or {}):
                rep = list(ov["math"][k])
            elif ov:
                rep = []
            opts.append({"key": k, "nodes": inline(v, eqs, rep)})
        nodes_all = stem_nodes + [n for o in opts for n in o["nodes"]]
        formula = any(n["k"] == "m" and complex_math(n["v"]) for n in nodes_all)
        parts = q["chapter_title"].split()
        title = (parts[0] + " " + "".join(parts[1:])) if parts else ""
        out.append({
            "id": "C%d-%02d" % (q["chapter"], q["no"]),
            "chapter": q["chapter"],
            "chapter_title": title,
            "no": q["no"],
            "qtype": "single",
            "stem": stem_nodes,
            "table": q["table"],
            "options": opts,
            "answer": q["answer"],
            "shared_options": bool(q.get("shared")),
            "formula": formula,
            "note": ov["note"] if ov else None,
            "source": "\u7edf\u8ba1\u4e60\u98982022\u00b7%s\u7b2c%d\u9898"
                      % (title.split(" ")[0], q["no"]),
            "stem_plain": plain_nodes(stem_nodes, render.plain),
            "options_plain": [plain_nodes(o["nodes"], render.plain) for o in opts],
        })
    return out


def fingerprint(q):
    norm = lambda s: re.sub(r"[\s\u3000]+", "", s)
    body = norm(q["stem_plain"]) + "|" + "|".join(sorted(norm(o) for o in q["options_plain"]))
    return body


if __name__ == "__main__":
    seg_json, q_json, out_json = sys.argv[1], sys.argv[2], sys.argv[3]
    qs = build(seg_json, q_json)

    seen = {}
    dups = []
    for q in qs:
        fp = fingerprint(q)
        if fp in seen:
            dups.append((seen[fp], q["id"]))
            q["duplicate_of"] = seen[fp]
        else:
            seen[fp] = q["id"]
    for q in qs:
        q.setdefault("duplicate_of", None)

    meta = {
        "title": "\u533b\u5b66\u7edf\u8ba1\u5b66\u00b7\u6700\u4f73\u9009\u62e9\u9898\u7cbe\u9009\uff082022 \u4e60\u9898\u518c\uff09",
        "source_doc": "统计习题2022.doc",
        "total": len(qs),
        "formula_count": sum(1 for q in qs if q["formula"]),
        "chapters": sorted({q["chapter"] for q in qs}),
        "duplicates": dups,
    }
    json.dump({"meta": meta, "questions": qs}, open(out_json, "w", encoding="utf-8"),
              ensure_ascii=False, indent=1)
    print("questions", len(qs), "formula", meta["formula_count"], "dups", dups)
    for q in qs:
        if q["note"]:
            print("  note", q["id"], q["note"][:40])
