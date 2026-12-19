# MathBench

本地题库包含 450 道短答题和 250 道 Lean 形式化证明题。通用入口为 `mb.py`，短答和 Lean 题的分阶段证明流程使用 `scripts/proof/harness.py`。

## 安装与查题

使用 Python 3.10 或更新版本。以下示例在仓库根目录的 PowerShell 中运行。

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\mb.cmd list --limit 5
.\mb.cmd show MB15-OWN-P011 --prompt
.\mb.cmd --help
```

题库已随仓库提供。通用 CLI 支持 agent 交接、API 解题、判分、证明复核与修订。仅在需要本地 Lean 编译时运行 `powershell -File scripts/setup_lean.ps1`，安装 elan 和固定版本的 mathlib。通用 CLI 的 sync 命令会联网更新题库并可能下载官方基线，基线仅供本地使用。

## 直接调用 API 批量测试

在当前进程中配置可信服务的 `MB_BASE_URL` 和 `MB_API_KEY`。使用 MiniMax 中国区时，Chat Completions 地址前缀为 `https://api.minimax.cn/v1`。密钥通过环境注入，请勿写入脚本、命令行参数或仓库。以下命令直接请求 API，无需客户端登录。

```powershell
.\.venv\Scripts\python.exe scripts/proof/batch.py trial01 MB13-OWN-P071 MB15-OWN-P015 MB14-OWN-P050 MB14-T4S-P042 --model DeepSeek-Flash --effort max --no-reference
```

批量入口按给定顺序逐题运行，每题使用独立目录和计时，汇总在 `runs/proof/<批次名>/batch.jsonl`。API 错误会停止队列。单题和批量入口均可按需设置 `--effort`，仅在支持 reasoning_effort 的 Chat Completions 接口使用。DeepSeek 同时发送 `thinking.type=enabled`，档位是请求值。批量入口仅支持无解析，有解析请逐题提供对应文件。

## 每次运行选择模型

每次用 `--model`（或 `--solver`）指定解题模型。`--coach` 指定提示模型，`--reviewer` 指定复核模型。省略的角色沿用本次解题模型。各角色始终使用独立会话。模型 ID 原样发送给对应 API，包括 ID 中的斜杠。

先在本地环境设置 `MB_BASE_URL` 和 `MB_API_KEY`。地址包含服务所需的版本前缀，例如 /v1。默认协议为 chat-completions，可通过 `MB_PROTOCOL` 改为 anthropic。解题和复核服务需要支持工具调用。

下例中的模型名请替换成服务端实际 ID。每次使用新的实验名。提供仓库外的 UTF-8 Markdown 解析路径，或指定 `--no-reference`，两者必须且只能选一个。

```powershell
# 无解析组，提示员和复核员独立判断
.\.venv\Scripts\python.exe scripts/proof/harness.py MB15-OWN-P011 trial03 --no-reference --model model-x --coach model-y --reviewer model-z

# 有解析组，三个角色使用同一个模型
.\.venv\Scripts\python.exe scripts/proof/harness.py MB15-OWN-P011 trial01 ..\reference.md --model model-x

# 分别选择模型
.\.venv\Scripts\python.exe scripts/proof/harness.py MB15-OWN-P011 trial02 ..\reference.md --model model-x --coach model-y --reviewer model-z
```

如需跨服务运行，为相应角色成对设置地址和密钥。未单独配置的角色使用公共服务。单独配置服务时，协议默认 chat-completions，可用对应的协议变量调整。

| 角色 | 地址 | 密钥 | 协议 |
| --- | --- | --- | --- |
| 解题 | MB_SOLVER_BASE_URL | MB_SOLVER_API_KEY | MB_SOLVER_PROTOCOL |
| 提示 | MB_COACH_BASE_URL | MB_COACH_API_KEY | MB_COACH_PROTOCOL |
| 复核 | MB_REVIEWER_BASE_URL | MB_REVIEWER_API_KEY | MB_REVIEWER_PROTOCOL |
| 形式化 | MB_FORMALIZER_BASE_URL | MB_FORMALIZER_API_KEY | MB_FORMALIZER_PROTOCOL |

运行目录的 `case.json` 记录题号、各角色模型 ID 和实验模式（`with-reference` 或 `no-reference`）。API 调用可能产生费用，程序没有金额上限。

## Lean 题的自然语言证明与形式化

```powershell
.\.venv\Scripts\python.exe scripts/proof/harness.py MB14-T4S-P034 proof01 --no-reference --model model-x --reviewer model-y --formalizer model-z
```

正式证明题自动分阶段运行。先配置本地 Lean 环境，或通过 `MB_MATHLIB_DIR` 指向已构建的 Mathlib 9b397f5 目录。每次运行可单独指定 `--formalizer`，默认沿用解题模型，使用独立会话。

### 1. 自然语言证明与结构化蓝图协议

仅 `formal_proof` 题启用。自然语言解题员从原题声明出发，不接收开局提示或参考解析。最终稿必须以单独一行 `PROOF:` 开头，给出完整自然语言证明，并包含恰好一个 ```json` 代码块，内容遵循稳定协议 `mathbench-proof-blueprint-v1`：

```json
{
  "protocol": "mathbench-proof-blueprint-v1",
  "final": "L3",
  "lemmas": [
    {
      "id": "L1",
      "statement": "辅助引理 1 的精确命题",
      "proof": "引理 1 的完整证明",
      "deps": [],
      "search_terms": ["Nat.add_comm", "Finset.sum"]
    },
    {
      "id": "L2",
      "statement": "辅助引理 2 的精确命题",
      "proof": "引理 2 的完整证明",
      "deps": ["L1"],
      "search_terms": ["Finset.sum_comm"]
    },
    {
      "id": "L3",
      "statement": "原题目标的命题",
      "proof": "由引理 1 和引理 2 推出题面结论，包含全部分情况与计算",
      "deps": ["L1", "L2"],
      "search_terms": ["Nat.div_add_mod"]
    }
  ]
}
```

协议校验规则（字段缺失、空值或结构错误都会把具体错误退回 solver 修订）：

- 顶层只允许 `protocol`、`final`、`lemmas`；`protocol` 必须等于 `mathbench-proof-blueprint-v1`，`lemmas` 非空且最多 64 个。
- 每个引理只允许 `id`、`statement`、`proof`、`deps`、`search_terms`；五个字段均必填，字符串非空。
- 引理 `id` 唯一；`deps` 只能引用已存在的 id，不能自依赖、不能重复，整张依赖图必须无环。
- `search_terms` 为 1 到 8 个非空 Mathlib 检索建议。
- `final` 必须存在；从最终节点沿 `deps` 能到达所有引理（依赖闭包覆盖全部引理）。
- `INCOMPLETE PROOF:` 不被接受；`PROOF:` 正文和蓝图代码块缺一不可。

结构校验通过后，独立无状态复核员每次都会收到原题、完整证明稿和全部蓝图（含所有引理、依赖与最终节点），从头复核全部步骤与依赖，不沿用上次对话。复核员严格返回 `ACCEPT` 才通过；`GAP` 及修订建议退回 solver 重写完整证明和蓝图。只有严格 `ACCEPT` 才保存带版本号的已复核图与证明：

- `reviewed/v<n>.proof.md`：第 n 版完整证明稿；
- `reviewed/v<n>.blueprint.json`：第 n 版已复核蓝图与复核信息；
- `reviewed/v<n>.review.txt`、`reviewed/v<n>.json`、`reviewed/index.json`；同时保留 `accepted.md` 作为最新版兼容别名；不同版本不会互相覆盖。

**注意：自然语言复核员的 ACCEPT 只是自然语言数学复核，不等于 Lean 认证。** 最终是否成立仍由 Lean 编译器验收。复核只保证稿件的数学审查，不把蓝图当作形式化证明。

### 2. 依赖顺序有界检索与独立 formalizer

通过自然语言复核后，harness 按蓝图的依赖拓扑顺序（被依赖的引理先查）调用现有 `mathbench.leanenv.lean_search(item, query, src="local")` 做有界批量预检索：

- 每个引理最多取前 2 个 `search_terms`，整批最多 12 次查询；查询词规范化去重；
- 每次最多保留 4 行命中，单行截断到 240 字符，整批最多 24 个候选，并限制注入提示的总字符数；
- 所有结果标记为 `[candidate]` 未验证候选，不是已证明事实，formalizer 需用 `lean_check` 或实际编译验证；
- 索引保存到 `search_index_v<n>.json`（含顺序、每个查询是否成功及候选列表），不保存全量原始输出。

formalizer 仍是独立模型和独立会话，只接收原题、复核稿、已复核蓝图（版本 n）和候选索引，不接收参考解析；可以主动调用本地 `lean_search` 和 `lean_check`。正式提交始终调用未修改的 `mathbench.grade.grade_lean` 针对原题声明验收。

### 3. 失败分流与 MATH_GAP / MISSING_LEMMA 协议

- 普通编译错误（类型不匹配、策略失败等）：只把编译诊断、上次提交和原题/复核稿反馈给同一个 formalizer 角色继续修订，不退回 solver 重新解题。
- 诊断中出现未知标识符（如 unknown identifier/constant）：harness 从诊断提取标识符，按上限做本地补检索，把候选标为未验证并连同诊断返回 formalizer；仍不退回 solver。
- formalizer 需要额外本地声明检索时，可直接返回一行结构化请求：
  `MISSING_LEMMA: {"queries": ["Finset.sum_comm", "Nat.add_comm"], "reason": "可选说明"}`
  最多 6 个非空查询词；harness 做有界本地补检索（最多 4 个查询、8 个候选），保存 `missing_lemma_v<n>_f<k>.json` / `supplemental_v<n>_f<k>.json` 并把候选返回 formalizer。该请求不计为 Lean 提交。
- formalizer 认为复核稿数学上有缺口时，返回：
  `MATH_GAP: {"node": "L2", "reason": "该引理证明缺少收敛性论证"}`
  `node` 必须是当前蓝图中的引理 id；harness 将记录 `math_gap_v<n>_f<k>.json` 并退回 solver 做完整修订（重新附带原题、当前复核稿、蓝图和缺口原因）。新稿必须重新通过蓝图格式校验和独立复核员复核，产生新的版本 n+1 后才重新交给 formalizer；旧依赖图不会被复用为已通过。不会因普通 Lean 报错触发重解。
- 自然语言阶段与 Lean 阶段共享同一 7200 秒截止时间和 300 次模型请求回合上限（提示检查单独计次），不会因阶段切换重置。所有校验、复核、检索索引、编译诊断、grade 结果、MISSING_LEMMA/MATH_GAP 文件使用全局或版本化命名，不覆盖不同版本日志。

## 监控与提示（自然语言与 Lean 阶段共用）

自然语言求解员和 Lean formalizer 的每次会话都使用原有 `scripts/proof/checkpoints.py` 的 `Monitor`：

1. 首轮无提示：第一次模型请求前不会注入任何提示，只在同一对话已有后续消息时注入。
2. 每 600 秒定时观察一次，取最近 10 分钟内最多 8 个已完成模型回复；提取 reasoning 字段，没有 reasoning 时使用可见输出文本和工具输入/结果作为证据。
3. 至少 3 个不同回合重复同一路径或实验且无新引理、纠错、反例或验证进展时，才允许 coach 判定 loop；提示经结构校验后写入当前对话（`coach feedback:` 用户消息），保持同一对话上下文。
4. 工具失败、无效工具参数、离线策略拒绝、超时和修复工具故障的过程属于工具问题，不视为数学循环；即使 coach 输出 loop，只基于失败/待定工具结果的判定也会被抑制为 insufficient-evidence。
5. 有解析组中解析只提供给提示员和复核员；无解析组完全不读取、不保存解析，提示员只看到题面和近期活动。solver、formalizer 及其工具始终不接收参考解析或 API 密钥。

客户端接口保持兼容：`client(role, model)` 工厂、`complete(system=..., messages=..., tools=...)`、`tool_result_messages(results)`，每次新会话首次请求的 `messages` 长度为 1（系统提示单独传递）。

## 统一运行统计

每次运行在 `runs/proof/<实验名>/stats.json` 写入统一统计（原子写入，启动即创建，成功、异常、超时均可查）：

- `roles`、`models`、`by_role_model`：每个角色（solver/reviewer/formalizer/coach/harness）及每个模型的调用次数、错误数、耗时与 tokens 汇总；
- tokens 同时兼容现有 API 的 `input_tokens`/`output_tokens`/`cache_read_tokens`/`cache_write_tokens` 和 MCode 风格别名（`prompt_tokens`/`completion_tokens`、`cache_read_input_tokens`/`cache_creation_input_tokens`、嵌套 `prompt_tokens_details.cached_tokens` 等）；`cache_accounting` 明确区分缓存口径：
  - `included_in_input`：缓存读取已包含在输入 tokens 中（如 chat-completions/OpenAI 口径），不再重复计入；
  - `separate_from_input`：缓存读写与输入 tokens 分开统计（如 anthropic 口径）；
  - `unspecified`：无口径元数据时保留原始输入并单独统计缓存字段；
- `tools`：总工具次数与失败次数、按工具名和角色分布（包括模型主动调用和 harness 预检索）；
- `monitor`：定时观察次数、loop 判定次数、排队与注入提示次数、不可用/错误次数及按会话统计；
- `grading`：grade_lean 调用次数、耗时与通过/失败/不可用计数；
- `routing`：按时间记录路由（validator->solver、reviewer->solver、reviewer->formalizer、formalizer->solver MATH_GAP、formalizer->formalizer MISSING_LEMMA/unknown-lemma-search/compile-feedback、grader->complete PASS 等）；
- `status` / `final_status` / `verdict` / `error` / `elapsed_seconds` / `budget.turns_used`：最终状态，失败时含错误类型与信息。

## 离线 mock 回归测试

所有回归测试均为离线 mock，不访问网络、不调用真实模型、不需要 Lean 安装或安装依赖：

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -p "test_proof_flow.py" -v
# 或
.\.venv\Scripts\python.exe tests/test_proof_flow.py
```

覆盖蓝图协议门控、solver 修订、独立复核 GAP/ACCEPT、有/无解析角色边界、MISSING_LEMMA/未知引理补检索/MATH_GAP 分流、依赖顺序有界检索、Monitor 无 reasoning 与工具故障抑制、统一统计，以及短答题兼容流程。

## 证明与复核流程（短答）

1. 解题员只看到题面、通用规则、证明要求和工具说明。有解析组向提示员和复核员提供解析。无解析组不读取、不保存解析，提示员只依据题面和近期解题记录判断。
2. 每份草稿开始后每 600 秒，提示员检查最近 10 分钟最多 8 个已完成的模型回复，结合服务返回的推理片段（如有）、工具输入及结果；没有返回的内部推理时使用可见输出。没有返回的内部推理无法观察。
3. 至少 3 个不同回合重复同一路径和结果，且没有新验证、纠错或证明进展，才可判为 loop。只有通过校验的 loop 提示会在下一次模型请求前加入当前对话。进展、证据不足、等待请求、工具故障或提示服务失败均不触发提示。
4. 独立复核员依据题目和提交稿检查证明，有解析组额外提供参考解析。GAP 携带修订建议，解题员据此重写完整证明，重新独立复核。仅接受明确的 ACCEPT 和规定的证明、答案格式。模型认可不等同于形式化验证。
5. 每次运行共享 7200 秒和 300 次解题、复核及形式化请求，提示检查单独计次。单次输出上限为 64000 tokens，提示检查为 8192。网络请求与工具退出可能延迟实际结束。状态保存在 `runs/proof/<实验名>/status.json`，统计保存在同目录 `stats.json`。

## 隔离与数据

部分解题过程和提交稿会发送到配置的服务。有解析组还会向提示与复核服务发送解析。请先确认服务可信。运行目录包含解析、回复、工具记录等敏感材料，默认被 Git 忽略。发布时只选源码和题库。

Python 工具每次启动独立解释器，限制导入，清理子进程环境，并对常见网络操作设防。支持纯 Python 和简单的 python heredoc 包装，始终只执行 Python。**这些措施无法提供系统级安全隔离。** 请在一次性隔离环境运行，限制网络出口，避免挂载个人文件。若实验要求严格防止工具读取解析，应另行使用独立文件系统隔离工具进程。

题目、通用指令和答案承诺哈希来自 [MathBench](https://mathbench.ai/)，依照 [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) 整理为 JSON，保留逐题来源链接并从页面恢复部分 LaTeX 公式。哈希用于后续核验，仓库不附答案、参考解析、基线分数或实验结果。
