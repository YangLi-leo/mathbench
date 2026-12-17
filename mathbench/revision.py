"""Iterate on a graded short-answer proof in its original API dialogue."""

from __future__ import annotations

import json
import shutil
import time
from dataclasses import dataclass
from pathlib import Path

from . import runner
from .proof_review import load_review


@dataclass
class Attempt:
    run_id: str
    manifest: dict
    record: dict
    transcript: list[dict]
    feedback: dict | None


def _read(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def _write(path: Path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=1), encoding="utf-8")


def history(runs: Path, source: str, item_id: str) -> list[Attempt]:
    attempts = []
    visited = set()
    run_id = source
    while run_id:
        directory = runs / run_id
        if directory.resolve() in visited:
            raise ValueError("cycle in the saved feedback ancestry")
        visited.add(directory.resolve())
        manifest = _read(directory / "manifest.json")
        record = _read(directory / "items" / f"{item_id}.json")
        if record.get("channel") != "api" or record.get("kind") != "short":
            raise ValueError("proof revision requires a saved short-answer API dialogue")
        transcript = _read(directory / record["transcript"])
        feedback_path = directory / "feedback.json"
        feedback = _read(feedback_path) if feedback_path.is_file() else None
        attempts.append(Attempt(run_id, manifest, record, transcript, feedback))
        run_id = feedback["continued_from"] if feedback else None
    return list(reversed(attempts))


def feedback_message(findings: list[str], hint: str | None = None) -> str:
    issues = "\n".join(f"{i}. {finding}" for i, finding in enumerate(findings, 1))
    guidance = f"Hint for this revision:\n{hint}\n\n" if hint else ""
    return (
        "An independent reviewer found issues with your last submission. "
        "Continue working on the same problem in this dialogue.\n\n"
        f"{issues}\n\n{guidance}"
        "Address each issue in a full, self-contained revised proof. Justify every essential "
        "step and keep the original offline rules. For a complete proof, put PROOF: on its own "
        "line and end with exactly one FINAL ANSWER: line. If a required step remains unproved, "
        "put INCOMPLETE PROOF: on its own line, identify the unresolved step, and omit the final answer."
    )


def _revision_review(directory: Path, record: dict, judgment: dict) -> dict:
    review = judgment.get("proof_review") or {}
    if judgment.get("format_valid") is not False or record.get("status") != "ok":
        return review
    if not review and (fingerprint := judgment.get("proof_fingerprint")):
        review = load_review(directory, record["item_id"], fingerprint) or {}
    if review.get("status") in ("gap", "accepted"):
        format_notes = [note for note in judgment.get("notes", []) if note not in review["findings"]]
        findings = format_notes or ["Follow the required proof heading and final-answer format."]
        if review["status"] == "gap":
            findings.extend(review["findings"])
        return {"status": "gap", "findings": findings}
    return review


def restore_dialogue(client, attempts: list[Attempt], feedback: str) -> list[dict]:
    messages = [{"role": "user", "content": attempts[0].record["prompt"]}]
    limit = int((client.context_window or 200000) * 0.8)
    for attempt in attempts:
        if attempt.feedback:
            messages.append({"role": "user", "content": attempt.feedback["feedback"]})
        for event in attempt.transcript:
            if "assistant" in event:
                runner.trim_messages(messages, limit, 20000)
                messages.append(event["assistant"])
            elif "tool_results" in event:
                messages.extend(client.tool_result_messages(event["tool_results"]))
    messages.append({"role": "user", "content": feedback})
    runner.trim_messages(messages, limit, 20000)
    return messages


def iterate(runs: Path, output: Path, item: dict, client, attempts: list[Attempt], *,
            max_revisions: int, max_seconds: float | None, grade_run,
            second_revision_hint: str | None = None) -> dict:
    earliest = attempts[0]
    conditions = earliest.manifest.get("conditions", {})
    seconds_limit = max_seconds if max_seconds is not None else conditions.get("max_seconds_per_item", 7200)
    turns_limit = conditions.get("max_turns") or 300
    seconds_used = sum(attempt.record.get("wall_seconds") or 0 for attempt in attempts)
    turns_used = sum(attempt.record.get("turns") or 0 for attempt in attempts)
    item_id = item["id"]
    sources = [attempt.record["model"] for attempt in attempts]
    if any(model != client.model_ref for model in sources):
        raise ValueError("the solver must match the model recorded in the original dialogue")

    output.mkdir(exist_ok=False)
    summary_path = output / "iterations.json"
    summary = {"item_id": item_id, "source": attempts[-1].run_id, "status": "running", "iterations": []}
    _write(summary_path, summary)

    for number in range(1, max_revisions + 1):
        previous = attempts[-1]
        source = runs / previous.run_id
        judgment = _read(source / "results.json").get(item_id, {})
        review = _revision_review(source, previous.record, judgment)
        if review.get("status") != "gap":
            summary["status"] = review.get("status") or judgment.get("verdict") or "no-review"
            break
        remaining_seconds = seconds_limit - seconds_used
        remaining_turns = turns_limit - turns_used
        if remaining_seconds <= 0 or remaining_turns <= 0:
            summary["status"] = "budget-exhausted"
            break

        part = output / f"r{number:02d}"
        part.mkdir()
        run_id = part.relative_to(runs).as_posix()
        revision_number = len(attempts)
        hint = second_revision_hint if revision_number == 2 else None
        feedback = feedback_message(review["findings"], hint)
        dialogue = restore_dialogue(client, attempts, feedback)
        feedback_record = {
            "continued_from": previous.run_id,
            "item_id": item_id,
            "revision_number": revision_number,
            "prior_turns": turns_used,
            "prior_seconds": seconds_used,
            "remaining_seconds": remaining_seconds,
            "remaining_turns": remaining_turns,
            "replayed_assistant_turns": sum(message["role"] == "assistant" for message in dialogue),
            "feedback": feedback,
        }
        if hint:
            feedback_record["hint"] = hint
        _write(part / "feedback.json", feedback_record)
        manifest = {
            **earliest.manifest,
            "run_id": run_id,
            "created_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
            "item_ids": [item_id],
            "continued_from": previous.run_id,
            "conditions": {**conditions, "max_seconds_per_item": remaining_seconds, "max_turns": remaining_turns},
        }
        _write(part / "manifest.json", manifest)
        work = runs / previous.run_id / "work" / item_id
        if work.is_dir():
            shutil.copytree(work, part / "work" / item_id, symlinks=True)

        entry = {"run_id": run_id, "status": "solving"}
        summary["iterations"].append(entry)
        _write(summary_path, summary)
        print(f"{item_id}: revision {number} after {feedback_record['replayed_assistant_turns']} assistant turns", flush=True)
        options = runner.RunOptions(system=earliest.manifest.get("system"), max_turns=remaining_turns,
                                    max_seconds=remaining_seconds, python_timeout=conditions.get("python_timeout", 300),
                                    live_progress=True)
        record = runner.run_item_api(client, item, [], run_dir=part, options=options, dialogue=dialogue)
        turns_used += record["turns"]
        seconds_used += record["wall_seconds"]
        entry.update(status=record["status"], answer=record["answer"], turns=record["turns"], seconds=record["wall_seconds"])
        if record["status"] != "ok":
            summary["status"] = record["status"]
            grade_run(run_id, item_id)
            break
        hint_pending = second_revision_hint and revision_number == 1 and number < max_revisions
        if not hint_pending and any(
            record["final_text"].strip() == attempt.record["final_text"].strip() for attempt in attempts
        ):
            entry["status"] = "unchanged-proof"
            summary["status"] = "unchanged-proof"
            break

        entry["status"] = "reviewing"
        _write(summary_path, summary)
        result = grade_run(run_id, item_id)
        label = result.get("proof_status") or result["verdict"]
        entry.update(status=label, verdict=result["verdict"])
        _write(summary_path, summary)
        if _revision_review(part, record, result).get("status") != "gap":
            summary["status"] = label
            break
        attempts.append(Attempt(run_id, manifest, record, _read(part / record["transcript"]), feedback_record))
    else:
        summary["status"] = "revision-limit"

    summary.update(total_solver_seconds=round(seconds_used, 2), total_solver_turns=turns_used)
    _write(summary_path, summary)
    return summary
