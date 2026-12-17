# MathBench

本地题库包含 450 道短答题和 250 道 Lean 形式化证明题。通用入口为 `mb.py`，短答题证明流程使用 `scripts/proof/harness.py`。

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

## 每次运行选择模型

每次用 `--model`（或 `--solver`）指定解题模型。`--coach` 指定提示模型，`--reviewer` 指定复核模型。省略的角色沿用本次解题模型。三个角色始终使用独立会话。模型 ID 原样发送给对应 API，包括 ID 中的斜杠。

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

运行目录的 `case.json` 记录题号、三个模型 ID 和实验模式（`with-reference` 或 `no-reference`）。API 调用可能产生费用，程序没有金额上限。

## 证明与复核流程

1. 解题员只看到题面、通用规则、证明要求和工具说明。有解析组向提示员和复核员提供解析。无解析组不读取、不保存解析，提示员只依据题面和近期解题记录判断。
2. 每份草稿开始后每 600 秒，提示员检查最近 10 分钟最多 8 个已完成的模型回复，结合服务返回的推理片段（如有）、工具输入及结果。没有返回的内部推理无法观察。
3. 至少 3 个不同回合重复同一路径和结果，且没有新验证、纠错或证明进展，才可判为 loop。只有通过校验的 loop 提示会在下一次模型请求前加入当前对话。进展、证据不足、等待请求或提示服务失败均不触发提示。
4. 独立复核员依据题目和提交稿检查证明，有解析组额外提供参考解析。GAP 携带修订建议，解题员据此重写完整证明，重新独立复核。仅接受明确的 ACCEPT 和规定的证明、答案格式。模型认可不等同于形式化验证。
5. 每次运行共享 7200 秒和 300 次解题及复核请求，提示检查单独计次。单次输出上限为 64000 tokens，提示检查为 8192。网络请求与工具退出可能延迟实际结束。状态保存在 `runs/proof/<实验名>/status.json`。

## 隔离与数据

部分解题过程和提交稿会发送到配置的服务。有解析组还会向提示与复核服务发送解析。请先确认服务可信。运行目录包含解析、回复、工具记录等敏感材料，默认被 Git 忽略。发布时只选源码和题库。

Python 工具每次启动独立解释器，限制导入，清理子进程环境，并对常见网络操作设防。支持纯 Python 和简单的 python heredoc 包装，始终只执行 Python。**这些措施无法提供系统级安全隔离。** 请在一次性隔离环境运行，限制网络出口，避免挂载个人文件。若实验要求严格防止工具读取解析，应另行使用独立文件系统隔离工具进程。

题目、通用指令和答案承诺哈希来自 [MathBench](https://mathbench.ai/)，依照 [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) 整理为 JSON，保留逐题来源链接并从页面恢复部分 LaTeX 公式。哈希用于后续核验，仓库不附答案、参考解析、基线分数或实验结果。
