# `questions.json` 数据结构

题库的唯一真源。`make_docx.py` 与 `make_html.py` 都只依赖这个文件——只要把 JSON 组装成下面的形状，就能直接出可打印 Word 与刷题网页。

## 顶层

```json
{
  "meta": { ... },
  "questions": [ ... ]
}
```

### `meta`

| 字段 | 类型 | 说明 |
|---|---|---|
| `title` | string | 题册标题（docx 封面、html `<title>`） |
| `source_doc` | string | 来源文件名，显示在副标题 |
| `total` | number | 题数（html 的 `0 / N` 用它） |
| `formula_count` | number | 含公式题数 |
| `chapters` | number[] | 章号列表（docx 副标题统计章数） |
| `duplicates` | array | 判重结果，可为 `[]` |
| `storage_key` | string | **可选**。刷题页的 localStorage 键。缺省时按标题哈希自动生成；建议显式写成 `<题库>_<题数>_v1` 并保持稳定 |

### `questions[]`

| 字段 | 类型 | 说明 |
|---|---|---|
| `id` | string | 唯一 ID，建议 `C<章>-<两位题号>`；刷题页用它存进度 |
| `chapter` | number | 章号 |
| `chapter_title` | string | 章标题（docx 分页、html 章节筛选、来源行都用它） |
| `no` | number | 章内题号 |
| `qtype` | string | `single` / `multiple`（当前导出器按单选交互实现） |
| `stem` | node[] | 题干节点 |
| `table` | string[][] \| null | 题干里的表格（第一行为表头） |
| `options` | `{key, nodes}[]` | 选项，`key` 为 `A`…`F` |
| `answer` | string | 答案字母，多选写成 `AC` |
| `shared_options` | boolean | 本组题共用一组选项时为 true（仅标注用） |
| `formula` | boolean | 是否含真公式（影响 `【公式】` 标记与筛选） |
| `note` | string \| null | 校注/勘误，显示在答案下方 |
| `source` | string | 出处，如 `统计习题2022·第九章第15题` |
| `stem_plain` | string | 题干纯文本（搜索、判重、审阅） |
| `options_plain` | string[] | 选项纯文本 |
| `duplicate_of` | string \| null | 与哪一题重复 |

## 节点（node）

题干与选项都是「节点数组」，允许文本与公式混排：

```json
{"k": "t", "v": "某组数据的均值 "}
{"k": "m", "v": [ ["bar", [["t","x"]]] ]}
```

## 公式 token

`{"k":"m","v":[...]}` 里的 `v` 是 token 数组，token 本身也是数组，首元素是类型：

| token | 含义 | 渲染结果（docx / html） |
|---|---|---|
| `["t", "x²"]` | 普通文本 | 原样 |
| `["f", "log"]` | 函数名 | 原样（斜体化可自行加） |
| `["cjk", "均"]` | 中文字符 | 原样 |
| `["sup", [tok…]]` | 上标 | `w:vertAlign=superscript` / `<sup>` |
| `["sub", [tok…]]` | 下标 | `w:vertAlign=subscript` / `<sub>` |
| `["frac", numToks, denToks]` | 分式 | 线性化为 `num/den`（必要时加括号） |
| `["sqrt", radToks, idx]` | 根号 | `√(rad)`，`idx` 为根指数或 `null` |
| `["bar", toks]` | 上横线 | 每个字符后加 U+0304 |
| `["ul", toks]` | 下划线 | 原样输出（下划线样式另加） |
| `["big", op, subToks, supToks, mainToks]` | 大运算符 | `op` + 下标 + 上标 + 主体 |
| `["pile", [lineToks…]]` | 多行堆叠 | 用「；」连接 |
| `["mat", rows, cols, cells]` | 矩阵 | 行内用「；」、列内用空格连接 |

## 最小可用示例

```json
{
  "meta": {"title": "小测", "source_doc": "自制", "total": 1,
           "formula_count": 1, "chapters": [1], "duplicates": [],
           "storage_key": "demo_1_v1"},
  "questions": [{
    "id": "C1-01", "chapter": 1, "chapter_title": "第一章 举例", "no": 1,
    "qtype": "single",
    "stem": [{"k":"t","v":"样本方差的分母是："}],
    "table": null,
    "options": [
      {"key":"A","nodes":[{"k":"t","v":"n"}]},
      {"key":"B","nodes":[{"k":"t","v":"n − 1"}]},
      {"key":"C","nodes":[{"k":"m","v":[["frac",[["t","n"]],[["t","2"]]]]}]},
      {"key":"D","nodes":[{"k":"t","v":"n + 1"}]}
    ],
    "answer": "B", "shared_options": false, "formula": true,
    "note": null, "source": "自制·第1题",
    "stem_plain": "样本方差的分母是：",
    "options_plain": ["n", "n − 1", "n/2", "n + 1"],
    "duplicate_of": null
  }]
}
```

生成：

```bash
python3 skills/friend-study-materials/pipeline/make_docx.py questions.json 小测.docx
python3 skills/friend-study-materials/pipeline/make_html.py questions.json 小测.html
```

> 真正跑一遍的完整例子见仓库 `examples/`（6 道题的 JSON、docx、html 都在里面）。
