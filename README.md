# MathBench Harness

本地题库包含 450 道短答题和 250 道 Lean 形式化证明题。通用入口为 `mb.py`，短答题的 A/B 对照实验使用 `scripts/ab`。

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

## 短答题对照实验

| 入口 | 解题员 | 提示员 | 独立复核员 |
| --- | --- | --- | --- |
| scripts/ab/A.py | Step-5 | Codex | Codex |
| scripts/ab/B.py | Step-5 | Step-5 | Step-5 |

B 组三个角色使用独立会话，全程自动进行。A 组需要支持 Chat Completions 和工具调用的 Codex 兼容服务。桌面应用登录不会自动提供该服务。

在启动前通过本地密钥管理器或当前进程环境配置下表变量。仓库没有内置密钥。地址应包含服务所需的版本前缀，例如 /v1。模型名使用实际部署 ID，若填 provider/model，客户端会去掉第一个 provider/ 前缀。

| 两组必填 | 仅 A 组必填 | 含义 |
| --- | --- | --- |
| MB_BASE_URL | MB_CODEX_BASE_URL | API 根地址 |
| MB_API_KEY | MB_CODEX_API_KEY | API 密钥 |
| MB_MODEL | MB_CODEX_MODEL | 分别指定 Step-5 和 Codex |

默认协议为 chat-completions，可用相应前缀的 PROTOCOL 设置为 anthropic。请核对服务端实际模型映射。调用会产生费用，程序没有金额上限。

第三个参数是自行准备的完整参考解析，UTF-8 Markdown，放在仓库外。两组对照请使用同一解析和同一题号。每次运行选择组内唯一的实验名。

```powershell
.\.venv\Scripts\python.exe scripts/ab/A.py MB15-OWN-P011 trial01 ..\reference.md
.\.venv\Scripts\python.exe scripts/ab/B.py MB15-OWN-P011 trial01 ..\reference.md
```

1. 解题员只看到题面、通用规则、证明要求和工具说明。提示员和复核员能读到参考解析。
2. 每份草稿开始后每 600 秒，提示员检查最近 10 分钟最多 8 个已完成的模型回复，结合服务返回的推理片段（如有）、工具输入及结果。没有返回的内部推理无法观察。
3. 至少 3 个不同回合重复同一路径和结果，且没有新验证、纠错或证明进展，才可判为 loop。只有通过校验的 loop 提示会在下一次模型请求前加入当前对话。进展、证据不足、等待请求或提示服务失败均不触发提示。
4. 独立复核员收到题目、参考解析和提交稿。GAP 携带修订建议，解题员据此重写完整证明，重新独立复核。仅接受明确的 ACCEPT 和规定的证明、答案格式。模型认可不等同于形式化验证。
5. 每次运行共享 7200 秒和 300 次解题及复核请求，提示检查单独计次。单次输出上限为 64000 tokens，提示检查为 8192。网络请求与工具退出可能延迟实际结束。状态保存在 `runs/<组>/<实验名>/status.json`。

## 隔离与数据

参考解析和部分解题过程会发给配置的提示与复核服务。请先确认服务可信。运行目录包含解析、回复、工具记录等敏感材料，默认被 Git 忽略。发布时只选源码和题库。

Python 工具每次启动独立解释器，限制导入，清理子进程环境，并对常见网络操作设防。支持纯 Python 和简单的 python heredoc 包装，始终只执行 Python。**这些措施无法提供系统级安全隔离。** 请在一次性隔离环境运行，限制网络出口，避免挂载个人文件。若实验要求严格防止工具读取解析，应另行使用独立文件系统隔离工具进程。

题目、通用指令和答案承诺哈希来自 [MathBench](https://mathbench.ai/)，依照 [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) 整理为 JSON，保留逐题来源链接并从页面恢复部分 LaTeX 公式。哈希用于后续核验，仓库不附答案、参考解析、基线分数或实验结果。
