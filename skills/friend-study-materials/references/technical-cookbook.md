# 技术实现速查手册（Technical Cookbook）

本手册为 `friend-study-materials` 技能的配套技术参考，沉淀了在无第三方 Python 库（仅标准库 + macOS 原生 Swift）环境下处理 `.doc` / `.docx` / 扫描截图 `.pdf` 并输出高质量 `.docx` + 独立离线刷题 `.html` 的已验证方案。

---

## 1. Word 97-2003 `.doc` 底层 OLE2 + MTEF v3 公式还原要点

当 `.doc` 文档内嵌 `EMBED Equation.3` 时，`textutil` 会丢弃全部公式。纯 Python 还原路径：
1. **解析 OLE2 Compound File**：读取 512B 扇区 FAT、MiniFAT、Root MiniStream 与 Directory Tree，定位 `WordDocument`、`0Table`/`1Table`（按 `WordDocument` 偏移 10 的 `flags & 0x0200` 判断）及 `ObjectPool/_<id>/Equation Native`。
2. **提取文本流与字段关联**：
   - 从 FIB 读取 `ccpText` (`0x004C`)、`PlcBteChpx` (`0x00FA`/`0x00FE`)、`Clx` (`0x01A2`/`0x01A6`)。
   - 遍历 `PlcPcd` 还原每个字符及其 `FC` 偏移；用 `PlcBteChpx` FKP 解析每个字符的 SPRM：`0x6A03` (`sprmCPicLocation`, 4B int) 与 `0x2A48` (`sprmCIss`, 1=上标, 2=下标)。
   - 遇到域结构 `\x13 EMBED Equation.3 \x14 ... \x15` 时，在域内任意字符上查找与 `ObjectPool/_<pic>` 匹配的 `sprmCPicLocation`（注意 `sprmCFOle2=1` 的对象 ID 常挂在域起始/分隔符上，而非 `\x01` 预览图偏移上）。
3. **MTEF v3 (`Equation Native`) 关键解析坑点**：
   - 跳过前 `hdr_size`（通常 28 字节 `EQNOLEFILEHDR`）及 5 字节 MTEF v3 头。
   - **`CHAR` 记录（`rtype == 2`）**：`typeface` 占 1B（减 128），字符码占 **2B (`uint16`)**；标志位 `opts = (rec >> 4) & 0x0F` 中，`0x01` 是 `xfAUTO`（无后续数据），**`0x02` (`0x20`) 才是 `xfEMBELL`（后跟修饰列表）**，`0x08` 是 `xfLMOVE`（nudge）。
   - **已验证 MTEF v3 常用模板选择器 `selector`**：
     - `1`: `tmPAREN` `(...)`；`4`: `tmBAR` `|...|`
     - `13`: `tmROOT` `\sqrt{...}`；`14`: `tmFRACT` `\dfrac{num}{den}`
     - `15` / `44`: `tmSCRIPT`（`slot[0]` 下标、`slot[1]` 上标，`opts & 0x01` 为 `xfNULL` 空槽）
     - `17`: `tmOBAR` `\bar{...}`；`29`: `tmSUM` 大求和号 `\sum`（注意不要误当 `\hat`，`\hat` 在修饰 `embell == 9` 中）
   - 拼接结果后，务必在 `\pm`、`\sum`、`\times` 等宏紧邻英文字母时补一个空格（避免产生 `\pmzs`、`\sumf`）。

---

## 2. 扫描/截图类大 PDF 离线批量 OCR + 颜色识答案（Swift）

1. **防崩溃与沙盒最小权限**：
   - 先在沙盒内编写 `.swift` 并用 `swiftc -O -module-cache-path /tmp/swift-cache <src>.swift -o /tmp/<bin>` 编译。
   - Vision 处理 `CVPixelBuffer` 时在部分沙盒环境会被 macOS 拦（`IOSurface`，错误码 `-6662`）。实测 **DSH 的 workspace-write 沙盒内可直接运行、不需要放宽**；只有真的遇到 `-6662` 才放宽运行这一条本地 OCR 二进制（不联网），且只放宽这一步，不要给整条流水线长期放权。300+ 页约 1 分钟跑完。
2. **渲染与坐标提取**：
   - `PDFKit` 逐页渲染至 `NSBitmapImageRep`（建议 `1190x1684`，4 线程并发 `DispatchSemaphore(value: 4)`）。
   - `VNRecognizeTextRequest` 设置 `recognitionLevel = .accurate`、`recognitionLanguages = ["zh-Hans", "en-US"]`、`usesLanguageCorrection = true`。
   - 将 Vision 归一化 `boundingBox` 转为自顶向下 `top = 1.0 - (y + h)` 并按 `(top, x)` 排序。
3. **答案圆标 / 高亮像素识别**：
   - 对每行 OCR 文本框左侧 `[x - 0.085, x + 0.008]` 区域统计 RGB 像素：
     - **蓝底白勾 / 蓝色高亮框**：`B >= 180 && (B - R) >= 55 && G >= 90 && R <= 145`
     - **绿底对勾**：`G >= 150 && (G - R) >= 35 && (G - B) >= 35`
     - **红底叉号**：`R >= 180 && (R - G) >= 60 && (R - B) >= 60`
   - 同时扫描左侧选项图标列 `x ∈ [0.02, 0.32], top ∈ [0.18, 0.88]` 聚类圆标纵坐标（排除宽度 > 65px 的“单选题”胶囊条），与文本行对齐。
4. **噪声清洗与视觉抽检**：
   - 自动跳过成绩详情页（含“得分率+答题用时”）和交卷成功页；单独解析“错题练习”页用于反校学生误选的蓝勾答案。
   - 切勿把合法数字选项（如 `"0"`、`"20"`）放进全局黑名单，应结合 `(x, top)` 过滤状态栏、时钟、悬浮球与斜向姓名学号水印。
   - 仅将缺选项/缺答案/公式 OCR 失真的少量异常页裁剪中间题干选项区域拼成 1～2 张拼图 PNG（< 1 MB），用视觉读图一次性核对修正。

---

## 3. 零依赖原生 `.docx` 生成与离线刷题 `.html` 规范

1. **纯 Python `.docx`**：
   - 通过 `zipfile.ZipFile(..., ZIP_DEFLATED)` 写入 `[Content_Types].xml`、`_rels/.rels`、`word/document.xml` 即可被 Word/WPS/Pages/textutil 完美打开；文本用 `xml.sax.saxutils.escape` 转义，中文字体配置 `w:eastAsia="微软雅黑"`，分页符用 `<w:p><w:r><w:br w:type="page"/></w:r></w:p>`。
2. **平衡括号 LaTeX → 纯 HTML/CSS 数学渲染**：
   - 严禁仅用 `[^{}]*` 正则匹配 `\dfrac{...}{...}`（遇到 `\dfrac{(ad-bc)^2}{...}` 或 `\dfrac{A^2}{n_R n_C}` 会因嵌套 `{}` 失败导致 `\dfrac` 泄漏！）。
   - 必须使用栈深度计数 `_extract_brace_arg(s, idx)` 依次解析 `\text`、`\bar`、`\hat`、`\tilde`、`\sqrt`、希腊字母与运算符、`\dfrac`/`\frac`，最后解析 `_{...}` 与 `^{...}`。
   - CSS 样式：`.frac`（`inline-flex` 纵向居中 + `.num` 下边框）、`.overbar`（`text-decoration: overline`）、`.radicand`（`border-top: 1px solid currentColor`）。
3. **刷题交互与错题本架构**：
   - **独立键名**：每套不合并的题库必须使用独一无二的 `STORAGE_KEY`（如 `med_stats_qbank_<主题>_v1`）。
   - **默认隐藏答案**：`.ans-box { display: none; }`，仅在 `.q-card.revealed` 或 `body.show-all-answers` 时展示。
   - **单选与多选兼容**：
     - 卡片带 `data-qtype="单选题"|"多选题"` 与排序后的标准答案 `data-ans="ACDE"`。
     - 单选题点击选项即调用 `gradeCard` 判分；多选题点击选项切换 `.selected`，点击专属「提交本题多选答案」按钮后再判分。
   - **错题本与错次记忆**：数据结构 `wbState[uid] = { inBook, wrongCount, rightCount, lastTime }`，主干题库、底部公式副本与错题本视图通过 `data-uid` 实时同步徽章与收藏状态；提供 JSON 备份导出/导入功能。

---

## 4. 实测补充：从 `.doc` 到 docx + 离线刷题页的完整链路（2026-12 验证）

### 4.1 OLE2 目录树是 BST，不能只沿右链走
- 只跟 `right sibling` 链只能解析出极少数目录项（实测只拿到 3 项）。必须中序递归：`left → 本项 → right → child`，全部按路径注册，之后 `Root Entry/ObjectPool/_1234567890/Equation Native` 才可见。
- 对象存储名是 `_<digits>`，与 sprm 里的对象 ID 比对前先 `lstrip("_")`；否则 249 个域会全部匹配失败。
- 目录项总数（如 1203）与公式对象数（239）是两回事，别混用。

### 4.2 公式对象 ID 挂在域分隔符 `\x14` 上，不在预览图上
- 一段 `\x13 EMBED Equation.3 \x14 <预览图> \x15` 中，`\x01` 预览图字符的 `sprm 0x6A03` 是 **PICF 偏移**（0、590、1299……），拿它去 `ObjectPool/_<id>` 里找必然对不上。
- 真正可用的对象 ID 在 `\x14` 字符的 CHPX 上：`0x6A03` 的 4 字节值就是对象 ID（例：`0x499602D2` = 1234567890 → 存储 `_1234567890`），同字符另带 `sprm 0x080A = 1`。
- 稳妥做法：扫域区间内**任意字符**的 CHPX，取第一个能对上 `ObjectPool/_<id>` 的值。
- 249 个域 vs 239 个对象：10 个对象被重复引用（同一公式在文中出现两次），属正常，不是解析错误。

### 4.3 `Equation Native` 头
- offset 0..3 = `cbHdr`（通常 0x1c = 28）；offset 8 处 = `cbSize`；`body = stream[28 : 28+cbSize]`；`body[0] == 3` 表示 MTEF v3；v3 头共 5 字节。
- 空对象（`cbSize` 很小）解析出空串是正常的：直接丢弃、不留占位，也不要当解析失败。

### 4.4 CHAR 记录与修饰符（EMBELL）
- tag 字节：**低 4 位 = 记录类型**（1=LINE、2=CHAR、3=TMPL、0=END…），**高 4 位 = 选项**。
- CHAR：`typeface = int8 + 128`；字符码 2 字节；`opts & 0x01` = `xfAUTO`（无后续数据）；`opts & 0x02` = `xfEMBELL`（紧跟修饰列表：code 1 字节 + 1 字节空，`0x00` 结束）；`opts & 0x08` = `xfLMOVE`（nudge）。
- **修饰码实测**：`5` = `′`（撇，`t′` 检验）；`9` = 组合抑扬符 U+0302（`Ŷ`）；`17` = 组合长音符号 U+0304（`x̄`）。把 U+0302/U+0304 直接拼在基字符后，Word 与浏览器都会正确叠印。
- 组合字符会让字符串长度变成 2，判断「是否 CJK」要取 `ch[0]`，否则 `ord()` 会抛 `expected a character, but string of length 2 found`。

### 4.5 模板（TMPL）槽位
- 每个 TMPL 的 slots 里会混入 `MARK 11/10` 之类的空标记，**必须先过滤再按位置取**，否则上下标整体错位。
- 过滤后：`ScrBox` = `[下标, 上标]`（**下标在前**）；`RootBox` = `[被开方, 根指数]`；`FracBox` = `[分子, 分母]`；`BigOp` = `[主体, 上标, 下标, 运算符字符]`。
- `ParBox`（括号）的围栏是额外的 CHAR 记录，码位落在 PUA（如 `0xEC07`/`0xEC08`）——**那是括号字形，不是 ½、¼**，围栏请直接用选择器表（1=`( )`、4=`| |` 等）。
- 判重时不要把公式替换成 `#` 再比：那样三个不同公式会变成三条重复题。应按去空白后的纯文本 + 保留公式原样比对。

### 4.6 题量与答案的交叉校验（最省时间的一步）
- 中文题库常在每章末尾给「题号表 + 答案字母表」。**先数答案字母**得到该章题数，再按此切题；用「出现几次 `(A)`」会低估：五选项题、选项与题干同行、共用选项块都会漏。
- 实测：按 `(A)` 粗数得出 460 条幻觉数字；按答案表得到 20/27/36/12/21/10/22/9/15/6 = 178 题，逐章吻合。
- 第 10 章有 6 道选择题**共用一行 A–F 选项**：对无选项的题，若本组最后一题带选项，则整组共享该选项块，标 `shared_options: true`。

### 4.7 中文题库常见脏数据（注意清洗顺序）
- **顺序很关键**：先对原始文本抽表格、标填空线，**再**折叠空白。反了的话表格行被压成一行、`≥3 空格` 的填空线被压成 1 个，之后再也识别不出来。
- 表格：按 `[\r\n\x0b\x0c]+` 切行，找「相邻两行 token 数相同、且后一行除首项全为数字」→ 抽成二维表。
- 填空线：`(?<=[\u4e00-\u9fff])[ \u3000\xa0]{3,}(?=[\u4e00-\u9fff])` → `____`。
- 句中硬回车：两侧都是 CJK 的 `\r/\n` 直接删（「该地急性克 / 山病患者」这类断行）。
- 漏出的答案字母：题干末尾 `[：:]\s*([A-E])$` 且字母正好等于答案 → 删字母、留冒号。
- 数字 `10` 被打成 `l0`：`(?<![0-9A-Za-z])l0(?![0-9])` → `10`。
- 源文档把多个公式对象误嵌成同一个（表现为多题选项全长一样）：这是**源文件的锅**。用 CHPX run 边界核对确认后，按学科常识还原并在题下加注，不要静默改答案、也不要私自改答案表。

### 4.8 公式落地的取舍：线性排版
- docx 里要真·分式得写 OMML，工作量大且易错；**线性排版**（`(ad−bc)²n/((a+b)(a+c)(b+d)(c+d))`、`√(s²)`、`x̄`、`t′`、`χ²`）配真上标/下标 run（`w:vertAlign`）在打印与网页里都够用，且公式仍是纯文本，可编辑、可搜索。
- 分式转线性时：分子/分母含运算符才加括号（`^[A-Za-z0-9.]{1,4}$` 这类短项不加）。
- 上横线用组合字符 U+0304，不要用画线形状去做。

### 4.9 裸 OOXML 生成要点
- 最小部件：`[Content_Types].xml`、`_rels/.rels`、`word/document.xml`、`word/_rels/document.xml.rels`；有页脚再加 `word/footer1.xml`；`docProps/*` 建议带但不是必须。
- 页面：`<w:pgSz w:w="11906" w:h="16838"/>`、`<w:pgMar w:top="1320" .../>`；分页用 `<w:br w:type="page"/>` 或章标题段落加 `w:pageBreakBefore`。
- 表格必须写 `w:tblLayout w:type="fixed"` 并给每列 `w:tcW`，否则不同渲染器列宽会飘。
- 字号单位是**半磅**（`w:sz` 19 = 9.5pt）。
- macOS Quick Look 会把页脚内容排到正文末尾（它不认 `footerReference` 的锚定），这不是文档错误；Word/Pages/WPS 正常。
- 沙盒里做视觉核验**不要用 `qlmanage`**（见 4.11），改用 `toolkit/docpreview.py`。

### 4.10 离线刷题页的验收清单
- 单文件：`grep -c 'src=\|@import'` 为 0；数据用 `window.__DATA__` 注入，不 fetch。
- 存储键按题册固定（`<题库>_<题数>_v1`），且与旧题册不同；不要用内容哈希做键（改一个错别字就会换键、清空朋友进度）。
- 状态结构：`{v:1, answered:{id:{k,ok,t}}, wrong:{id:{n,last}}}`，加载时做版本兜底。
- 必测项：错选标红 + 正确项标绿、正确率与错题数即时更新、错题本按错次排序、重做累加错次、刷新保留、重置需二次确认、390px 视口 `scrollWidth === innerWidth`、表格与上下标渲染正常。
- 手机宽度下可以隐藏次要统计（如「错题」计数），但判分反馈不能省。

### 4.11 沙盒内预览：`qlmanage` 必失败，改用 docx→HTML→PDF→PNG
- **根因**：`qlmanage` 启动时要再 `sandbox_init` 套一层自己的沙盒，在外层 seatbelt 里必然被拒，报 `sandbox initialization failed: Operation not permitted`（退出码还是 0，容易误判成功）。这不是参数问题，加 `-s`/`-p`/换输出目录都无效；只能放宽沙盒（每台机器每次授权），不适合当常规流程。
- **替代链路**（全部在沙盒内可跑）：`textutil -convert html` → Chrome `--headless=new --no-sandbox --print-to-pdf` → PDFKit 光栅化成 PNG。
- 脚本：`python3 toolkit/docpreview.py 文件.docx --pages 1,9 --scale 2.2`（`--all` 全页、`--text` 附带纯文本）。支持 `.docx/.doc/.rtf/.html/.pdf`；缺 `bin/pdfraster` 时自动 `swiftc -module-cache-path /tmp/swift-cache` 编译。
- 细节：`textutil` 导出的 HTML 没有 `@page`，需注入 `@page{size:A4;margin:2.33cm}` 才能对上 Word 的 1320 twips 页边距；章标题段落（`<p><b>第X章`）注入 `page-break-before:always` 才能还原分页；`swiftc` 默认把模块缓存写到 `/var/folders`（沙盒只读），必须显式指定 `-module-cache-path`。
- **保真度**：字体名会退化成系统字体、页脚页码不出现、分页与 Word 细节有 ±1 页差；用于看结构/表格/上下标/断行足够，**精确分页仍需 Word/Pages**。
