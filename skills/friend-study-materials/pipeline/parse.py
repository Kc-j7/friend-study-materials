# -*- coding: utf-8 -*-
"""Parse the tokenized text into chapters -> questions -> answers."""
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

from segment import PH_OPEN, PH_CLOSE, chapters

QNUM = re.compile(r"(?:^|[\r\x0b\x0c\u3000 ])[\s\u3000]*(\d+)\s*[．.、]\s*")
OPT = re.compile(r"[（(]\s*([A-Fa-f])\s*[)）]")
ANS_HEAD = "最佳选择题参考答案"
DATA_HEAD = "资料分析题"


def clean(s):
    s = s.replace("\x0b", "\n").replace("\x07", " ")
    s = re.sub(r"[ \t\u3000\xa0]+", " ", s)
    s = re.sub(r"\n{2,}", "\n", s)
    return s.strip()


def parse_questions(chunk, label=""):
    """Split one chapter's question area into questions."""
    starts = []
    expect = 1
    for m in QNUM.finditer(chunk):
        n = int(m.group(1))
        if n == expect:
            starts.append((m.start(1), m.end()))
            expect += 1
    qs = []
    for k, (s, e) in enumerate(starts):
        end = starts[k + 1][0] if k + 1 < len(starts) else len(chunk)
        body = chunk[e:end]
        qs.append({"no": k + 1, "raw": body})
    return qs


def split_options(body):
    marks = list(OPT.finditer(body))
    if len(marks) < 2:
        stem_raw, table = split_table(body)
        return clean(mark_blanks(stem_raw)), [], table
    stem_raw = body[:marks[0].start()]
    stem_raw, table = split_table(stem_raw)
    opts = []
    for i, m in enumerate(marks):
        end = marks[i + 1].start() if i + 1 < len(marks) else len(body)
        txt = body[m.end():end]
        opts.append((m.group(1).upper(), clean(mark_blanks(txt))))
    return clean(mark_blanks(stem_raw)), opts, table


def _cjk(ch):
    return "\u4e00" <= ch <= "\u9fff"


def join_breaks(s):
    out = []
    for i, ch in enumerate(s):
        if ch in "\r\n" and out and i + 1 < len(s) and _cjk(out[-1]) and _cjk(s[i + 1]):
            continue
        out.append(ch)
    return "".join(out)


def split_table(stem):
    """Lift a two-row data table out of the stem: header row + numeric row."""
    parts = [p for p in re.split(r"[\r\n\x0b\x0c]+", stem)]
    for i in range(len(parts) - 1):
        a, b = parts[i].split(), parts[i + 1].split()
        if len(a) >= 4 and len(a) == len(b) and all(
                re.fullmatch(r"[0-9.]+", t) for t in b[1:]) and any(
                re.fullmatch(r"[0-9.]+", t) for t in b[1:]):
            rest = parts[:i] + parts[i + 2:]
            return " ".join(x.strip() for x in rest if x.strip()), [a, b]
    return stem, None


def mark_blanks(s):
    """Wide space runs between CJK characters were underline blanks in Word."""
    return re.sub(r"(?<=[\u4e00-\u9fff])[ \u3000\xa0]{3,}(?=[\u4e00-\u9fff])", "____", s)


def finalize_stem(stem, answer):
    stem = join_breaks(stem)
    stem = re.sub(r"(?<![0-9A-Za-z])l0(?![0-9])", "10", stem)
    m = re.search(r"[：:]\s*([A-E])$", stem)
    if m and m.group(1) == answer:
        stem = stem[:m.start() + 1].rstrip()
    return re.sub(r"[ \t\u3000]+", " ", stem).strip(), None


def parse_answers(region, n):
    """Answers live in a table: numbers row then letters row, cells split by \\x07."""
    cells = [c.strip() for c in region.split("\x07")]
    letters = []
    started = False
    for c in cells:
        c2 = c.strip()
        if re.fullmatch(r"[A-F]", c2):
            letters.append(c2)
            started = True
        elif started and c2 == "":
            continue
        elif started and not re.fullmatch(r"[A-F]", c2):
            if len(letters) >= n:
                break
    return letters


def run(seg_json):
    d = json.load(open(seg_json, encoding="utf-8"))
    text = d["text"]
    chs = chapters(text)
    out = []
    for ci, c in enumerate(chs, 1):
        head = re.match(r"第[一二三四五六七八九十]+章\s*([^\r\n]*)", c)
        title = head.group(0).strip() if head else "第%d章" % ci
        pos = c.find(ANS_HEAD)
        if pos < 0:
            print("!! chapter %d no answer head" % ci)
            continue
        qregion = c[:pos]
        aregion = c[pos + len(ANS_HEAD):]
        # cut 资料分析题 off the question region
        dp = qregion.find(DATA_HEAD)
        if dp >= 0:
            qregion = qregion[:dp]
        qs = parse_questions(qregion, title)
        ans = parse_answers(aregion, len(qs))
        print("%-22s questions=%d answers=%d" % (title, len(qs), len(ans)))
        parsed = []
        for q, a in zip(qs, ans):
            stem, opts, table = split_options(q["raw"])
            stem, _ = finalize_stem(stem, a)
            opts = [(k, mark_blanks(re.sub(r"(?<![0-9A-Za-z])l0(?![0-9])", "10", v)))
                    for k, v in opts]
            parsed.append({"chapter": ci, "chapter_title": title, "no": q["no"],
                           "stem": stem, "table": table, "options": opts,
                           "answer": a, "shared": False})
        # a chapter may list its options once for a whole group (e.g. ch10 A-F)
        donor = None
        for q in reversed(parsed):
            if len(q["options"]) >= 2:
                donor = q
                break
        if donor is not None:
            for q in parsed:
                if len(q["options"]) < 2 and q is not donor:
                    q["options"] = [list(o) for o in donor["options"]]
                    q["shared"] = True
        out.extend(parsed)
        if len(qs) != len(ans):
            print("   !! count mismatch", title, len(qs), len(ans))
    return out


if __name__ == "__main__":
    qs = run(sys.argv[1])
    out = sys.argv[2]
    json.dump(qs, open(out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("total", len(qs), "->", out)
    for q in qs[:3]:
        print(json.dumps(q, ensure_ascii=False)[:300])
