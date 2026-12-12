#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""沙盒内可用的文档预览：docx / html / pdf -> PNG 页面图。

macOS 的 qlmanage 在 DSH 文件沙盒里必然失败（它要 sandbox_init 再套一层
沙盒，嵌套被拒绝，报 "sandbox initialization failed: Operation not permitted"）。
本脚本走不依赖 Quick Look 的路径：

    .docx --textutil--> .html --Chrome headless --print-to-pdf--> .pdf --PDFKit--> .png

用法：
    python3 docpreview.py 文件 [--out DIR] [--pages 1,2,5-7] [--scale 2.2]
    python3 docpreview.py 文件 --all          # 全部页
    python3 docpreview.py 文件 --text         # 顺便打印纯文本

产物：DIR/<stem>-1.png ...
依赖：/usr/bin/textutil、Google Chrome 或 Edge、bin/pdfraster（缺失时自动编译）。
"""
import argparse
import os
import re
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
CHROME_CANDIDATES = [
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
    "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge",
    "/Applications/Chromium.app/Contents/MacOS/Chromium",
]


def find_chrome():
    for p in CHROME_CANDIDATES:
        if os.path.exists(p):
            return p
    raise SystemExit("找不到 Chrome/Edge，无法走 PDF 渲染路径")


def ensure_raster():
    src = os.path.join(HERE, "pdfraster.swift")
    for cand in (os.path.join(HERE, "bin", "pdfraster"),
                 os.path.join(tempfile.gettempdir(), "pdfraster-%s" % (abs(hash(src)) % 10**8))):
        if os.path.exists(cand):
            return cand
    if not os.path.exists(src):
        raise SystemExit("缺少 pdfraster.swift，无法编译光栅化工具")
    cache = os.path.join(tempfile.gettempdir(), "swift-cache")
    os.makedirs(cache, exist_ok=True)
    last = None
    for cand in (os.path.join(HERE, "bin", "pdfraster"),
                 os.path.join(tempfile.gettempdir(), "pdfraster-%s" % (abs(hash(src)) % 10**8))):
        try:
            os.makedirs(os.path.dirname(cand), exist_ok=True)
            subprocess.run(["/usr/bin/swiftc", "-O", "-module-cache-path", cache, src, "-o", cand],
                           check=True, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
            if os.path.exists(cand):
                return cand
        except (OSError, subprocess.CalledProcessError) as e:
            last = e
    raise SystemExit("无法编译 pdfraster：%s" % last)


CSS = """
  body { font-family: Calibri, "微软雅黑", "PingFang SC", "Helvetica Neue", Arial, sans-serif; }
  @page { size: A4; margin: 2.33cm 2.33cm 2.33cm 2.33cm; }
  p.p1, p.p2 { margin-left: 0 !important; }
  p.pb { page-break-before: always; }
"""

CHAPTER_RE = re.compile(r'(<p class="[^"]*"><b>第[一二三四五六七八九十百]+章)')


def docx_to_html(docx, out_html):
    subprocess.run(["/usr/bin/textutil", "-convert", "html", "-output", out_html, docx], check=True)
    with open(out_html, encoding="utf-8") as f:
        s = f.read()
    # 章标题前分页（尽力还原 docx 里 pageBreakBefore 的效果）
    s = CHAPTER_RE.sub(lambda m: m.group(1).replace('class="', 'class="pb ', 1), s)
    s = s.replace("</head>", "  <style type=\"text/css\">%s  </style>\n</head>" % CSS, 1)
    with open(out_html, "w", encoding="utf-8") as f:
        f.write(s)
    return out_html


def html_to_pdf(html, pdf, timeout=120):
    chrome = find_chrome()
    profile = tempfile.mkdtemp(prefix="docpreview-chrome-")
    try:
        cmd = [chrome, "--headless=new", "--disable-gpu", "--no-sandbox",
               "--no-first-run", "--no-default-browser-check",
               "--user-data-dir=" + profile, "--no-pdf-header-footer",
               "--print-to-pdf=" + pdf, "--virtual-time-budget=4000",
               "file://" + os.path.abspath(html)]
        r = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=timeout)
        if not os.path.exists(pdf) or os.path.getsize(pdf) == 0:
            tail = r.stdout.decode("utf-8", "replace").strip().splitlines()[-3:]
            raise SystemExit("Chrome 打印 PDF 失败：" + " | ".join(tail))
    finally:
        shutil.rmtree(profile, ignore_errors=True)
    return pdf


def raster(pdf, prefix, pages_spec, scale):
    bin_path = ensure_raster()
    pages = pages_spec or "1"
    out = subprocess.run([bin_path, pdf, prefix, pages, str(scale)],
                         stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    text = out.stdout.decode("utf-8", "replace").strip()
    if out.returncode != 0:
        raise SystemExit("PDF 光栅化失败：" + text)
    return text


def main():
    ap = argparse.ArgumentParser(description="docx/html/pdf -> PNG 页面预览（不依赖 Quick Look）")
    ap.add_argument("path")
    ap.add_argument("--out", default=None, help="输出目录（默认与源文件同级的 _preview/）")
    ap.add_argument("--pages", default="1", help="页码，如 1,3-5；--all 表示全部")
    ap.add_argument("--all", action="store_true")
    ap.add_argument("--scale", type=float, default=2.2)
    ap.add_argument("--text", action="store_true", help="同时输出纯文本，便于核对字段")
    a = ap.parse_args()

    path = os.path.abspath(os.path.expanduser(a.path))
    if not os.path.exists(path):
        raise SystemExit("文件不存在：" + path)
    stem = os.path.splitext(os.path.basename(path))[0]
    out_dir = a.out or os.path.join(os.path.dirname(path), "_preview")
    os.makedirs(out_dir, exist_ok=True)
    ext = os.path.splitext(path)[1].lower()

    tmpdir = tempfile.mkdtemp(prefix="docpreview-")
    try:
        if ext == ".pdf":
            pdf = path
        elif ext in (".docx", ".doc", ".rtf"):
            html = docx_to_html(path, os.path.join(tmpdir, stem + ".html"))
            pdf = html_to_pdf(html, os.path.join(out_dir, stem + ".pdf"))
        elif ext in (".html", ".htm"):
            pdf = html_to_pdf(path, os.path.join(out_dir, stem + ".pdf"))
        else:
            raise SystemExit("不支持的格式：" + ext)

        pages = "1-%d" % 200 if a.all else a.pages
        print(raster(pdf, os.path.join(out_dir, stem), pages, a.scale))

        if a.text and ext != ".pdf":
            txt = subprocess.run(["/usr/bin/textutil", "-convert", "txt", "-stdout", path],
                                 stdout=subprocess.PIPE).stdout.decode("utf-8", "replace")
            print("---- text ----")
            print(txt)
    finally:
        shutil.rmtree(tmpdir, ignore_errors=True)


if __name__ == "__main__":
    main()
