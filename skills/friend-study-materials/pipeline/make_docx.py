# -*- coding: utf-8 -*-
"""questions.json -> printable .docx (hand-written OOXML, no dependencies)."""
import datetime
import json
import os
import sys
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from convert import runs  # noqa: E402

NS_W = 'xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"'
NS_R = 'xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"'
FONT = ('<w:rFonts w:ascii="Calibri" w:hAnsi="Calibri" w:eastAsia="\u5fae\u8f6f\u96c5\u9ed1"'
        ' w:cs="Calibri"/>')
GRAY = "595959"
TAG = "7F7F7F"


def esc(s):
    return (s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
            .replace('"', "&quot;"))


def run(text, size=19, bold=False, italic=False, color=None, vert=None, caps=False):
    rpr = FONT
    if bold:
        rpr += "<w:b/><w:bCs/>"
    if italic:
        rpr += "<w:i/><w:iCs/>"
    if caps:
        rpr += "<w:caps/>"
    if color:
        rpr += '<w:color w:val="%s"/>' % color
    rpr += '<w:sz w:val="%d"/><w:szCs w:val="%d"/>' % (size, size)
    if vert:
        rpr += '<w:vertAlign w:val="%s"/>' % ("superscript" if vert == "sup" else "subscript")
    return '<w:r><w:rPr>%s</w:rPr><w:t xml:space="preserve">%s</w:t></w:r>' % (
        rpr, esc(text))


def para(content, size=19, bold=False, color=None, align=None, before=0, after=0,
         page_break=False, line=300, indent=None, border=False, keep_next=False):
    ppr = ""
    if page_break:
        ppr += '<w:pageBreakBefore/>'
    if border:
        ppr += ('<w:pBdr><w:bottom w:val="single" w:sz="6" w:space="2" '
                'w:color="BFBFBF"/></w:pBdr>')
    if keep_next:
        ppr += "<w:keepNext/>"
    ppr += ('<w:spacing w:before="%d" w:after="%d" w:line="%d" w:lineRule="auto"/>'
            % (before, after, line))
    if indent is not None:
        ppr += '<w:ind w:left="%d"/>' % indent
    if align:
        ppr += '<w:jc w:val="%s"/>' % align
    return "<w:p><w:pPr>%s</w:pPr>%s</w:p>" % (ppr, content)


def tokens_xml(toks, size=19, bold=False, color=None):
    return "".join(run(t, size=size, bold=bold, color=color, vert=v)
                   for t, v in runs(toks))


def nodes_xml(nodes, size=19, bold=False, color=None):
    out = []
    for n in nodes:
        if n["k"] == "t":
            out.append(run(n["v"], size=size, bold=bold, color=color))
        else:
            out.append(tokens_xml(n["v"], size=size, bold=bold, color=color))
    return "".join(out)


def table_xml(rows):
    ncol = max(len(r) for r in rows)
    total = 9300
    first = 2500 if ncol > 2 else total // ncol
    rest = (total - first) // (ncol - 1) if ncol > 1 else total
    widths = [first] + [rest] * (ncol - 1)
    borders = ("<w:tblBorders>" + "".join(
        '<w:%s w:val="single" w:sz="4" w:space="0" w:color="8EA9C1"/>' % side
        for side in ("top", "left", "bottom", "right", "insideH", "insideV"))
        + "</w:tblBorders>")
    cell_pad = ('<w:tblCellMar><w:left w:w="60" w:type="dxa"/>'
                '<w:right w:w="60" w:type="dxa"/></w:tblCellMar>')
    out = ['<w:tbl><w:tblPr><w:tblW w:w="%d" w:type="dxa"/>'
           '<w:tblLayout w:type="fixed"/>%s%s</w:tblPr>'
           % (sum(widths), borders, cell_pad)]
    out.append("<w:tblGrid>" + "".join('<w:gridCol w:w="%d"/>' % w for w in widths)
               + "</w:tblGrid>")
    for i, row in enumerate(rows):
        out.append("<w:tr>")
        if i == 0:
            out.append("<w:trPr><w:tblHeader/></w:trPr>")
        for j in range(ncol):
            cell = row[j] if j < len(row) else ""
            shade = ('<w:shd w:val="clear" w:color="auto" w:fill="EEF2F7"/>'
                     if i == 0 else "")
            jc = "left" if j == 0 else "center"
            out.append(
                '<w:tc><w:tcPr><w:tcW w:w="%d" w:type="dxa"/>%s'
                '<w:vAlign w:val="center"/></w:tcPr>' % (widths[j], shade)
                + para(run(cell, size=17, bold=(i == 0)), align=jc,
                       before=30, after=30, line=240)
                + "</w:tc>")
        out.append("</w:tr>")
    out.append("</w:tbl>")
    return "".join(out)


def build(data, out_path):
    meta = data["meta"]
    qs = data["questions"]
    today = datetime.date.today().isoformat()
    body = []

    body.append(para(run(meta["title"], size=36, bold=True), align="center",
                     before=1200, after=160, line=320))
    body.append(para(
        run("\u6e90\u6587\u4ef6\uff1a%s\u3000\u00b7\u3000\u5171 %d \u9898\u3000\u00b7\u3000%d \u7ae0\u3000"
            "\u00b7\u3000\u542b\u516c\u5f0f %d \u9898\u3000\u00b7\u3000\u751f\u6210\u4e8e %s"
            % (meta["source_doc"], meta["total"], len(meta["chapters"]),
               meta["formula_count"], today), size=18, color=GRAY),
        align="center", after=600, line=280))
    body.append(para(
        run("\u4f7f\u7528\u8bf4\u660e\uff1a\u6bcf\u9898\u4e0b\u65b9\u4e3a\u53c2\u8003\u7b54\u6848"
            "\u4e0e\u6765\u6e90\uff0c\u4f5c\u7b54\u65f6\u53ef\u5148\u906e\u4f4f\u3002\u6807\u3010\u516c\u5f0f\u3011"
            "\u7684\u9898\u76ee\u542b\u6570\u5b66\u5f0f\uff0c\u5df2\u6309\u7ebf\u6027\u5f62\u5f0f\u6392\u7248"
            "\uff08\u5982 x\u0304\u00b12.58S\uff09\uff0c\u4e0a\u4e0b\u6807\u5df2\u4fdd\u7559\u3002",
            size=17, color=GRAY), before=80, after=200, line=280, indent=0))

    chapters = {}
    for q in qs:
        chapters.setdefault(q["chapter"], []).append(q)

    for ci, ch in enumerate(sorted(chapters)):
        items = chapters[ch]
        title = items[0]["chapter_title"]
        body.append(para(run(title, size=26, bold=True) +
                         run('\u3000\uff08%d \u9898\uff09' % len(items), size=17, color=GRAY),
                         before=200, after=80, border=True, page_break=(ci > 0),
                         keep_next=True, line=300))
        for q in items:
            head = run("%d\uff0e" % q["no"], size=19, bold=True)
            if q["formula"]:
                head += run("\u3010\u516c\u5f0f\u3011", size=15, color=TAG, bold=True)
            body.append(para(head + nodes_xml(q["stem"]), before=100, after=20,
                             line=300, keep_next=True))
            if q.get("table"):
                body.append(table_xml(q["table"]))
                body.append(para("", size=8, before=0, after=0, line=120))
            opts = "".join(para(run(o["key"] + "\uff0e", size=19, bold=True) +
                                nodes_xml(o["nodes"]), indent=200, after=0, line=290,
                                keep_next=True)
                           for o in q["options"])
            body.append(opts)
            src = "\u53c2\u8003\u7b54\u6848\uff1a%s\u3000\u3000\uff08\u6765\u6e90\uff1a%s\uff09" % (
                q["answer"], q["source"])
            body.append(para(run(src, size=17, color=GRAY), indent=200, before=20,
                             after=60, line=260))
            if q.get("note"):
                body.append(para(run("\u6ce8\uff1a" + q["note"], size=16, italic=True,
                                     color=TAG), indent=200, after=60, line=260))

    sect = ('<w:sectPr><w:footerReference w:type="default" r:id="rId1"/>'
            '<w:pgSz w:w="11906" w:h="16838"/>'
            '<w:pgMar w:top="1320" w:right="1320" w:bottom="1320" w:left="1320"'
            ' w:header="720" w:footer="720" w:gutter="0"/></w:sectPr>')

    doc = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
           '<w:document %s %s><w:body>%s%s</w:body></w:document>'
           % (NS_W, NS_R, "".join(body), sect))

    footer = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
              '<w:ftr %s><w:p><w:pPr><w:jc w:val="center"/></w:pPr>'
              '<w:r><w:rPr>%s<w:color w:val="808080"/><w:sz w:val="18"/></w:rPr>'
              '<w:fldChar w:fldCharType="begin"/></w:r>'
              '<w:r><w:rPr>%s<w:color w:val="808080"/><w:sz w:val="18"/></w:rPr>'
              '<w:instrText xml:space="preserve"> PAGE </w:instrText></w:r>'
              '<w:r><w:rPr>%s<w:color w:val="808080"/><w:sz w:val="18"/></w:rPr>'
              '<w:fldChar w:fldCharType="separate"/></w:r>'
              '<w:r><w:rPr>%s<w:color w:val="808080"/><w:sz w:val="18"/></w:rPr>'
              '<w:t>1</w:t></w:r>'
              '<w:r><w:rPr>%s<w:color w:val="808080"/><w:sz w:val="18"/></w:rPr>'
              '<w:fldChar w:fldCharType="end"/></w:r></w:p></w:ftr>'
              % (NS_W, FONT, FONT, FONT, FONT, FONT))

    content_types = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
        '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
        '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
        '<Default Extension="xml" ContentType="application/xml"/>'
        '<Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>'
        '<Override PartName="/word/footer1.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.footer+xml"/>'
        '<Override PartName="/docProps/core.xml" ContentType="application/vnd.openxmlformats-package.core-properties+xml"/>'
        '<Override PartName="/docProps/app.xml" ContentType="application/vnd.openxmlformats-officedocument.extended-properties+xml"/>'
        '</Types>')

    rels = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
            '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
            '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/>'
            '<Relationship Id="rId2" Type="http://schemas.openxmlformats.org/package/2006/relationships/metadata/core-properties" Target="docProps/core.xml"/>'
            '<Relationship Id="rId3" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/extended-properties" Target="docProps/app.xml"/>'
            '</Relationships>')

    doc_rels = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
                '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
                '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/footer" Target="footer1.xml"/>'
                '</Relationships>')

    core = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
            '<cp:coreProperties xmlns:cp="http://schemas.openxmlformats.org/package/2006/metadata/core-properties"'
            ' xmlns:dc="http://purl.org/dc/elements/1.1/" xmlns:dcterms="http://purl.org/dc/terms/"'
            ' xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">'
            '<dc:title>%s</dc:title>'
            '<dc:creator>DSH</dc:creator>'
            '<cp:lastModifiedBy>DSH</cp:lastModifiedBy>'
            '<dcterms:created xsi:type="dcterms:W3CDTF">%sT00:00:00Z</dcterms:created>'
            '<dcterms:modified xsi:type="dcterms:W3CDTF">%sT00:00:00Z</dcterms:modified>'
            '</cp:coreProperties>' % (esc(meta["title"]), today, today))

    app = ('<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\n'
           '<Properties xmlns="http://schemas.openxmlformats.org/officeDocument/2006/extended-properties"'
           ' xmlns:vt="http://schemas.openxmlformats.org/officeDocument/2006/docPropsVTypes">'
           '<Application>DSH friend-study-materials</Application></Properties>')

    with zipfile.ZipFile(out_path, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("[Content_Types].xml", content_types)
        z.writestr("_rels/.rels", rels)
        z.writestr("word/document.xml", doc)
        z.writestr("word/_rels/document.xml.rels", doc_rels)
        z.writestr("word/footer1.xml", footer)
        z.writestr("docProps/core.xml", core)
        z.writestr("docProps/app.xml", app)


if __name__ == "__main__":
    src, out = sys.argv[1], sys.argv[2]
    data = json.load(open(src, encoding="utf-8"))
    build(data, out)
    print("wrote", out, os.path.getsize(out), "bytes,", len(data["questions"]), "questions")
