# MathBench

[English](#overview) · [中文说明](#中文说明) · [Question Lab](question_lab/README.md) · [Acknowledgments](#acknowledgments)

## Overview

[Architecture and diagrams](architecture.md) · [Contributing and repository rules](CONTRIBUTING.md) · [Step-5 review traces](evaluations/step5/README.md)

The solver writes a natural-language proof. After review, a formalizer proves the fixed Lean goal and a fresh checker audits the submission. The architecture guide shows the revision paths and links to the separate direct-model evaluation workspace. Those records describe runs outside the proof harness.

This independent project provides two tools for working with mathematical problems. The **proof harness** runs a solver, checks each draft and routes formal proofs through Lean 4. **Question Lab** helps authors design and review new problems, including questions whose answers are unknown.

The initial collection contains **450 short-answer problems and 250 formal proof problems** from [MathBench](https://mathbench.ai/). You can inspect the collection offline, run an evaluation against a model API, or use the authoring tools separately.

| Goal | Entry point | Output |
| --- | --- | --- |
| Browse problems, prepare agent handoffs, grade or revise submissions | [General CLI](mb.py) | Item prompts and local run records |
| Run selected items with a published cloud Agent | [TRA channel](#run-with-a-tra-cloud-agent) | Session events, usage and submissions for local grading |
| Solve and review a single problem | [Proof harness](scripts/proof/harness.py) | Drafts, review checklists and a verdict |
| Evaluate an ordered list of problems | [Batch runner](scripts/proof/batch.py) | Per-item directories and a JSONL summary |
| Design and review new questions | [Question Lab](question_lab/README.md) | Public questions and private design records |

## Installation and offline examples

Use Python 3.10 or later. Run the PowerShell examples from the repository root. On Linux, use the virtual environment's `bin/python` executable in place of `.venv/Scripts/python.exe`.

```powershell
python -m venv .venv
./.venv/Scripts/python.exe -m pip install -r requirements.txt
./.venv/Scripts/python.exe mb.py list --limit 5
./.venv/Scripts/python.exe mb.py show MB15-OWN-P011 --prompt
./.venv/Scripts/python.exe mb.py --help
```

The collection is included. The optional `sync` command contacts the upstream site and may download baseline results for local use. Lean is only required for local formal verification.

## Run with a TRA cloud Agent

Preview exactly what the runner will submit. This command works offline without TRA or a model key and writes no files.

```sh
python mb.py run --channel tra --ids MB16-T4S-P347 --dry-run
```

Each initial message contains only the item's statement labels and text, in order. Common instructions, short-answer targets, references and role assignments stay out of the message. Review the Agent's own instructions separately. This is a custom evaluation protocol. Record the Agent version when comparing results.

For a live run, install the `tra` CLI with support for blocked computers, sign in with `tra auth login` and check `tra auth status --format json`. You need a Workspace with compute access. Review your own Agent Markdown file with `tra apply solver.md --dry-run`. It defines the model, tools and instructions. You can also use a leader with previously published sub-agents.

The following command publishes the Agent, pins its returned version for this batch and starts one Session per explicit ID. Each Session requests one computer with general internet access blocked. The Engine control host stays reachable. The runner needs connectivity. Model and compute usage may incur charges.

```sh
python mb.py run --channel tra --agent solver.md --ids MB15-T4S-P072 MB16-T4S-P347 --parallel 2 --run-id trial
```

- Use `--environment-id` for a ready environment revision. For personal models, use repeatable `--vault-id` and, if needed, `--providers '{"moonshotai":{"credential_id":"<id>"}}'`. Pass IDs only. Keep credentials in TRA.
- The runner takes the last Agent message after a completed turn. For file output, set `--response-path /workspace/response.md` or, for formal items only, `--response-path /workspace/solution.lean`. Configure the Agent to write that file. File access can wake a paused computer and incur charges.
- Match the existing grader's input. A short answer needs a proof and a final `FINAL ANSWER:` line. A Lean submission needs the theorem declaration and proof, without repeating the item header. Use a final fenced Lean block in Markdown. The runner wraps a raw `.lean` file in that fence.
- `--parallel` bounds outstanding Sessions in this batch (default 1). Watch one with `tra sessions connect <session-id>`. Ctrl+C and `--max-seconds` (default six hours, checked between operations) stop local observation. Cloud work can continue.

Collect an interrupted run with the original Workspace and item bank. Recovery only checks recorded Sessions. It never republishes the Agent, starts another Session or resends a question.

```sh
python mb.py run --channel tra --run-id trial --resume
```

An unconfirmed submission stops the launch queue. Check `tra sessions:events list --session-id <id>` or `tra sessions list` if no ID was recorded. Check which items actually started before starting a separate run for outstanding items. A terminal error or missing response leaves the item ungraded and returns a nonzero exit code. The report only counts collected submissions. Compare its count with `manifest.json` before drawing conclusions.

Inspect `runs/trial/tra/<item-id>/` for local submission state, the latest Session snapshot with usage and the public Session event list collected at idle. This feed omits private helper traces. Keep run data and `tra-lock.json` private. Review the collected files before grading. Lean grading requires a local Lean setup. Independent short-answer review can call a model.

```sh
python mb.py grade --run trial
python mb.py report --run trial
```

## Author a problem

[Question Lab](question_lab/README.md) runs independently with the Python standard library. Try the recorded example first. It makes no model requests.

```powershell
Push-Location question_lab
python examples/replay.py runs/grid
Get-Content runs/grid/batch/public/questions.md -Encoding utf8
Pop-Location
```

Choose a subject and a strategy. The designer reads the material and proposes a task. The author writes a self-contained question and an independent reviewer checks it. Object design and literature reading are part of the selected strategy.

To start a new file-based task, choose a fresh work directory.

```powershell
Push-Location question_lab
python -m qlab run --work runs/new --config configs/file.json --subjects convex_geometry --strategies object --language English
# Save the agent's JSON reply at the path printed by the CLI before resuming.
python -m qlab resume --work runs/new --config configs/file.json
Pop-Location
```

Repeat the exchange at each pause or configure a trusted [command or HTTP adapter](question_lab/docs/protocol.md). Distribute only `batch/public/` for blind evaluation. Acceptance here means that the question passed editorial review. Solvability, originality and difficulty need separate checks.

## Configure model access

The proof harness reads environment variables from the current process. Set `MB_BASE_URL` to a trusted endpoint including its version prefix, inject `MB_API_KEY` through your secret manager, and set `MB_MODEL` to the model ID used in the examples. The default protocol is `chat-completions`. Set `MB_PROTOCOL` to `anthropic` for the Messages API. Choose endpoints that support tool calls. The general CLI also accepts `--config` and defaults to `~/.mathbench/config.yaml`.

Each role has its own conversation. Omitted model flags inherit the solver's model. A role can use the shared service or a separate endpoint. When overriding an endpoint, set both the URL and key for that role. Each override defaults to Chat Completions.

| Role | Model option | Environment variable prefix |
| --- | --- | --- |
| Solver | `--model` or `--solver` | `MB_SOLVER_` |
| Coach | `--coach` | `MB_COACH_` |
| Reviewer | `--reviewer` | `MB_REVIEWER_` |
| Final checker | `--checker` | `MB_CHECKER_` |
| Lean formalizer | `--formalizer` | `MB_FORMALIZER_` |

Append `BASE_URL`, `API_KEY` and optionally `PROTOCOL` to the prefix. For example, set `MB_REVIEWER_BASE_URL` and `MB_REVIEWER_API_KEY` together. Model IDs retain any slashes. Use `--effort` only with a Chat Completions service that supports `reasoning_effort`.

## Run an evaluation

Choose a new run name each time. Supply either `--no-reference` or a path to a nonempty UTF-8 reference solution. Only the coach and reviewer receive the reference. A run may send mathematical work and tool outputs to the selected services and incur API charges. There is no monetary cap.

```powershell
$python = "./.venv/Scripts/python.exe"
& $python scripts/proof/harness.py MB15-OWN-P011 trial01 --no-reference --model $env:MB_MODEL
& $python scripts/proof/harness.py MB15-OWN-P011 trial02 ../reference.md --model $env:MB_MODEL
```

For a sequential batch, use the no-reference mode. The runner gives each item a separate directory and budget, writes `runs/proof/<batch>/batch.jsonl` and stops on API errors.

```powershell
& $python scripts/proof/batch.py batch01 MB13-OWN-P071 MB15-OWN-P015 --model $env:MB_MODEL --no-reference
```

### Review and revision

A short answer starts with `PROOF:` followed by a nonempty argument and ends with `FINAL ANSWER:` and the answer on a separate final line. Single and batch runs accept independent `--solver-session` and `--reviewer-session` options. Both default to `continue` within a problem. Use `fresh` to reset that role on each revision. A fresh solver receives the task, previous draft and feedback. Reviewers always receive the current draft and unresolved gap checklist. Short-answer reviews cover each blank-line-separated paragraph. Formal reviews cover each lemma, its dependencies and the final node. Both also check computations, completeness and the conclusion, including answer format.

For each key inference the reviewer records `claim`, `status`, `evidence` and `issue`. A `GAP` returns the affected IDs and repair requests to the solver for a complete revision. The parser fixes common JSON punctuation and escape errors locally. A citation-only retry can replace missing quotes without changing verdicts. A malformed report with identifiable objections triggers revision and keeps earlier issues open. Other invalid reports get one retry and cannot authorize acceptance. The harness derives `ACCEPT` only when every required check passes. The software validates coverage and structure. The reviewer remains responsible for the mathematical judgment.

Open issues from a review or final check are assigned separate IDs. To close each issue, the next reviewer must quote the revised proof and explain the repair. The checker never receives this ledger.\n\n### Independent final check

The proof harness requires both a reviewed natural-language proof and a Lean proof for every short answer. A reviewed statement in `data/short_targets/<id>.json` defines `MBTarget` without a reference answer. The harness converts the exact final line to a fixed `MBAnswer` and includes domain conditions in the theorem. The formalizer defaults to the solver model and can be selected with `--formalizer`. Only `PASS` after independent final review counts. `LEAN_TARGET_PENDING` and `LEAN_ANSWER_UNSUPPORTED` require further work. The standalone format checker does not certify correctness.

The current binder supports scalar numerals, arithmetic, nonnegative integer powers, real elementary functions and selected constants. Special functions such as polylogarithms and parameterized expressions need additional bindings. A compiled target still requires review against the original text.

Every new proof harness run uses a fresh checker session after successful Lean grading. Set `--checker` on a single run or batch to use a different model. The default is the solver model. The checker receives the original problem and final submission, including the Lean output when applicable. It sees no reference, hints, reviewer verdict or previous drafts.

The checker quotes the requested task, compares it with the submission, independently tests the decisive argument and checks coverage. The harness verifies that the quotation occurs in the statement. By default a final GAP returns the draft for revision and a fresh review. Add `--pause-after-final` to a single run or batch to stop after the first final report, including GAP or REVIEW_INCOMPLETE. The batch proceeds to the next item. Earlier review rounds can still request revisions. An incomplete statement yields `INVALID_PROBLEM`. `final<n>.json` records the audit, source hashes and verdict. Mathematical judgment remains model-based. Lean problems also require compiler acceptance.

### Formal proofs in Lean 4

Run `powershell -File scripts/setup_lean.ps1` to install the pinned environment, or set `MB_MATHLIB_DIR` to an existing Mathlib checkout built at `9b397f5`.

```powershell
& $python scripts/proof/harness.py MB14-T4S-P034 proof01 --no-reference --model $env:MB_MODEL
```

1. The solver writes a natural-language proof beginning with `PROOF:` on its own line, followed by one fenced JSON [blueprint](scripts/proof/blueprint.py). The following example illustrates the schema for a simple identity.

```json
{
  "protocol": "mathbench-proof-blueprint-v1",
  "final": "L1",
  "lemmas": [
    {
      "id": "L1",
      "statement": "For every natural number n, n + 0 = n.",
      "proof": "Addition on natural numbers reduces to its first argument when its second argument is zero.",
      "deps": [],
      "search_terms": ["Nat.add_zero"]
    }
  ]
}
```

2. The validator requires 1–64 lemmas, unique IDs, nonempty statements and proofs, and 1–8 search terms per lemma. Dependencies must exist and form an acyclic graph without repeated edges. Every lemma must be reachable from the final node. Invalid drafts return to the solver.
3. After review, local Mathlib retrieval visits dependencies first. It uses up to two terms per lemma, 12 queries in total and 24 unverified candidates. The independent formalizer receives the original statement, reviewed proof, blueprint and search index. It can call `lean_search` and `lean_check`.
4. Compiler diagnostics go back to the formalizer. Unknown identifiers or `MISSING_LEMMA` can trigger additional local searches. A `MATH_GAP` returns the mathematical issue to the solver and requires a new review. A successful grade against the original Lean declaration goes to the independent checker. Both must pass before the run reports `PASS`.

## Coaching, limits and computation

The solver starts without hints. Every 600 seconds the coach examines up to eight recent turns from the same draft and role. A hint requires fresh evidence and three distinct eligible turns in a row with little progress. A candidate answer may guide a hint. Finding one, waiting on a tool or approaching a deadline cannot trigger a hint by itself. The next turn in the same session receives an approved hint.

The default proof run shares 7,200 seconds and 300 model turns across solving, review and formalization. Coaching calls are counted separately. Output limits are 64,000 tokens per request and 8,192 for coaching. Network and worker shutdown can extend elapsed time.

The solver, reviewer and final checker can call Python and C++20. Python runs in a fresh interpreter with libraries including NumPy, SymPy, NetworkX and SciPy. Run untrusted work in a restricted environment. Python import checks alone do not provide OS isolation.

C++ requires Linux or the default WSL2 distribution with Python 3, g++, Bubblewrap, `prlimit`, `timeout` and unprivileged user namespaces. Compilation and execution use an isolated temporary directory with resource limits. If isolation is unavailable the call fails. Disable the tool with `$env:MB_ENABLE_CPP='0'`.

Computations default to 300 seconds. A call can request 1–1,800 seconds within the remaining run budget. For longer computations, use a named job and save progress explicitly.

```json
{"job":"squares","seconds":900,"code":"i,s=resume_state or [0,0]\nwhile i<10000000:\n j=min(i+100000,10000000)\n s+=sum(n*n for n in range(i,j))\n i=j\n checkpoint([i,s])\nprint(s)"}
```

Resume with `{"job":"squares","resume":true,"seconds":900}` in the same run, role and language. Python reads `resume_state`. C++ reads a JSON line from stdin, initially `null`, and flushes a line beginning with `MB_STATE ` followed by compact JSON to stdout. Keep the entire line within 64 KiB. A resumed job restarts the program using the last saved state. Change the job name when changing algorithms.

## Inspect results and run tests

Look under `runs/proof/<run>/`. Keep this directory private because it can contain reference solutions, model responses and tool records.

| File | Contents |
| --- | --- |
| `case.json` and `status.json` | Item, model choices, reference mode and outcome |
| `draft<n>.md` and `check<n>.json` | Submission, its SHA-256 digest, checks, evidence and verdict |
| `reviewed/` and `search_index_v<n>.json` | Versioned proof artifacts and local retrieval candidates for Lean |
| `loop_reviews.jsonl` and `events.jsonl` | Coaching decisions, tool outcomes and run events |
| `stats.json` | Time, calls, token and cache accounting, errors, grading and revision history |

The offline tests use local fixtures and mock services. Enable the optional C++ tests with `$env:MB_TEST_CPP='1'` when isolation is available.

```powershell
./.venv/Scripts/python.exe -m unittest discover -s tests
Push-Location question_lab
python -m unittest
Pop-Location
```

## Acknowledgments

We thank the [MathBench](https://mathbench.ai/) team and problem authors for the ideas behind the benchmark and for making the initial problem collection available. Their use of exact-answer questions alongside formal proof tasks inspired the two evaluation paths in this project.

The [initial problem bank](data/items.json), shared instructions and answer commitment hashes come from MathBench under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). We converted the material to JSON, retained individual source links and restored some LaTeX expressions from the original pages. This repository provides the independent solving, review and authoring workflows. It does not include official solutions, baseline scores or experiment results.

---

## 中文说明

[English](#overview) · [命题系统](question_lab/README.zh.md) · [致谢](#致谢)

本地题库包含 450 道短答题和 250 道 Lean 形式化证明题。通用入口为 `mb.py`，短答和 Lean 题的分阶段证明流程使用 `scripts/proof/harness.py`。

## 独立命题系统

[Question Lab 中文指南](question_lab/README.zh.md) · [English guide](question_lab/README.md)

设计、命题与审题使用独立的 Agent 接口，可组合数学对象与观测量、从文献衍生问题，或将已有定理改写成盲测题。命题无需预先提供解析。以下示例用 Python 3.10+ 标准库离线回放，不调用模型。

```powershell
Push-Location question_lab
python examples/replay.py runs/grid
Pop-Location
```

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

在当前进程中设置 `MB_BASE_URL`、`MB_API_KEY` 和 `MB_MODEL`，分别填写可信服务的 API 地址、密钥和模型 ID。地址应包含服务要求的版本前缀（如 `/v1`）。请通过环境注入密钥，避免写入脚本、命令行参数或仓库。

```powershell
.\.venv\Scripts\python.exe scripts/proof/batch.py trial01 MB13-OWN-P071 MB15-OWN-P015 MB14-OWN-P050 MB14-T4S-P042 --model $env:MB_MODEL --no-reference
```

批量入口按给定顺序逐题运行，每题使用独立目录和计时，汇总在 `runs/proof/<批次名>/batch.jsonl`。API 错误会停止队列。单题和批量入口均可按需设置 `--effort`，仅在支持 `reasoning_effort` 的 Chat Completions 接口使用。批量入口仅支持无解析，有解析请逐题提供对应文件。

通用 CLI（`mb.py`）还支持通过 `--config` 指定配置文件，默认路径为 `~/.mathbench/config.yaml`。上述批量入口直接使用环境变量。

## 每次运行选择模型

每次用 `--model`（或 `--solver`）指定解题模型。`--coach` 指定提示模型，`--reviewer` 指定复核模型，`--checker` 指定独立终审模型。省略的角色沿用本次解题模型。各角色始终使用独立会话。模型 ID 原样发送给对应 API，包括 ID 中的斜杠。

先在本地环境设置 `MB_BASE_URL` 和 `MB_API_KEY`。地址包含服务所需的版本前缀，例如 /v1。默认协议为 chat-completions，可通过 `MB_PROTOCOL` 改为 anthropic。解题和复核服务需要支持工具调用。

下例中的模型名请替换成服务端实际 ID。每次使用新的实验名。提供仓库外的 UTF-8 Markdown 解析路径，或指定 `--no-reference`，两者必须且只能选一个。

```powershell
# 无解析组，提示员和复核员独立判断
.\.venv\Scripts\python.exe scripts/proof/harness.py MB15-OWN-P011 trial03 --no-reference --model model-x --coach model-y --reviewer model-z --checker model-w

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

仅 `formal_proof` 题启用。自然语言解题员从原题声明出发，不接收开局提示或参考解析。最终稿必须以单独一行 `PROOF:` 开头，给出完整自然语言证明，并包含恰好一个标记为 `json` 的代码块，内容遵循稳定协议 `mathbench-proof-blueprint-v1`：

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

复核和终审发现的每个漏洞单独编号。下一稿复核员须逐条引用新稿原文，说明如何修复或绕开该问题。未解决的条目继续保留。独立终审员不接收这份记录。\n\n### 独立终审

短答题逐项复核通过后、证明题通过 Lean 验收后，系统调用独立检查员。单题与批量运行均可用 `--checker` 选择模型，用 `MB_CHECKER_BASE_URL` 和 `MB_CHECKER_API_KEY` 配置服务。默认沿用解题模型，另开会话，仅提供原题、终稿和适用的 Lean 提交。终审不读取参考解析、提示、旧稿和复核结论。

检查员须引用原题要求，比较实际求解目标，独立核算关键步骤，检查遗漏和结论。程序核对引文是否出自题面，语义判断由模型完成。默认终审发现漏洞时自动退修并重新验收。单题或批量命令加 `--pause-after-final` 后，每题只终审一轮，通过即结束，发现漏洞以 GAP 暂停，报告无法校验以 REVIEW_INCOMPLETE 暂停。其他题目继续运行。终审前的普通复核仍可退修。题面缺失时记录 `INVALID_PROBLEM`。终审记录保存在 `final<n>.json`，包含题面与提交内容的摘要。新增调用计入原有时间、轮次和用量统计。

### 逐项复核（短答题与 Lean 证明题共用）

`scripts/proof/harness.py` 默认让解题员与复核员分别延续各自的对话。单题和批量均可用 `--solver-session fresh` 或 `--reviewer-session fresh` 分别关闭跨稿会话，改用 `continue` 可开启。新会话仍传递上一稿和反馈给解题员，历史 GAP 仍须逐条核销。复核员读取原题和完整提交稿。有解析时先读参考解析，无解析时独立核查。

- 短答题按证明正文的空行分段，依次编号 P1、P2 等。Lean 题按蓝图中的每个引理 ID 检查命题、证明与依赖，另查最终节点是否覆盖全部引理。
- 两类题都单独检查计算、逻辑完整性、结论与格式。涉及穷举时应核查搜索范围、遗漏和重复计数。部分搜索结果不能证明完备性。
- 一个段落或引理包含多次关键推导时，复核员应逐项列出。每项记录断言 `claim`、结论 `status`、可核查的数学依据 `evidence` 和漏洞或修订建议 `issue`。

程序要求每个指定目标都有检查记录。只有所有记录均为 `PASS`、依据非空且无遗留问题，程序才生成 `ACCEPT`。任一 `GAP` 会将对应编号与修订建议退回解题员，修订稿重新完整复核。漏项、重复键、空依据、状态矛盾或只返回 `ACCEPT` 时，复核员有一次重新提交机会，仍不合规就停止验收。

引文允许等价的 LaTeX 定界符和空白差异。历史漏洞可以用 `P2: 原文片段` 定位，段号和引文必须同时匹配本稿。程序先在本地修复常见 JSON 标点和转义错误。缺失引文时只请求补引文，不能改写数学判断。格式不完整但能识别出 GAP 时保留异议、继续退修，历史漏洞不予核销。仅凭残缺报告不能通过。原始回复保留，报告中的 `syntax_repairs`、`citation_locations` 和 `citation_patch` 分别记录语法修复、引文位置和补引文件。

每稿的 `check<n>.json` 保存目标、逐项记录、稿件摘要（SHA-256）与汇总结论。原始答复见 `check<n>.md`，重试答复见 `check<n>_retry.md`。程序核验记录的结构和覆盖范围，数学依据的正确性及段内步骤是否列全仍依赖复核员判断。

Lean 题通过逐项复核后保存以下版本文件。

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

1. 开局不提示。每 600 秒检查一次。跨观察窗口保留最近 8 个回合的证据，不跨草稿或角色。工具在下一窗口才完成时，补入结果。
2. 提示员对最近三个不同的有效回合逐一标注 low 或 substantial。只有三轮全部为 low，且有新的有效证据时才允许提示。验证引理、排除情形、实质纠错等进展会中断连续计数。换路线但无实质推进也可判定为低进展。
3. 候选答案只影响提示内容。确认连续低进展后，提示员可以针对候选指出尚缺的证明、极小性或独立检验。发现候选、剩余时间少、单次长考都不触发提示。
4. 超时、环境拦截、无效调用及待返回的工具本身不算有效进展证据。普通 Lean 编译诊断可以用于判断。服务没有返回的内容无法观察。过期提示丢弃，已使用的回合不能重复触发。
5. 有解析时仅提示员和复核员读取解析。提示送入同一会话，不能包含最终答案。loop_reviews.jsonl 记录观察和逐轮判定。为兼容历史统计，通过检查的 low-progress 仍记为 loop。仅有旧 loop 标签而无逐轮判定不会触发正式流程的提示。

客户端接口保持兼容：`client(role, model)` 工厂、`complete(system=..., messages=..., tools=...)`、`tool_result_messages(results)`，每次新会话首次请求的 `messages` 长度为 1（系统提示单独传递）。

## 统一运行统计

每次运行在 `runs/proof/<实验名>/stats.json` 写入统一统计（原子写入，启动即创建，成功、异常、超时均可查）：

- `roles`、`models`、`by_role_model`：每个角色（solver/reviewer/checker/formalizer/coach/harness）及每个模型的调用次数、错误数、耗时与 tokens 汇总；
- tokens 同时兼容现有 API 的 `input_tokens`/`output_tokens`/`cache_read_tokens`/`cache_write_tokens` 和其他常见字段名（`prompt_tokens`/`completion_tokens`、`cache_read_input_tokens`/`cache_creation_input_tokens`、嵌套 `prompt_tokens_details.cached_tokens` 等）；`cache_accounting` 明确区分缓存口径：
  - `included_in_input`：缓存读取已包含在输入 tokens 中（如 chat-completions/OpenAI 口径），不再重复计入；
  - `separate_from_input`：缓存读写与输入 tokens 分开统计（如 anthropic 口径）；
  - `unspecified`：无口径元数据时保留原始输入并单独统计缓存字段；
- `tools`：总工具次数与失败次数、按工具名和角色分布（包括模型主动调用和 harness 预检索）；
- `monitor`：定时观察次数、loop 判定次数、排队与注入提示次数、不可用/错误次数及按会话统计；
- `grading`：grade_lean 调用次数、耗时与通过/失败/不可用计数；
- `routing`：按时间记录路由（validator->solver、reviewer->solver、reviewer->formalizer、formalizer->solver MATH_GAP、formalizer->formalizer MISSING_LEMMA/unknown-lemma-search/compile-feedback、grader->checker PASS、checker->complete ACCEPT 等）；
- `status` / `final_status` / `verdict` / `error` / `elapsed_seconds` / `budget.turns_used`：最终状态，失败时含错误类型与信息。

## 离线 mock 回归测试

安装项目依赖后，可离线运行以下流程测试，无需调用模型或安装 Lean。

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -p "test_proof_flow.py" -v
# 或
.\.venv\Scripts\python.exe tests/test_proof_flow.py
```

覆盖蓝图协议门控、solver 修订、独立复核 GAP/ACCEPT、有/无解析角色边界、MISSING_LEMMA/未知引理补检索/MATH_GAP 分流、依赖顺序有界检索、Monitor 无 reasoning 与工具故障抑制、统一统计，以及短答题兼容流程。

## 证明与复核流程（短答）

1. 解题员只看到题面、通用规则、证明要求和工具说明。有解析组向提示员和复核员提供解析。无解析组不读取、不保存解析，提示员只依据题面和近期解题记录判断。
2. 短答与形式化题共用以上提示判定。每份草稿单独累积证据。
3. PROOF: 后可用空格或换行连接非空证明。最后一行仍须单独写 FINAL ANSWER: 和答案。
4. 独立复核员依据题目和提交稿检查证明，有解析组额外提供参考解析。GAP 携带修订建议，解题员据此重写完整证明，再次复核。仅在逐项复核、格式检查和独立终审全部通过时接受。模型认可不等同于形式化验证。
5. 每次运行共享 7200 秒和 300 次解题、复核及形式化请求，提示检查单独计次。单次输出上限为 64000 tokens，提示检查为 8192。网络请求与工具退出可能延迟实际结束。状态保存在 `runs/proof/<实验名>/status.json`，统计保存在同目录 `stats.json`。

## 计算工具与断点

适用于 scripts/proof/harness.py 及其批量入口。每轮可调用 Python，数学库包括 NumPy、SymPy、NetworkX 和 SciPy（integrate、special、optimize、linalg、sparse、spatial、stats、signal、interpolate 等子模块）。执行前检查导入和受限操作。允许 vars、dir 等作为本地变量名，禁止直接调用同名受限内置函数。Python 每次使用新的解释器。导入限制和网络防护不能代替操作系统级隔离，应在受限环境运行。

分阶段 Harness 默认向解题员、复核员和终审员提供 Python 与 C++20。模型自主选择工具。若要关闭 C++，请在启动前设置 `$env:MB_ENABLE_CPP='0'`。C++ 在 Linux 或 Windows 的默认 WSL2 分发版中运行，需要 Python 3、g++、Bubblewrap、prlimit、timeout 和可用的非特权用户命名空间。工具使用 Bubblewrap 的独立命名空间，限制地址空间、进程数、文件大小与时长。编译和执行使用同一临时目录，只读挂载系统工具和库目录，不挂载项目、用户目录和宿主磁盘。隔离不可用时返回工具错误。适用于专用计算环境，不能保证抵抗所有恶意程序或资源耗尽。

默认每次计算 300 秒。参数 seconds 可取 1 至 1800，同时受本题剩余时间限制。需要续算时，给任务起一个名字，程序应定期保存可序列化的最小状态。下面的示例分块累计平方和。

```json
{"job":"squares","seconds":900,"code":"i,s=resume_state or [0,0]\nwhile i<10000000:\n j=min(i+100000,10000000)\n s+=sum(n*n for n in range(i,j))\n i=j\n checkpoint([i,s])\nprint(s)"}
```

同一实验、角色和语言中，下次调用同一工具时使用以下参数。

```json
{"job":"squares","resume":true,"seconds":900}
```

程序从头执行，读取上次写入的 JSON 状态。Python 用 checkpoint(value) 和 resume_state。C++ 从标准输入读取一行 JSON，首次为 null，向标准输出写一行 `MB_STATE ` 后接紧凑 JSON 并刷新输出。每条记录含前缀最多 64 KiB。每次成功保存都会原子替换 jobs/snapshots 下的状态，超时后保留。工具不恢复进程栈，也不会自动重启整场实验。修改算法请更换任务名。不同角色间不共享断点。

工具明细见 events.jsonl 的 tool_result，统计见 stats.json 的 tools.by_outcome 和 tools.by_name。ok 为正常完成，lean_feedback 为 Lean 编译诊断，cpp_compile_error 为 C++ 编译错误，timeout 为超时，code_error 为运行错误，environment_limit 为环境限制，其余按参数、检索与基础设施分别记录。旧版 failures 保留原口径，包含编译未通过。

在安装 requirements.txt 后运行 `python -m unittest discover -s tests`。设置 `$env:MB_TEST_CPP='1'` 可一并执行隔离编译和断点测试。

## 隔离与数据

部分解题过程和提交稿会发送到配置的服务。有解析组还会向提示与复核服务发送解析。请先确认服务可信。运行目录包含解析、回复、工具记录等敏感材料，默认被 Git 忽略。发布时只选源码和题库。

## 致谢

感谢 [MathBench](https://mathbench.ai/) 团队和命题者提供最初的题库。MathBench 将精确求值与形式化证明结合的评测思路，启发了本项目的两条解题流程。本仓库独立实现了解题、复核与命题工具。

[初始题库](data/items.json)、通用指令和答案承诺哈希来自 [MathBench](https://mathbench.ai/)，依照 [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) 整理为 JSON，保留逐题来源链接并从页面恢复部分 LaTeX 公式。哈希用于后续核验，仓库不附答案、参考解析、基线分数或实验结果。

### 解答题验收

解答题必须提交完整自然语言证明，逐段复核通过后，将最终答案绑定到预先翻译的 Lean 命题，再交给形式化员证明。Lean 编译、公理检查和独立终审全部通过才记为 PASS。缺少合格译题或无法转换答案时保留待处理状态。历史成绩不追溯修改。
