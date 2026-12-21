# Optional verification

[中文说明](#中文说明) · [Agent protocol](protocol.md) · [Offline fixtures](../examples/research_replay.py)

Question Lab separates three decisions. The editor accepts a *question*, an evaluator checks a *submission*, and a proof reviewer or proof assistant can certify a *theorem*. Keep their records separate.

## Try the complete exchange

From the Question Lab directory, use Python 3.10+ and a fresh work path. The replay uses recorded-style fixtures, including simple calibration problems. It makes no network requests.

```shell
python examples/research_replay.py runs/six
python -m qlab assess --batch runs/six/certificate/batch --submission runs/six/certificate/answer.json --out runs/six/certificate/archive/check-2.json
```

Use any of the six strategies directly for ordinary design, authoring and review. Only add `--verifier` when preparing a separate submission check. The remaining stages below apply to that option.

```shell
python -m qlab run --work runs/ideals --workflow certificate --subjects algebraic_geometry --strategies witness_pair --verifier nullstellensatz --profile research --language English --config configs/file.json
python -m qlab resume --work runs/ideals --config configs/file.json
python -m qlab run --work runs/moment --workflow closed_form --subjects real_analysis --strategies adjacent_parameter --verifier expression --config configs/file.json
python -m qlab run --work runs/record --workflow improvement --source paper.txt --strategies record_challenge --verifier packing --config configs/file.json
```

For the last command supply a local excerpt with an explicit baseline, units and hypotheses. Record the publication, version and date in the material. The reader uses the supplied text and selected catalog summaries. A catalog link does not trigger a download or establish priority. A search-capable agent can provide material through `--source` or `--catalog`.

## Stages and data boundaries

1. The designer reads supplied excerpts directly. Only `--extract` requests a separate reader.
2. The same designer specifies the target and checks for degeneracy. Locked axes are checked by the harness.
3. The `verifier` agent selects a declarative check and states its scope and a negative example. The harness validates parameters. It never runs agent-supplied verification code.
4. For built-in expression and rational checks, `calculator` and `crosschecker` independently supply values, methods and reproducible evidence. The second request omits the first response. Equal method labels, mismatched results or inadequate precision stop the workflow. Agents must have appropriate computational tools. The harness can compare returned data but cannot guarantee independence of the computations. A command adapter can invoke a trusted numerical service.
5. The author receives the design and submission requirements without the two calculation records. The reviewer sees the full records and checks alignment, soundness and scope. Only accepted candidates are exported. A requested revision goes back to the author. Change an invalid underlying design in a fresh run.
6. Release only `batch/public/` after checking for accidental disclosures. Its `formats.json` lists the selected verifier and public parameters. Source excerpts, reference values and review evidence belong in `batch/private/review.json`. Treat the private batch as trusted input. Do not give an agent unrestricted access to the work directory.

## Assess a submission

Use a UTF-8 JSON file with exactly two keys, for example `{"id":"QA-…","answer":["ln",2]}`. Copy the actual ID from `public/questions.json`. The evaluator reads the original batch and writes an exclusive record to `--out` with the question, submission, private verification contract and outcome. Use a distinct path for each attempt. Keep archives private. Read `result.status` to determine the outcome. A successful command can record a failed mathematical check.

| Workflow | Verifier | Submission and scope |
| --- | --- | --- |
| `closed_form` | `expression` | Real scalar expression tree. Integer leaves from −1000 to 1000. Unary arrays use `sqrt`, `ln`, `exp`. Binary arrays use `+`, `-`, `*`, `/`. Depth below 20. No code or decimal literals. |
| `exact_value` | `rational` | An integer or rational string checked against two independent records. |
| `improvement` | `packing` | List of rational points in a unit cube. Maximize the minimum **squared** pairwise distance. |
| `improvement` | `cover` | Distinct zero-based subset indices covering every element from 0 through universe minus one. Minimize the number selected. |
| `unknown_construction` | `latin` | Array of square matrices with symbols 0 through order minus one. Every row, column and pair of squares is checked. Submit `{"nonexistence_proof":"…"}` as the answer for independent proof review. |
| `certificate` | `nullstellensatz` | Rational multiplier polynomials in generator order. Each term is `[coefficient, exponent_vector]`. Checks that the sum of products equals one, proving the specified polynomials have no common complex zero. |
| `certificate` | `lp` | `{"x":[…],"y":[…]}` for a maximization problem with nonnegative variables and upper-bound constraints. Checks primal and dual feasibility and exact equality of objectives. |
| `certificate` | `homology` | `{"z":[…],"phi":[…]}` over the binary field. Checks the boundary composition, cycle, cocycle and nonzero pairing. Proves nonvanishing for the supplied chain complex. |
| `certificate` | `sos` | Array of univariate rational coefficient vectors in ascending powers. Checks the sum of their squares equals the polynomial. |
| `proof` | `proof` | A proof or counterexample as text. Exported for independent review. |
| Any research workflow | `external` | Text artifact and a review protocol. Requires a separate verifier. |

Use integer JSON numbers or strings such as `"2/3"` for exact coordinates and coefficients. The implementation limits input sizes. See [checks.py](../qlab/checks.py). Submitted functions, unrestricted symbolic grammars and arbitrary validator scripts are outside this evaluator.

For `expression`, choose 10–60 digits. Reference strings must include at least four extra decimal places. For requested precision d, the reference pair is checked at d+2 and candidates at d, using an absolute difference bounded by 10^(-d) times max(1, absolute reference). This is a numerical screen. Very small values, cancellation and fitted expressions require further checking.

| Outcome | Interpretation |
| --- | --- |
| `NUMERIC_MATCH` / `REFERENCE_MATCH` | Numerical agreement or exact agreement with the recorded rational values. Neither certifies the derivation. |
| `IMPROVED` / `NO_IMPROVEMENT` | Strict improvement over the quoted baseline or no improvement. Neither establishes global optimality. |
| `CONSTRUCTION_VALID` / `CERTIFICATE_VALID` | The supplied data satisfy the selected check. The conclusion depends on the match between the parameters and question. |
| `PENDING_REVIEW` | Only `result.handoff` should be forwarded to a downstream proof or external checker. No automatic Lean execution or proof acceptance. |
| `FAILED` | This submission failed the selected check. This does not prove impossibility. |

## 中文说明

在 Question Lab 目录下运行上面的六流程回放命令。命题系统沿用原来的学科、策略、资料、角色配置、退修与文件续接机制。运行目录用新路径，按请求文件逐轮提交 JSON 数组。校准样例只演示流程，不能据此主张数学创新。

| 入口 | 任务 | 验收边界 |
| --- | --- | --- |
| `closed_form` | 闭式发现 | 两个独立角色核算标量，检查受限表达式树，只记录数值吻合。函数、多参数族与超出语法的特殊函数可交外部验收。 |
| `improvement` | 改进已有结果 | 必须用 `--source` 或 `--refs` 提供含明确数值的原文。核对原文片段、数值和优化方向。支持单位立方体点集的最小距离平方、集合覆盖规模。打破给定基准不等于最优或刷新世界纪录。 |
| `unknown_construction` | 未知构造 | 内置拉丁方及两两正交性检查。提交不存在证明时，交独立证明复核。 |
| `certificate` | 数学证书 | 内置多元零点定理恒等式、线性规划原始与对偶解、模 2 同调配对、一元有理平方和。证书失败只说明本次提交不合格。 |
| `exact_value` | 精确求值 | 两种方法的有理数结果必须相等。候选值与二者比较，数学推导另审。 |
| `proof` | 证明与反驳 | 导出待审记录，转交自然语言复核或 Lean 流程。 |

六种研究方法都能作为普通策略使用，默认由设计员、命题员和独立审题员依次完成。仅在需要独立验收提交物时添加 `--verifier`。研究资料只读取显式提供的文本和摘要，需要检索时可由外部 Agent 准备材料。改进题的本地来源编号是 `local`。题面和验证参数是否等价、核算方法是否充分独立、原始成果是否仍是最新纪录，均需独立审题。

每个提交文件包含 `id` 和 `answer`。只把 `batch/public/` 提供给解题员。运行 `assess` 时用 `--batch` 指向包含私有记录的原始批次。每次指定新的 `--out` 路径，保存题面、提交、验证方案及结果。程序正常退出表示已记录此次评估，数学结论看 `result.status`。等待外部复核时只转交 `result.handoff`，完整记录含私有材料。
