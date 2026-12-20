# 先验题与文献衍生题

如果要测模型能否独立重现一项已有结论，用 `benchmark`。如果要从同一篇论文出发，改变条件、组合对象或提出未知问题，用 `literature`。建议按论文或结果族分组，分别报告两类成绩。即使题目没有署名，模型仍可能见过原论文。

## 从 GitHub 定位定理

在源码目录使用 Python 3.10 或更新版本。第一步联网同步固定版本的目录。如果已有同一版本的目录，直接复用。导入命令只读指定手稿下的 TeX 文件，不运行 TeX。输出文件和任务目录均应使用新路径。

```shell
python sync_openai.py --out catalogs/math.json
python -m qlab import-tex --catalog catalogs/math.json --id oa-180-01 --path build/paper.tex --label thm:main --context 49-55 --out catalogs/graph.json
python -m qlab import-tex --catalog catalogs/math.json --id oa-345-01 --path build/sections/introduction.tex --label thm:spheres --context 5-8 --out catalogs/sphere.json
python -m qlab run --work runs/prior --config configs/file.json --workflow benchmark --statement catalogs/graph.json --statement catalogs/sphere.json --mode prove
python -m qlab resume --work runs/prior --config configs/file.json
```

文件模式中，先交给命题员 `author-0.request.json`，将返回数组保存为 `author-0.reply.json` 再执行 resume。下一步使用独立会话复核 `review-0.request.json`。每次保存回复后再次 resume。自动运行方式见 [Agent 接口](protocol.md)。

| 手稿 | 定义行 | 定理行 | 容易丢失的条件 |
|---|---|---|---|
| [三正则平面二分图](https://github.com/openai/math/blob/d8a83e95f2784780115951f4e26343f0de305676/preprints/Paired-states-and-Hamiltonian-cycles-in-cubic-bipartite-planar-graphs-September-24-2026/build/paper.tex#L79-L82) | 49–55 | 79–82 | 删至多两个顶点后仍连通，须找到一个覆盖全部顶点的环 |
| [黎曼球面上的闭测地线](https://github.com/openai/math/blob/d8a83e95f2784780115951f4e26343f0de305676/preprints/Infinitely-many-closed-geodesic-images-on-every-Riemannian-sphere-September-24-2026/build/sections/introduction.tex#L11-L15) | 5–8 | 11–15 | 所有维数 n ≥ 2、所有光滑度量、素性及几何像两两不同 |

[中文题面](../examples/benchmark/public/questions.md) 可直接用于盲测。[来源索引](../examples/benchmark/index.json) 只保留题号和来源定位，复现时可对照记录摘要。实际运行的私有目录另存原陈述和定义。

## 导入自己的材料

```shell
python -m qlab import-tex --tex paper.tex --label thm:main --context 2-4 --out catalogs/local.json
python -m qlab run --config configs/file.json --work runs/decision --workflow benchmark --statement catalogs/local.json --mode decide
```

仅支持 UTF-8 文本中的 theorem、lemma、proposition、corollary 环境。环境开头可有简短的方括号标题，紧接唯一的 `\label{...}`。用 `--context` 选取定理前的定义行，可重复，每段不超过 60 行，按顺序且不重叠。若无需额外定义可省略。只支持简单 TeX，不展开宏、嵌套文件或交叉引用。检查所选行是否完整、自含，排除证明、作者信息和无关指令。来源文件指纹和记录指纹用于核对版本，不能证明作者身份或定理成立。

| 模式 | 公开要求 | 注意事项 |
|---|---|---|
| prove | 忠实证明主张 | 默认。不可增加假设、缩小范围或改写成条件结论 |
| decide | 判断真伪并证明或给出反例 | 仅抽取论文正向结论会产生类别偏差，不能以猜中真值代替证明 |
| recover | 求出被隐藏的量并证明 | 单条记录，用 `--hide` 指定原文中唯一出现的答案片段。例如 `--mode recover --hide "180"`。先核对其余条件能唯一确定目标 |

## Review contract

The harness sends the author only the selected mathematical text, task instructions and mode. In recover mode the specified span becomes `[HIDDEN]`. Only check flags return to the author on a recovery revision. The reviewer sees the original claim and checks definitions, hypotheses, quantifiers, conclusion and disclosure. Each reply adds a `checks` object to the usual review fields.

```json
[{
  "id": "copy the candidate ID",
  "verdict": "REVISE",
  "note": "The draft only covers the round metric.",
  "checks": {
    "definitions": true, "hypotheses": false, "quantifiers": false,
    "conclusion": true, "no_leak": true
  }
}]
```

Acceptance requires five positive checks. Simple string filters catch literal disclosures. Semantic equivalence and indirect hints require independent review. Keep the work directory and review index private. Distribute only `batch/public`. A source marked `source_claim_unverified` records a manuscript claim awaiting independent mathematical verification. No proof is supplied to the solver or graded here.
