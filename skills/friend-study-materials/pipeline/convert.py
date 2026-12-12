# -*- coding: utf-8 -*-
"""Shared token converters: math token list -> docx runs / HTML fragments.

Token shapes (from toolkit/mathtype/render.py):
  ['t', text]  ['f', name]  ['cjk', ch]
  ['sup', toks]  ['sub', toks]
  ['frac', num, den]  ['sqrt', rad, idx]
  ['bar', toks]  ['ul', toks]
  ['big', op, sub, sup, main]
  ['pile', lines]  ['mat', rows, cols, cells]
"""
import re

MACRON = "\u0304"
WRAP = re.compile(r"^[A-Za-z0-9.]{1,4}$")


def _needs_paren(s):
    return not WRAP.match(s)


def _text(s):
    return s


def runs(toks, vert=None):
    """Flatten tokens into [(text, vert)] with vert in (None, 'sup', 'sub')."""
    if not toks:
        return []
    out = []

    def add(s, v):
        if not s:
            return
        if out and out[-1][1] == v:
            out[-1] = (out[-1][0] + s, v)
        else:
            out.append((s, v))

    for tk in toks:
        k = tk[0]
        if k in ("t", "cjk"):
            add(tk[1], vert)
        elif k == "f":
            add(tk[1], vert)
        elif k in ("sup", "sub"):
            add_runs = runs(tk[1], k)
            for s, v in add_runs:
                add(s, v)
        elif k == "frac":
            num = "".join(s for s, _ in runs(tk[1], vert))
            den = "".join(s for s, _ in runs(tk[2], vert))
            if _needs_paren(num):
                num = "(" + num + ")"
            if _needs_paren(den):
                den = "(" + den + ")"
            add(num + "/" + den, vert)
        elif k == "sqrt":
            rad = "".join(s for s, _ in runs(tk[1], vert))
            if _needs_paren(rad):
                rad = "(" + rad + ")"
            s = "\u221a" + rad
            if len(tk) > 2 and tk[2]:
                s += "^" + str(tk[2])
            add(s, vert)
        elif k == "bar":
            s = "".join(s for s, _ in runs(tk[1], vert))
            add("".join(ch + MACRON for ch in s), vert)
        elif k == "ul":
            for s, v in runs(tk[1], vert):
                add(s, v)
        elif k == "big":
            op, sub, sup, main = tk[1], tk[2], tk[3], tk[4]
            add(op, vert)
            if sub:
                for s, v in runs(sub, "sub"):
                    add(s, v)
            if sup:
                for s, v in runs(sup, "sup"):
                    add(s, v)
            for s, v in runs(main, vert):
                add(s, v)
        elif k == "pile":
            for i, line in enumerate(tk[1]):
                if i:
                    add("\uff1b", vert)
                for s, v in runs(line, vert):
                    add(s, v)
        elif k == "mat":
            grid = tk[3]
            for i, row in enumerate(grid):
                if i:
                    add("\uff1b", vert)
                for j, cell in enumerate(row):
                    if j:
                        add(" ", vert)
                    for s, v in runs(cell, vert):
                        add(s, v)
    return out


def text_of(toks):
    return "".join(s for s, _ in runs(toks))


# ---------------------------------------------------------------- HTML

def esc(s):
    return (s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;"))


def html(toks):
    out = []
    for s, v in runs(toks):
        if v == "sup":
            out.append("<sup>" + esc(s) + "</sup>")
        elif v == "sub":
            out.append("<sub>" + esc(s) + "</sub>")
        else:
            out.append(esc(s))
    return "".join(out)


def html_nodes(nodes):
    parts = []
    for n in nodes:
        if n["k"] == "t":
            parts.append(esc(n["v"]))
        else:
            parts.append('<span class="m">' + html(n["v"]) + "</span>")
    return "".join(parts)
