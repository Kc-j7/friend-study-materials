# friend-study-materials

把一份「排版混乱的题库」变成 **可打印的 Word 题册 + 断网可用的刷题网页**。

一个给 AI 编码助手用的技能（skill）：读 Word / 扫描 PDF / 答题截图，还原数学公式，清洗错漏，去重分章，然后生成两件成品——每题自带答案的 A4 Word，和一个点选项就判分、记得你错了几次的离线网页。

![Word 成品首页](docs/images/demo-docx.png)

<img src="docs/images/demo-quiz.png" width="330" alt="离线刷题页（手机视口）">

> 上图的 Word 与网页都由仓库里的 `examples/questions.json` 直接生成，不是示意图。

## 能做什么

- **认旧格式**：Word 97-2003 `.doc` 里的 MathType 公式对象（`EMBED Equation.3`）常被普通工具吞掉；这里直接解析 OLE2 + MTEF v3，`x̄`、`χ²`、`t′`、根号、分式、上下标照样还原。
- **认截图**：手机答题 App 的截图，用 macOS Vision 离线 OCR，并按「蓝底白勾 / 绿勾 / 红叉」的像素颜色判断答案，自动剔除成绩页、交卷页、斜向水印。
- **会清洗**：漏在题干末尾的答案字母、被打成 `l0` 的 `10`、被压成一行的表格、句中硬回车、共用一组选项的连环题——都处理，并在题下写「注：……」。
- **会交付**：Word（A4、分章分页、每题答案+出处）与单文件 `.html`（零外链、手机自适应、点选判分、错题本记错次、进度存本机）。

## 仓库结构

```
skills/friend-study-materials/
├── SKILL.md                  # 技能主文件：触发条件、六步流程、红线
├── references/
│   ├── technical-cookbook.md # 公式/OCR/docx/html 的技术要点与踩坑
│   └── pipeline.md           # 随附脚本用法、换材料时要改哪里
├── pipeline/                 # 可运行参考实现：定稿 JSON → docx / html
└── toolkit/                  # 底层解析：OLE2 文本、MTEF v3、PDF 探测、截图 OCR
docs/
├── usage.md                  # 使用说明（给不写代码的人）
├── schema.md                 # questions.json 字段与公式 token
└── images/
examples/                     # 6 道自制示例题 + 成品 docx/html
```

## 安装

把 `skills/friend-study-materials/` 放进你所用 AI 工具的 skills 目录：

| 工具 | 位置 |
|---|---|
| Claude Code | `~/.claude/skills/friend-study-materials/` |
| 通用（读取 `.agents` 的工具） | `~/.agents/skills/friend-study-materials/` |
| Antigravity | `~/.gemini/antigravity/skills/friend-study-materials/` |
| 其他 | 直接把文件夹丢给 AI：「把它当技能装上，并按 SKILL.md 执行」 |

然后对 AI 说：

> 帮我朋友整理这份题库：`/路径/统计习题.doc`，要一份能打印的 Word，再做一份离线刷题网页。

## 自己跑一遍（不需要装任何库）

```bash
git clone https://github.com/Kc-j7/friend-study-materials.git
cd friend-study-materials

# 用示例数据直接出成品（只需要 python3）
python3 skills/friend-study-materials/pipeline/make_docx.py examples/questions.json out.docx
python3 skills/friend-study-materials/pipeline/make_html.py examples/questions.json out.html

# 处理真实材料
cd skills/friend-study-materials
python3 toolkit/probe.py "你的题库.doc"
python3 pipeline/segment.py "你的题库.doc" seg.json
python3 pipeline/parse.py   seg.json q.json
python3 pipeline/questions.py seg.json q.json questions.json
python3 pipeline/make_docx.py questions.json "题库.docx"
python3 pipeline/make_html.py questions.json "刷题.html"
```

## 文档

- 第一次用 → [docs/usage.md](docs/usage.md)（安装、怎么开口、怎么验收、常见问题）
- 想改脚本 → [skills/friend-study-materials/references/pipeline.md](skills/friend-study-materials/references/pipeline.md)
- 只想出 docx/html → [docs/schema.md](docs/schema.md)（自己组装 `questions.json` 即可）
- 想懂底层 → [skills/friend-study-materials/references/technical-cookbook.md](skills/friend-study-materials/references/technical-cookbook.md)

## 技术要点

- **零第三方依赖**：纯 Python 标准库（`zipfile` 手写 OOXML、`struct` 解析 OLE2/MTEF）；PDF/OCR 部分用 macOS 自带 `PDFKit` + `Vision`，`swiftc` 就地编译。
- **公式还原**：域结构 `\x13 EMBED \x14 … \x15` 的对象 ID 挂在 `\x14` 的 CHPX（`sprmCPicLocation`）上，据此对上 `ObjectPool/_<id>/Equation Native`，再按 MTEF v3 记录树渲染成 token。
- **公式落地**：线性排版 + 真上下标（`w:vertAlign` / `<sup>`），可搜索、可编辑，不依赖 MathJax 或 OMML。
- **刷题页**：单 HTML 内联 CSS/JS，数据以 `window.__DATA__` 注入，`localStorage` 键按题册固定，重建不改键、不清进度。
- **版式自检**：`toolkit/docpreview.py` 走 `docx → HTML → Chrome → PDF → PNG`，绕开受限沙盒里必然失败的 `qlmanage`，无需额外授权就能抽检首页/公式页/表格页。

## 已知限制

- 公式不是 Word 原生公式对象（OMML），是线性文本；要真分式得另做转换。
- 答案是照原文档抄的，只对明显离谱处加注，不替你做校订。
- `pipeline/parse.py` 的切题/答案表规则针对中文题库常见排版，换材料需要按 `references/pipeline.md` 调整正则。
- 截图 OCR 只在 macOS 上验证过（Vision 框架）。

## 许可

MIT。材料本身通常有版权：整理出的成品自己复习用，请勿公开传播。
