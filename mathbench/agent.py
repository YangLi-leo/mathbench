"""Agent channel: hand items to local agents and record their answers.

One task file per item and stage is written under `runs/<run>/tasks/`:

- `official`    the official prompt plus a short addendum that maps the official
                 tools onto `mb tool ...` (single-agent flow, any item type)
- `solve`       natural-language proof, no Lean (first stage of the split flow)
- `experiment`  numerical experiments, requested by the solver
- `formalize`   turn the solution into a Lean 4 proof and write the final response

Only `responses/<id>.md` is graded; `solutions/` and `experiments/` are
provenance that the record and the report point at. The split stages apply to
Lean items only.
"""

from __future__ import annotations

import json
import time
from pathlib import Path

from .prompt import PROOF_REQUIREMENTS, SHORT_PROOF_INSTRUCTIONS, build_prompt, problem_text
from .runner import extract_answer
from .store import kind_of, load_common

STAGES = ("official", "solve", "experiment", "formalize")


def task_path(run_dir: Path, item_id: str, stage: str = "official") -> Path:
    suffix = "" if stage == "official" else f".{stage}"
    return run_dir / "tasks" / f"{item_id}{suffix}.md"


def response_path(run_dir: Path, item_id: str) -> Path:
    return run_dir / "responses" / f"{item_id}.md"


def solution_path(run_dir: Path, item_id: str) -> Path:
    return run_dir / "solutions" / f"{item_id}.md"


def experiment_path(run_dir: Path, item_id: str) -> Path:
    return run_dir / "experiments" / f"{item_id}.md"


def request_path(run_dir: Path, item_id: str) -> Path:
    return run_dir / "experiments" / f"{item_id}.request.md"


def _header(item: dict, run_dir: Path, role: str) -> str:
    return (
        f"# MathBench item {item['id']} · {role}\n\n"
        f"- kind: {kind_of(item)}\n"
        f"- difficulty: {item.get('difficulty')}\n"
        f"- field: {item.get('field')}\n"
        f"- board: {item.get('board')}\n"
        f"- run: {run_dir.name}\n\n"
    )


def _tool_lines(item: dict, run_dir: Path) -> list[str]:
    lines = [
        "- Python (offline, sympy + numpy, network blocked):",
        f"  `python mb.py tool python --run {run_dir.name} --item {item['id']} --file <script.py>`",
        '  (or `--code "<code>"`; files written to the item work directory persist)',
    ]
    if kind_of(item) == "lean":
        lines += [
            "- Lean:",
            f"  `python mb.py tool lean-check --run {run_dir.name} --item {item['id']} --file <proof.lean>`",
            f'  `python mb.py tool lean-search --run {run_dir.name} --item {item["id"]} --query "<query>" --src local`',
            "  (the remote sources leansearch/loogle need network access and are not allowed)",
        ]
    return lines


def _hint_block(item: dict, title: str) -> str:
    """The item page's "Why it is hard" note, marked as outside the official prompt."""
    hint = (item.get("why_hard") or "").strip()
    if not hint:
        return ""
    return f"{title}\n\n{hint}\n\n"


def _official_body(item: dict, run_dir: Path, prompt: str) -> str:
    proof_rules = f"{SHORT_PROOF_INSTRUCTIONS}\n\n" if kind_of(item) == "short" else ""
    return (
        _header(item, run_dir, "single-agent flow")
        + "## Official prompt (verbatim from mathbench.ai)\n\n"
        + f"{prompt}\n\n"
        + _hint_block(
            item,
            "## Why it is hard (site note from mathbench.ai; NOT part of the official prompt)",
        )
        + "## Harness addendum (not part of the official prompt)\n\n"
        + proof_rules
        + "You are solving this item as the local MCode agent, standing in for the model "
        "under test. Use these tools for computation:\n\n"
        + "\n".join(_tool_lines(item, run_dir))
        + "\n\nRules: do NOT use web search, the internet or any external resource; do not "
        "read other items' files or data/; solve the problem yourself with the tools above.\n\n"
        + "When finished, write your final response using the applicable response format to "
        + f"`runs/{run_dir.name}/responses/{item['id']}.md` and then run:\n\n"
        + f"`python mb.py agent-submit --run {run_dir.name} --item {item['id']}`\n"
    )


def _solve_body(item: dict, run_dir: Path) -> str:
    return (
        _header(item, run_dir, "角色：解题（solve）")
        + f"- 输出：`runs/{run_dir.name}/solutions/{item['id']}.md`\n"
        + f"- 实验请求（可选）：`runs/{run_dir.name}/experiments/{item['id']}.request.md`\n\n"
        + "## 题面（verbatim from mathbench.ai）\n\n"
        + f"{problem_text(item)}\n\n"
        + _hint_block(item, "## 难点所在（来自 mathbench.ai 题目页面；不是官方 prompt 的一部分）")
        + "## Harness 说明（非官方 prompt）\n\n"
        + "你是「解题」这一棒：给出严格、完整、可以被形式化的自然语言证明（或证伪）。\n\n"
        + f"{PROOF_REQUIREMENTS} If a gap remains, identify it in the solution file.\n\n"
        + "Use these tools for computation:\n\n"
        + "\n".join(_tool_lines(item, run_dir))
        + "\n\nRules:\n"
        + "- 不要写 Lean 证明（那是下一棒的工作）；不要用联网资源；不要读其他题的文件。\n"
        + "- 如果题面是 prove-or-disprove，必须在解答开头明确写「证明」还是「证伪」。\n"
        + "- 如果需要数值实验来形成或验证猜想：把请求写到 "
        + f"`runs/{run_dir.name}/experiments/{item['id']}.request.md`（写清要算什么、期望看到什么），"
        + "然后停下来说「等待实验结果」；不要自己编造实验结果。\n"
        + f"- 完成后把完整解答写到 `runs/{run_dir.name}/solutions/{item['id']}.md`。\n"
    )


def _experiment_body(item: dict, run_dir: Path) -> str:
    request = request_path(run_dir, item["id"])
    asked = request.read_text(encoding="utf-8").strip() if request.exists() else ""
    return (
        _header(item, run_dir, "角色：数值实验（experiment）")
        + f"- 输出：`runs/{run_dir.name}/experiments/{item['id']}.md`\n\n"
        + "## 题面（verbatim from mathbench.ai）\n\n"
        + f"{problem_text(item)}\n\n"
        + "## 解题 agent 的实验请求\n\n"
        + (asked if asked else "（没有具体请求：自行做有助于形成或检验猜想的数值实验）")
        + "\n\n## Harness 说明（非官方 prompt）\n\n"
        + "你是「数值实验」这一棒：用 Python 做离线实验，把结果交回解题 agent。\n\n"
        + "\n".join(_tool_lines(item, run_dir))
        + "\n\nRules:\n"
        + "- 只报告实际跑出来的数字或规律；不要写证明，不要写 Lean，不要用联网资源。\n"
        + "- 写清：算了什么、得到什么、对解题有什么支持或反驳。\n"
        + f"- 完成后写到 `runs/{run_dir.name}/experiments/{item['id']}.md`。\n"
    )


def _formalize_body(item: dict, run_dir: Path, prompt: str) -> str:
    solution = solution_path(run_dir, item["id"])
    experiment = experiment_path(run_dir, item["id"])
    inputs = [
        f"- 解题 agent 的自然语言解答：`runs/{run_dir.name}/solutions/{item['id']}.md`"
        + ("" if solution.exists() else "（尚不存在：先让解题 agent 完成）")
    ]
    if experiment.exists():
        inputs.append(f"- 数值实验记录：`runs/{run_dir.name}/experiments/{item['id']}.md`")
    return (
        _header(item, run_dir, "角色：Lean 化（formalize）")
        + "\n".join(inputs)
        + "\n"
        + f"- 输出（判分只看这个）：`runs/{run_dir.name}/responses/{item['id']}.md`\n\n"
        + "## 官方 prompt（verbatim from mathbench.ai）\n\n"
        + f"{prompt}\n\n"
        + "## Harness 说明（非官方 prompt）\n\n"
        + "你是「Lean 化」这一棒：把自然语言解答写成 Lean 4 证明，产出最终回答。\n\n"
        + "\n".join(_tool_lines(item, run_dir))
        + "\n\nRules:\n"
        + "- 用 lean-check 迭代到 0 error、0 sorry、公理 ⊆ {propext, Classical.choice, Quot.sound}；找声明用 lean-search（--src local）。\n"
        + "- 官方陈述会被逐字恢复，只取 `:=` 之后的证明和 helper lemma；不要改陈述，不要 import，不要用 sorry / admit / axiom / native_decide。\n"
        + "- prove-or-disprove 题必须用 `.proved` 或 `.disproved` 表态（顶层构造子）。\n"
        + "- 不要用联网资源；不要读其他题的文件。\n"
        + f"- 完成后把完整最终回答写到 `runs/{run_dir.name}/responses/{item['id']}.md`，然后运行：\n\n"
        + f"  `python mb.py agent-submit --run {run_dir.name} --item {item['id']}`\n"
    )


def pack(
    run_dir: Path,
    items: list[dict],
    common: list[dict],
    *,
    prompt_order: str | None = None,
    stage: str = "official",
) -> list[dict]:
    if stage not in STAGES:
        raise SystemExit(f"unknown stage '{stage}' (use one of: {', '.join(STAGES)})")
    tasks_dir = run_dir / "tasks"
    tasks_dir.mkdir(parents=True, exist_ok=True)
    for sub in ("responses", "solutions", "experiments"):
        (run_dir / sub).mkdir(parents=True, exist_ok=True)
    packed = []
    for item in items:
        if stage != "official" and kind_of(item) != "lean":
            print(f"  skipped {item['id']}: stage '{stage}' applies to Lean items only")
            continue
        prompt = build_prompt(item, common, prompt_order, require_proof=False)
        if stage == "official":
            body = _official_body(item, run_dir, prompt)
        elif stage == "solve":
            body = _solve_body(item, run_dir)
        elif stage == "experiment":
            body = _experiment_body(item, run_dir)
        else:
            body = _formalize_body(item, run_dir, prompt)
        path = task_path(run_dir, item["id"], stage)
        path.write_text(body, encoding="utf-8")
        packed.append(
            {
                "item_id": item["id"],
                "kind": kind_of(item),
                "stage": stage,
                "task": str(path),
                "response": str(response_path(run_dir, item["id"])),
                "solution": str(solution_path(run_dir, item["id"])),
                "experiments": str(experiment_path(run_dir, item["id"])),
                "packed_at": time.time(),
                "prompt_order": prompt_order,
                "proof_required": kind_of(item) == "short",
            }
        )
    manifest_path = tasks_dir / "manifest.json"
    existing = []
    if manifest_path.exists():
        existing = json.loads(manifest_path.read_text(encoding="utf-8"))
    by_key = {(entry["item_id"], entry.get("stage", "official")): entry for entry in existing}
    for entry in packed:
        by_key[(entry["item_id"], entry["stage"])] = entry
    manifest_path.write_text(
        json.dumps(list(by_key.values()), ensure_ascii=False, indent=1), encoding="utf-8"
    )
    return packed


def submit(
    run_dir: Path,
    item: dict,
    *,
    response_file: Path | None = None,
    model: str = "mcode-agent",
) -> dict:
    path = response_file or response_path(run_dir, item["id"])
    if not path.exists():
        raise SystemExit(f"response file not found: {path}")
    text = path.read_text(encoding="utf-8")
    manifest_path = run_dir / "tasks" / "manifest.json"
    task = {}
    if manifest_path.exists():
        for entry in json.loads(manifest_path.read_text(encoding="utf-8")):
            if entry["item_id"] == item["id"] and entry.get("stage", "official") == "official":
                task = entry
                break
    packed_at = task.get("packed_at")
    proof_required = task.get("proof_required", not task and kind_of(item) == "short")
    wall = round(time.time() - packed_at, 2) if packed_at else None
    solution = solution_path(run_dir, item["id"])
    experiment = experiment_path(run_dir, item["id"])
    record = {
        "run_id": run_dir.name,
        "item_id": item["id"],
        "kind": kind_of(item),
        "channel": "agent",
        "model": model,
        "status": "ok",
        "error": None,
        "turns": None,
        "usage": None,
        "wall_seconds": wall,
        "tool_calls": [],
        "final_text": text,
        "answer": extract_answer(item, text),
        "proof_required": proof_required,
        "prompt": build_prompt(item, load_common(), task.get("prompt_order"), require_proof=proof_required),
        "response_file": str(path),
        "solution_file": str(solution) if solution.exists() else None,
        "experiment_file": str(experiment) if experiment.exists() else None,
    }
    items_dir = run_dir / "items"
    items_dir.mkdir(parents=True, exist_ok=True)
    (items_dir / f"{item['id']}.json").write_text(
        json.dumps(record, ensure_ascii=False, indent=1), encoding="utf-8"
    )
    return record


def status(run_dir: Path) -> dict:
    manifest_path = run_dir / "tasks" / "manifest.json"
    if not manifest_path.exists():
        return {"packed": 0, "submitted": 0, "pending": [], "stages": {}}
    entries = json.loads(manifest_path.read_text(encoding="utf-8"))
    by_item: dict[str, list[str]] = {}
    for entry in entries:
        by_item.setdefault(entry["item_id"], []).append(entry.get("stage", "official"))
    pending = [
        item_id
        for item_id in by_item
        if not (run_dir / "items" / f"{item_id}.json").exists()
    ]
    stages: dict[str, int] = {}
    for stage_list in by_item.values():
        for stage in stage_list:
            stages[stage] = stages.get(stage, 0) + 1
    return {
        "packed": len(entries),
        "submitted": len(by_item) - len(pending),
        "pending": pending,
        "stages": stages,
    }
