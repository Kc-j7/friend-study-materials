# 随附脚本说明（pipeline & toolkit）

本目录里的脚本是**可运行的参考实现**，用于处理「旧版 Word 题库（`.doc`）→ 标准化 JSON → 可打印 docx + 离线刷题 html」这条链路。全部只用 Python 标准库（`/usr/bin/python3` 即可），不需要 pip 安装任何东西。

```
skills/friend-study-materials/
├── pipeline/          # 数据处理五步 + 两个导出器
│   ├── segment.py     # .doc/.docx → 纯文本 + 公式占位符 + 分章
│   ├── parse.py       # 文本 → 章节/题号/选项/答案
│   ├── questions.py   # 合并成 questions.json（含校注、判重）
│   ├── convert.py     # 公式 token → docx run / HTML 片段（共用）
│   ├── make_docx.py   # questions.json → .docx（手写 OOXML）
│   └── make_html.py   # questions.json → 单文件 .html
└── toolkit/           # 底层解析器
    ├── probe.py       # 结构探测（.doc/.docx/.pdf，只读）
    ├── doctext.py     # OLE2 + FIB + PieceTable + CHPX
    ├── mathtype/
    │   ├── mtef3.py   # MTEF v3 记录解析
    │   ├── render.py  # 记录树 → token 列表
    │   └── eqextract.py  # 把域与 ObjectPool 对象对应起来
    ├── pdfprobe.swift   # PDF 页数/文字层（自动编译到 bin/）
    ├── ocrpage.swift    # 渲染 + Vision OCR + 左侧颜色统计
    ├── pdfraster.swift  # PDF 页 → PNG（PDFKit）
    └── docpreview.py    # docx/html/pdf → PNG 版式预览（替代 qlmanage）
```

## 1. 探测

```bash
python3 toolkit/probe.py "题目.doc"            # 人类可读
python3 toolkit/probe.py "a.doc" "b.pdf" --json
python3 toolkit/probe.py --dir ./材料/
```

输出：文件类型、字符数、段落/页数、是否含文字层、**公式对象数量**、图片/表格数量、是否扫描件。
PDF 部分会在首次运行时用 `swiftc` 自动编译 `bin/pdfprobe`（需要 Xcode Command Line Tools；仅 macOS）。

## 2. 五步流水线

```bash
S="题目.doc"
python3 pipeline/segment.py "$S" seg.json          # {"text": "...", "eqs": {...}}
python3 pipeline/parse.py   seg.json q.json        # 章节 → 题 → 选项 → 答案
python3 pipeline/questions.py seg.json q.json questions.json
python3 pipeline/make_docx.py questions.json "题库.docx"
python3 pipeline/make_html.py questions.json "刷题.html"
```

中间产物建议放 `build/cache/`，成品放 `out/`，全部可复现。

## 3. 换一份材料时要改哪里

| 现象 | 改这里 |
|---|---|
| 题号不是「1．」「1.」「1、」 | `pipeline/parse.py` 的 `QNUM` 正则 |
| 选项不是 `(A)`/`（A）` | `pipeline/parse.py` 的 `OPT` 正则 |
| 答案不在章末答案表 | `pipeline/parse.py` 的答案段解析（`ANS_HEAD`、`\x07` 分格逻辑） |
| 章标题格式不同 | `pipeline/parse.py` 的 `chapters()`（按 `第…章` 切） |
| 某题源文件明显错乱，要人工修正 | `pipeline/questions.py` 的 `OVERRIDES`（按 `(章, 题)` 写 `math` / `stem_math` / `note`） |
| Word 版式（字号、边距、颜色） | `pipeline/make_docx.py` 顶部常量与 `build()` |
| 刷题页交互/样式 | `pipeline/make_html.py` 里的 `CSS`、`JS` 模板 |

`segment.py` 只认 `.doc`（走 OLE2）。若源文件是 `.docx`，先用 `textutil -convert doc` 或另写 docx 解析——`technical-cookbook.md` §4 有要点。

## 4. 已验证环境

| 项目 | 值 |
|---|---|
| Python | `/usr/bin/python3` 3.9 / 3.12（仅标准库） |
| 实测样本 | Word 97-2003 `.doc`，999 KB，239 个 MathType 公式对象，178 道题 |
| 产物 | docx 26 KB / html 131 KB / questions.json 268 KB |
| 校验 | `textutil -convert txt` 退出码 0；`node --check` 通过；真实浏览器点测通过 |

## 5. 注意

- `pipeline/` 里的切题、答案表解析是按**中文题库常见排版**写的参考实现，不是万能解析器；换材料先小样本跑通再批量。
- `make_docx.py` / `make_html.py` 只依赖 `questions.json`（结构见 `docs/schema.md`），可以脱离本流水线单独使用——你自己用 LLM 抽出的题库，只要按 schema 组装 JSON，就能直接出两份成品。
- 公式是**线性排版**（`a/b`、`√(x)`、`x̄`、`t′`），不是 Word 公式对象；要 OMML 需另写转换器。

## 6. 版式预览（不依赖 Quick Look）

```bash
python3 toolkit/docpreview.py "题库.docx" --pages 1,9       # 指定页
python3 toolkit/docpreview.py "题库.docx" --all            # 全部页
python3 toolkit/docpreview.py "题库.docx" --text           # 顺带打印纯文本
```

走 `textutil → Chrome headless → PDF → PDFKit PNG`，在 DSH 的 workspace-write 沙盒内**不需要授权**；`qlmanage` 在受限沙盒里必报 `sandbox initialization failed`，别用。缺 `bin/pdfraster` 时自动编译（技能目录只读则回退临时目录）；依赖本机有 Chrome 或 Edge。字体与分页与 Word 有细微差别，精确分页仍需 Word/Pages。
