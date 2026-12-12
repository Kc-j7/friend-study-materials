# 示例：6 道自制题，跑通全流程

这里的题目、表格、公式都是现编的（不是任何人的真实试卷），用来演示 `questions.json` 的结构，以及两个导出器的效果。

| 文件 | 说明 |
|---|---|
| `questions.json` | 6 题 / 2 章 / 4 题含公式；含一张题干表格、一个上横线、一个分式、一个根号、一个五选项题 |
| `out/示例题库6题.docx` | 打印版：分章、每题带答案+出处、第 2 章第 2 题带校注 |
| `out/示例题库6题.html` | 刷题页：单文件、`storage_key = demo_stats_6_v1` |

重新生成：

```bash
cd ../..            # 回到仓库根目录
python3 skills/friend-study-materials/pipeline/make_docx.py examples/questions.json "examples/out/示例题库6题.docx"
python3 skills/friend-study-materials/pipeline/make_html.py examples/questions.json "examples/out/示例题库6题.html"
```

`questions.json` 的字段含义见 [../docs/schema.md](../docs/schema.md)。
