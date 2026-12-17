from __future__ import annotations

import json
import math
from collections import Counter
from pathlib import Path

from .store import load_baseline, load_items, index_by_id, kind_of


def _baseline_pass_rate(baseline: dict, item_id: str) -> tuple[float | None, int]:
    entry = (baseline.get("items") or {}).get(item_id)
    if not entry:
        return None, 0
    scores = [
        arm["score"]
        for arm in (entry.get("arms") or {}).values()
        if isinstance(arm.get("score"), (int, float))
    ]
    if not scores:
        return None, 0
    passed = sum(1 for s in scores if s >= 0.5)
    return passed / len(scores), len(scores)


def load_run(run_dir: Path) -> tuple[dict, list[dict]]:
    manifest_path = run_dir / "manifest.json"
    if not manifest_path.exists():
        raise SystemExit(f"no manifest.json in {run_dir}")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    records = []
    items_dir = run_dir / "items"
    if items_dir.exists():
        for path in sorted(items_dir.glob("*.json")):
            records.append(json.loads(path.read_text(encoding="utf-8")))
    return manifest, records


def load_results(run_dir: Path) -> dict:
    path = run_dir / "results.json"
    if not path.exists():
        return {}
    return json.loads(path.read_text(encoding="utf-8"))


def build_report(run_dir: Path) -> dict:
    manifest, records = load_run(run_dir)
    results = load_results(run_dir)
    items = index_by_id(load_items())
    baseline = load_baseline()

    rows = []
    for record in records:
        item = items.get(record["item_id"], {})
        result = results.get(record["item_id"], {})
        rate, arms = _baseline_pass_rate(baseline, record["item_id"])
        usage = record.get("usage") or {}
        rows.append(
            {
                "item_id": record["item_id"],
                "kind": record.get("kind") or kind_of(item),
                "difficulty": item.get("difficulty"),
                "board": item.get("board"),
                "field": item.get("field"),
                "status": record.get("status"),
                "verdict": result.get("verdict"),
                "score": result.get("score"),
                "format_valid": result.get("format_valid"),
                "proof_status": result.get("proof_status"),
                "proof_reviewer": result.get("proof_reviewer") if result.get("proof_review") else None,
                "input_tokens": usage.get("input_tokens"),
                "output_tokens": usage.get("output_tokens"),
                "turns": record.get("turns"),
                "wall_seconds": record.get("wall_seconds"),
                "official_pass_rate": rate,
                "official_arms": arms,
                "notes": result.get("notes") or [],
                "response_file": record.get("response_file"),
                "solution_file": record.get("solution_file"),
                "experiment_file": record.get("experiment_file"),
            }
        )

    short_rows = [r for r in rows if r["kind"] == "short"]
    lean_rows = [r for r in rows if r["kind"] == "lean"]
    graded_short = [r for r in short_rows if r["verdict"]]
    format_ok = sum(1 for r in graded_short if r["format_valid"] is True or r["verdict"] == "format-ok")
    verifier = sum(1 for r in graded_short if r["verdict"] == "verifier-required")
    no_answer = sum(1 for r in graded_short if r["verdict"] == "no-answer")
    proof_counts = Counter(r["proof_status"] for r in graded_short if r["proof_status"])
    # every Lean item with a numeric score counts (a missing or malformed
    # submission scores 0); items the harness could not judge are reported apart
    lean_graded = [r for r in lean_rows if isinstance(r["score"], (int, float))]
    lean_pass = sum(1 for r in lean_graded if r["score"] >= 1)
    lean_undetermined = sum(1 for r in lean_rows if r["verdict"] == "undetermined")
    lean_unscored = len(lean_rows) - len(lean_graded) - lean_undetermined

    weighted_num = sum(
        math.sqrt(r["difficulty"] or 0) * (r["score"] or 0) for r in lean_graded
    )
    weighted_den = sum(math.sqrt(r["difficulty"] or 0) for r in lean_graded)

    summary = {
        "run_id": manifest.get("run_id"),
        "channel": manifest.get("channel"),
        "model": manifest.get("model"),
        "items_total": len(rows),
        "short_total": len(short_rows),
        "lean_total": len(lean_rows),
        "short_graded": len(graded_short),
        "short_format_ok": format_ok,
        "short_verifier_required": verifier,
        "short_no_answer": no_answer,
        "short_proof_status_counts": dict(proof_counts),
        "lean_graded": len(lean_graded),
        "lean_pass": lean_pass,
        "lean_undetermined": lean_undetermined,
        "lean_unscored": lean_unscored,
        "lean_weighted_score": round(100 * weighted_num / weighted_den, 2) if weighted_den else None,
        "input_tokens": sum(r["input_tokens"] or 0 for r in rows),
        "output_tokens": sum(r["output_tokens"] or 0 for r in rows),
        "wall_seconds": round(sum(r["wall_seconds"] or 0 for r in rows), 1),
        "graded": bool(results),
    }
    return {"summary": summary, "rows": rows, "manifest": manifest}


def render_markdown(report: dict) -> str:
    summary = report["summary"]
    manifest = report["manifest"]
    lines = [
        f"# MathBench run {summary['run_id']}",
        "",
        f"- channel: {summary['channel']}",
        f"- model: {summary['model']}",
        f"- created: {manifest.get('created_at')}",
        f"- conditions: {json.dumps(manifest.get('conditions', {}), ensure_ascii=False)}",
        "",
        "## Summary",
        "",
        f"- items attempted: {summary['items_total']} (short {summary['short_total']}, Lean {summary['lean_total']})",
    ]
    if summary["graded"]:
        lean_line = f"- Lean: passed {summary['lean_pass']}/{summary['lean_graded']}"
        extra = []
        if summary["lean_undetermined"]:
            extra.append(f"{summary['lean_undetermined']} undetermined")
        if summary["lean_unscored"]:
            extra.append(f"{summary['lean_unscored']} unscored")
        if extra:
            lean_line += " (" + ", ".join(extra) + ")"
        lines += [
            f"- short answers: format-valid {summary['short_format_ok']}/{summary['short_graded']}"
            f" (verifier-required {summary['short_verifier_required']}, no answer {summary['short_no_answer']})",
            lean_line,
        ]
        if proof_counts := summary.get("short_proof_status_counts"):
            counts = ", ".join(f"{status} {count}" for status, count in sorted(proof_counts.items()))
            lines.append(f"- short proofs: {counts}. Natural-language verdicts are independent agent assessments.")
        if summary["lean_weighted_score"] is not None:
            lines.append(
                f"- Lean weighted score (official sqrt(difficulty) formula, Lean subset only): "
                f"{summary['lean_weighted_score']}"
            )
    else:
        lines.append("- not graded yet (run: python mb.py grade --run " + str(summary["run_id"]) + ")")
    lines += [
        f"- tokens: in {summary['input_tokens']}, out {summary['output_tokens']}",
        f"- wall time: {summary['wall_seconds']}s",
        "",
        "## Items",
        "",
        "| item | kind | diff | status | verdict | short proof | in/out tokens | turns | time (s) | official pass rate |",
        "|---|---|---|---|---|---|---|---|---|---|",
    ]
    for row in report["rows"]:
        rate = (
            f"{row['official_pass_rate'] * 100:.0f}% of {row['official_arms']}"
            if row["official_pass_rate"] is not None
            else "-"
        )
        tokens = (
            f"{row['input_tokens'] or 0}/{row['output_tokens'] or 0}"
            if row["input_tokens"] is not None or row["output_tokens"] is not None
            else "-"
        )
        proof = row.get("proof_status") or "-"
        reviewer = row.get("proof_reviewer")
        if reviewer and reviewer.get("model"):
            proof += f" ({reviewer['model']})"
        lines.append(
            f"| {row['item_id']} | {row['kind']} | {row['difficulty']} | {row['status']} | "
            f"{row['verdict'] or '-'} | {proof} | {tokens} | "
            f"{row['turns'] if row['turns'] is not None else '-'} | "
            f"{row['wall_seconds'] if row['wall_seconds'] is not None else '-'} | {rate} |"
        )
    notes = [
        f"- {row['item_id']}: " + "; ".join(row["notes"])
        for row in report["rows"]
        if row["notes"]
    ]
    if notes:
        lines += ["", "## Notes", ""] + notes
    artifacts = [
        f"- {row['item_id']}"
        + (f" [response](<{Path(row['response_file']).as_posix()}>)" if row.get("response_file") else "")
        + (f", solution={row['solution_file']}" if row.get("solution_file") else "")
        + (f", experiments={row['experiment_file']}" if row.get("experiment_file") else "")
        for row in report["rows"]
        if row.get("response_file") or row.get("solution_file") or row.get("experiment_file")
    ]
    if artifacts:
        lines += ["", "## Artifacts", ""] + artifacts
    return "\n".join(lines) + "\n"
