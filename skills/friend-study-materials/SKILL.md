---
name: friend-study-materials
description: >-
  当用户要把学习/题库材料（Word .doc/.docx、扫描或截图 PDF、聊天截图）整理成可打印 Word 题库、去重分类、还原数学公式，或做成零依赖离线刷题网页（点击判分、独立错题本与错次记忆）时调用。
  「帮（我的）朋友整理材料/题库」同样走本技能；与学习资料整理无关的日常任务不要调用。
---

# 学习/题库材料整理标准作业流程（SOP）

> **适用范围**：本技能只用于**学习资料与题库**的提取、清洗、排版、做刷题页。与材料整理无关的日常任务不要加载。

---

## 〇、快速开始（已有现成脚本时）

本技能自带两条可直接运行的管线，位于本目录：

```bash
# S 指向本技能目录：DSH 一般是 ~/.agents/skills/friend-study-materials
S=~/.agents/skills/friend-study-materials

# 1) 先探测：页数/字符/公式对象/章节结构，不做任何修改
python3 "$S/toolkit/probe.py" "题目.doc"

# 2) 旧版 .doc 题库（题号「1．」+「(A)」选项 + 章末答案表）→ 统一 JSON
python3 "$S/pipeline/segment.py" "题目.doc" seg.json
python3 "$S/pipeline/parse.py"   seg.json q.json
python3 "$S/pipeline/questions.py" seg.json q.json questions.json

# 3) 从同一份 JSON 出两件成品
python3 "$S/pipeline/make_docx.py" questions.json "题库.docx"
python3 "$S/pipeline/make_html.py" questions.json "刷题.html"
```

- `pipeline/segment.py` 与 `parse.py` 里的 `QNUM`/`OPT` 正则、答案表解析是按**中文题库常见排版**写的：换一份材料若题号形式、选项符号、答案位置不同，先改这两处规则，别硬凑数据。
- 只想看效果：`examples/` 里有 6 道自制示例题的 `questions.json` 和成品 docx/html，可直接跑通上面第 3 步。
- 字段与 token 说明见 `docs/schema.md`（仓库根目录）。

---

## 一、核心原则与红线（实战经验固化）

1. **区分文件体量决定是否事前汇报（小文件直接做，大文件先汇报）**
   - **小文件 / 结构简单的单文件**：不必事前询问或停下来汇报，直接按下方标准流程高效完成整理与交付。
   - **大体积材料或多文件合并（如大页数扫描/截图 PDF、多源跨格式整合，或存在明显偏好歧义时）**：先用本地脚本**无损探测文件结构**（页数、字符数、是否含文字层、是否存在公式对象/图片、题型分布），向用户简要说明思路与实现方法并确认 1～2 个关键偏好（如合并还是独立、答案取值方式），再正式批量生成。
   - 若用户明确要切换模型省额度，先将完整探测结果、精确文件路径、红线警告与分步清单落盘为交接文档，供下一模型零试错接手。
   - **每次接到材料任务，回复的最后一句话都要主动问一句：「需要我先讲讲这次的处理思路和实践方法吗？」**——用户要听就展开讲并等确认，不要就直接进入执行；不要等用户先开口问。
2. **大 PDF 严禁直接读进上下文（防上下文崩溃与额度爆炸）**
   - **教训**：曾因把 58.1 MB（310 页截图）的 PDF 整份读进上下文，导致单条消息撑爆自动摘要预算（报错 `no messages fit within the context token budget`）。
   - **规避**：任何超过 5 页或超过 2 MB 的 PDF，一律先用本地脚本（macOS 原生 `/usr/bin/swift` + `PDFKit`）检查页数与文字层；绝不直接把整份大 PDF 塞入大模型上下文。
3. **旧版 `.doc` 严禁仅靠 `textutil` 提取（防公式全丢失）**
   - **教训**：Word 97-2003 `.doc` 内嵌的 `EMBED Equation.3` 公式对象会被 `textutil` 完全丢弃变为空白；而底层 OLE2 `ObjectPool/_<id>/Equation Native` 完整保存了 MTEF v3 公式语法树。
   - **规避**：用纯 Python 解析 OLE2 + FIB Piece Table + CHPX (`sprmCPicLocation` `0x6A03`) + MTEF v3 字节流，100% 无损还原数学公式。详见 [technical-cookbook.md](./references/technical-cookbook.md)。
4. **纯截图 PDF 必须「离线 OCR + 像素颜色识答案」双管齐下**
   - **教训**：手机答题平台截图（如学业智慧考核平台、阶段测试平台）中，正确答案常以「蓝底白勾 `✓` 圆标」「蓝框高亮」或「绿勾/红叉」标记，且**被勾选选项的字母圆圈会被图标覆盖**，纯文字 OCR 会漏掉字母和答案；此外截图还混杂斜向姓名学号水印、手机状态栏/弹窗、成绩统计页、交卷页和错题本汇总页。
   - **规避**：用编译后的 macOS Swift (`PDFKit` + `Vision` `VNRecognizeTextRequest`) 离线批量提取文字坐标框与左侧像素 RGB 颜色统计（*仅执行该单条离线 OCR 二进制时可能需放宽沙盒，以避开 macOS 拦截 `IOSurface`/`CVPixelBuffer` 的 `-6662` 错误；DSH 的 workspace-write 沙盒内经实测可直接运行*）。自动剔除成绩/交卷非题页，利用错题汇总页反校误选题；仅对极少数真正存在 OCR 模糊或公式图像的页面裁剪拼成 1～2 张小体积拼图（<1 MB）人工视觉核校。
5. **分享给朋友时的体验细节**
   - 工作目录若处于隐藏文件夹下，指导用户在访达或微信选文件时按 `Cmd + Shift + G` 粘贴路径直达。
   - 提醒用户/朋友：**在聊天或编辑器里直接点 `.html` 会看到源代码**，应下载或到访达中双击，用 Safari/Chrome/手机浏览器打开即可进入交互刷题界面；分享多文件时可顺手打包 `.zip`。
   - 若用户要求新网页不与旧网页合并，务必使用**全新文件名**与**全新独立的 `localStorage` 存储键名**，确保刷题进度和错题本互不串扰。
   - 存储键要**按题册固定**（例如 `medstat2022_178_v1`），不要用内容哈希：否则每次改一个错别字重建都会换键，朋友的进度被清零。

---

## 二、标准六步执行流程

### 步骤 1：探测源文件结构与本机环境
- 检查本机工具（通常 `/usr/bin/python3` 仅含标准库，无 `python-docx`/`pypdf`；`/usr/bin/swift` 原生可用）。
- 区分源文件类型：
  - `.docx`：用 Python `zipfile` + `xml.etree.ElementTree` 直接解析 `word/document.xml` 与 `word/media/*`（若有内嵌公式图片，拼成紧凑拼图视觉还原）。
  - 旧版 `.doc`：检查 OLE2 `ObjectPool` 中是否含 `Equation Native`（MTEF v3），按需启用 OLE2+MTEF 解析器。
  - `.pdf`：用 Swift `PDFKit` 探测页数与 `page.string`；有文字层直接导出文本，无文字层（纯图/截图）走离线 Swift `Vision` OCR + 颜色检测流水线。

### 步骤 2：双源/多源结构化提取与校验
- 按用户需求过滤目标题型（例如仅提取选择题，跳过计算应用大题、成绩统计页、交卷成功页）。
- **材料很大时（多文件、数百页、上万题）可以分片并行抽取**：每片产出同一 schema 的 JSON（每题带唯一 `id` 与 `source`），主流程统一合并、判重、质检；先跑通一片再批量，不要把整份大文件塞进单个上下文。
- 统一输出为标准结构化 JSON，每题保留双轨文本：
  - `stem` / `options`：节点数组，文本节点与公式 token 节点混排（可直接渲染 docx/html，见 `docs/schema.md`）
  - `stem_plain` / `options_plain`：纯文本，供搜索、判重、审阅
  - `qtype`（`single` / `multiple`）、`answer`、`note`（校注/勘误说明）、`source`（原始出处）
- 对所有异常页（缺选项、缺答案、公式 OCR 失真、多选异常）生成紧凑裁剪拼图后**用视觉读图一次性核对修正**（不要只靠 OCR 文本）。

### 步骤 3：清洗、跨选项乱序精确去重与专题分类
- 归一化题干与**选项集合（忽略线上平台随机打乱的 A/B/C/D 顺序）**进行精确去重；同题优先保留无损 Word 公式版，并合并记录全部出处。
- 按学科知识体系精准归类，纠正原题库跨章混排错位题。
- 若用户需要公式专项汇总，用「是否含真公式」而非「是否含任何数学符号」判定：单个 `t`、单个变量名不该被标成公式题。

### 步骤 4：生成零依赖原生 Word 文档（`.docx`）
- 使用纯 Python 标准库 `zipfile` + OpenXML 生成规范 `.docx`（无需第三方库），包含：封面标题与整理统计、分类题量汇总、分类去重主干题库（含题型标签/公式标记/参考答案/来源/校注）。
- 版式建议：A4（11906×16838 twips）、页边距 1320、正文 9.5pt、答案行小一号灰字紧跟题目、章节分页。

### 步骤 5：生成零依赖单文件离线交互刷题网页（`.html`）
- 必须做到**单文件、零外链、断网可用、电脑手机自适应**，核心功能标配：
  1. **默认隐藏答案**：未作答前不显示答案；支持「先看答案」按钮。
  2. **点选项即时判分**：答对变绿，答错标红并同时标出正确项。
  3. **独立错题本与累计错次记忆（`localStorage` 持久化）**：答错自动收入错题本并累计错次，支持按错次排序、单题重做（保留错次）、以及 JSON 备份导出/导入。
  4. **纯 HTML/CSS 数学排版**：上下标用原生 `<sup>/<sub>`，严禁引入需要联网的 MathJax/KaTeX CDN。

### 步骤 6：全量自动化质检、交付
交付前必须运行脚本验证并确保全部通过：
1. **数据完整性**：0 空题干、0 缺选项、0 缺答案、答案字母全部落在选项范围内、0 重复题。
2. **Word 兼容性**：`.docx` 内全部 XML 可被 `ElementTree` 无错解析，且 `textutil -convert txt` 退出码为 0；用文本层核对题数/答案数。
3. **HTML 渲染纯净度**：无外链（`grep -o 'https\?://' | wc -l` 为 0）、内联 JS 通过 `node --check`、`STORAGE_KEY` 与旧题册不同。
4. **真实浏览器点测**：错选标红+正确项标绿、进度/正确率/错题数即时更新、刷新后进度保留、重置归零、手机视口无横向滚动。
5. **版式抽检**：`python3 "$S/toolkit/docpreview.py" "成品.docx" --pages 1,9,17`（沙盒内不要用 `qlmanage`，它必然报 `sandbox initialization failed`；原因与替代链路见 cookbook 4.11），看首页/公式页/表格页是否断行、错位。

---

## 三、技术细节速查

具体的 OLE2/MTEF v3 公式解析、Swift `PDFKit + Vision + RGB` 离线识别脚本写法、纯 Python OOXML `.docx` 生成与数学渲染实现规范，按需查阅：

- [references/technical-cookbook.md](./references/technical-cookbook.md)：公式/OCR/docx/html 的完整技术要点与踩坑
- [references/pipeline.md](./references/pipeline.md)：随附脚本的用法、参数与改动入口
