# -*- coding: utf-8 -*-
"""MTEF v3 record tree -> structured token list (for docx runs / html).

Token shapes:
  ('t', text)          plain text
  ('f', name)          upright function name (lg, ln, ...)
  ('sup', [tokens])    superscript
  ('sub', [tokens])    subscript
  ('frac', num, den)   fraction
  ('sqrt', [tokens])
  ('bar', [tokens])    overline
  ('ul', [tokens])     underline (rare)
  ('big', op, sub, sup) big operator
  ('pile', [lines])
  ('mat', rows, cols, cells)
"""
import mtef3

# MTEF code -> unicode for symbols whose code is not already the right glyph
CODE_MAP = {
    0x2212: "\u2212", 0x00B1: "\u00b1", 0x00D7: "\u00d7", 0x00F7: "\u00f7",
    0x2211: "\u2211", 0x221A: "\u221a", 0x221E: "\u221e", 0x2264: "\u2264",
    0x2265: "\u2265", 0x2260: "\u2260", 0x2248: "\u2248", 0x22C5: "\u22c5",
    0x00B7: "\u00b7", 0x2192: "\u2192", 0x2032: "\u2032", 0x2033: "\u2033",
    0x2208: "\u2208", 0x2261: "\u2261", 0x223C: "\u223c", 0x2213: "\u2213",
    0x222B: "\u222b", 0x220F: "\u220f", 0x2210: "\u2210", 0x221D: "\u221d",
    0x03B1: "\u03b1", 0x03B2: "\u03b2", 0x03B3: "\u03b3", 0x03B4: "\u03b4",
    0x03B5: "\u03b5", 0x03B7: "\u03b7", 0x03B8: "\u03b8", 0x03BB: "\u03bb",
    0x03BC: "\u03bc", 0x03BD: "\u03bd", 0x03C0: "\u03c0", 0x03C1: "\u03c1",
    0x03C3: "\u03c3", 0x03C4: "\u03c4", 0x03C6: "\u03c6", 0x03C7: "\u03c7",
    0x03C8: "\u03c8", 0x03C9: "\u03c9", 0x0394: "\u0394", 0x03A3: "\u03a3",
    0x03A6: "\u03a6", 0x03A9: "\u03a9",
}

# MTEF embellishment code -> combining mark (code 5=prime, 9=hat, 17=bar)
EMBELL = {5: "\u2032", 9: "\u0302", 17: "\u0304"}

FENCES = {
    0: ("\u27e8", "\u27e9"), 1: ("(", ")"), 2: ("{", "}"), 3: ("[", "]"),
    4: ("|", "|"), 5: ("\u2016", "\u2016"), 6: ("\u230a", "\u230b"),
    7: ("\u2308", "\u2309"), 8: ("\u3010", "\u3011"), 9: ("\u3014", "\u3015"),
    10: ("\u3016", "\u3017"), 11: ("\u3008", "\u3009"), 12: ("\u300a", "\u300b"),
}

BIGOPS = {
    21: "\u222b", 22: "\u222c", 23: "\u222d", 24: "\u222e", 25: "\u222f", 26: "\u2230",
    29: "\u2211", 30: "\u2211", 31: "\u220f", 32: "\u220f", 33: "\u2210", 34: "\u2210",
    35: "\u22c3", 36: "\u22c3", 37: "\u22c2", 38: "\u22c2", 42: "\u2a0c", 43: "\u2211",
}

FUNCS = {"lg", "ln", "log", "lim", "max", "min", "exp", "sin", "cos", "tan", "arcsin"}


def char_text(rec):
    code = rec["code"]
    if code in CODE_MAP:
        return CODE_MAP[code]
    if code < 0x2E80:
        try:
            return chr(code)
        except ValueError:
            return "?"
    return chr(code)


def _is_cjk(ch):
    return bool(ch) and ord(ch[0]) >= 0x2E80


def flatten(recs):
    """Render a record list to tokens, merging consecutive chars."""
    out = []
    buf = []
    fbuf = []

    def flush():
        if buf:
            out.append(("t", "".join(buf)))
            del buf[:]

    def flush_f():
        if fbuf:
            word = "".join(fbuf)
            out.append(("f", word))
            del fbuf[:]

    for r in recs:
        t = r["t"]
        if t == "c":
            ch = char_text(r)
            for e in (r.get("emb") or []):
                if e.get("t") == "emb" and e["code"] in EMBELL:
                    ch += EMBELL[e["code"]]
                    break
            if r["tf"] == 2 and not _is_cjk(ch) and ch.isalpha():
                flush()
                fbuf.append(ch)
                continue
            flush_f()
            if _is_cjk(ch):
                flush()
                out.append(("cjk", ch))
                continue
            if r["tf"] == 6 or not ch.isalnum():
                flush()
                out.append(("t", ch))
            else:
                buf.append(ch)
        elif t == "mark" or t == "font" or t == "size":
            continue
        elif t == "emb":
            continue
        elif t == "line":
            flush(); flush_f()
            out.extend(flatten(r["objs"]))
        elif t == "tmpl":
            flush(); flush_f()
            out.extend(render_tmpl(r))
        elif t == "pile":
            flush(); flush_f()
            out.append(("pile", [flatten(l["objs"]) if l["t"] == "line" else flatten([l]) for l in r["lines"]]))
        elif t == "matrix":
            flush(); flush_f()
            cells = [c for c in r["cells"] if c["t"] not in ("mark",)]
            rows, cols = r["rows"], r["cols"]
            grid = []
            for i in range(rows):
                row = cells[i * cols:(i + 1) * cols]
                grid.append([flatten(c["objs"]) if c["t"] == "line" else flatten([c]) for c in row])
            out.append(("mat", rows, cols, grid))
        else:
            flush(); flush_f()
    flush()
    flush_f()
    return _merge(out)


def _merge(toks):
    out = []
    for tk in toks:
        if tk[0] == "t" and out and out[-1][0] == "t":
            out[-1] = ("t", out[-1][1] + tk[1])
        else:
            out.append(tk)
    return out


def _slot_tokens(s):
    if s is None:
        return []
    if s["t"] == "line":
        return flatten(s["objs"])
    if s["t"] == "c":
        return [("t", char_text(s))]
    return flatten([s])


def _slots(r):
    """Slot list with size markers (FULL/SUB/...) removed."""
    return [s for s in r["slots"] if s["t"] not in ("mark", "font", "size")]


def render_tmpl(r):
    cls = r["cls"]
    sl = _slots(r)
    if cls == "ParBox":
        content = _slot_tokens(sl[0]) if sl else []
        lf, rf = FENCES.get(r["idx"], ("", ""))
        return [("t", lf)] + content + [("t", rf)]
    if cls == "RootBox":
        rad = _slot_tokens(sl[0]) if sl else []
        idx = _slot_tokens(sl[1]) if len(sl) > 1 else []
        return [("sqrt", rad, plain(idx) or None)]
    if cls == "FracBox":
        return [("frac", _slot_tokens(sl[0]) if sl else [],
                 _slot_tokens(sl[1]) if len(sl) > 1 else [])]
    if cls == "ScrBox":
        sub = _slot_tokens(sl[0]) if sl else []
        sup = _slot_tokens(sl[1]) if len(sl) > 1 else []
        out = []
        if sub and plain(sub):
            out.append(("sub", sub))
        if sup and plain(sup):
            out.append(("sup", sup))
        return out
    if cls == "BarBox":
        content = _slot_tokens(sl[0]) if sl else []
        return [("bar" if r["idx"] == 17 else "ul", content)]
    if cls == "BigOp":
        main = _slot_tokens(sl[0]) if sl else []
        sup = _slot_tokens(sl[1]) if len(sl) > 1 else []
        sub = _slot_tokens(sl[2]) if len(sl) > 2 else []
        op = BIGOPS.get(r["idx"], "?")
        if len(sl) > 3:
            got = plain(_slot_tokens(sl[3]))
            if got:
                op = got
        return [("big", op, sub if plain(sub) else None,
                 sup if plain(sup) else None, main)]
    if cls == "LimBox":
        main = _slot_tokens(sl[0]) if sl else []
        sub = _slot_tokens(sl[1]) if len(sl) > 1 else []
        sup = _slot_tokens(sl[2]) if len(sl) > 2 else []
        return [("big", "lim", sub if plain(sub) else None,
                 sup if plain(sup) else None, main)]
    if cls == "HBrBox":
        content = _slot_tokens(sl[0]) if sl else []
        small = _slot_tokens(sl[1]) if len(sl) > 1 else []
        return [("big", "\u23de", small or None, None, content)]
    if cls == "ArroBox":
        content = _slot_tokens(sl[0]) if sl else []
        return content + [("t", "\u2192")]
    out = []
    for s in sl:
        out.extend(_slot_tokens(s))
    return out


def plain(toks):
    """Linear unicode text of a token list."""
    out = []
    for tk in toks:
        k = tk[0]
        if k == "t":
            out.append(tk[1])
        elif k == "cjk":
            out.append(tk[1])
        elif k == "f":
            out.append(tk[1])
        elif k == "sup":
            out.append("^" + _wrap(plain(tk[1])))
        elif k == "sub":
            out.append("_" + _wrap(plain(tk[1])))
        elif k == "frac":
            out.append("%s/%s" % (_wrap(plain(tk[1])), _wrap(plain(tk[2]))))
        elif k == "sqrt":
            out.append("\u221a" + _wrap(plain(tk[1])))
        elif k == "bar":
            s = plain(tk[1])
            out.append(s[0] + "\u0304" + s[1:] if s else "")
        elif k == "ul":
            out.append("_(" + plain(tk[1]) + ")")
        elif k == "big":
            _, op, sub, sup, main = tk
            s = op
            if sub:
                s += "_" + _wrap(plain(sub))
            if sup:
                s += "^" + _wrap(plain(sup))
            out.append(s + " " + plain(main))
        elif k == "pile":
            out.append("{" + "; ".join(plain(x) for x in tk[1]) + "}")
        elif k == "mat":
            out.append("[" + "; ".join(",".join(plain(c) for c in row) for row in tk[3]) + "]")
    return "".join(out)


def _wrap(s):
    if len(s) <= 1 or (s.isalnum()):
        return s
    return "(" + s + ")"
