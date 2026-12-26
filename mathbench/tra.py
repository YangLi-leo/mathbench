"""Run an existing MathBench selection through the TRA command line."""

from __future__ import annotations

import json
import re
import subprocess
import sys
import tempfile
import time
from argparse import Namespace
from pathlib import Path, PurePosixPath

from . import __version__
from .prompt import problem_text
from .runner import extract_answer
from .store import index_by_id, kind_of, load_items


def _save(path: Path, data: dict | list) -> None:
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False, mode="w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=1)
    Path(f.name).replace(path)


def _read(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


class TraError(RuntimeError):
    def __init__(self, command: str, result: dict):
        self.session_id = (result.get("known") or {}).get("session_id")
        error = result.get("error") or {}
        message = error.get("message", "no confirmed result")
        if result.get("next_step"):
            message += f" ({result['next_step']})"
        super().__init__(f"tra {command}: {message}")


def _tra(command: str, *args: str, events: list | None = None):
    proc = subprocess.run(
        ["tra", *command.split(), *args, "--format", "json"],
        input=json.dumps(events, ensure_ascii=False) if events else "",
        stdout=subprocess.PIPE, encoding="utf-8",
    )
    try:
        result = json.loads(proc.stdout)
    except ValueError as exc:
        raise RuntimeError(f"tra {command}: no JSON reply, inspect TRA before retrying") from exc
    if proc.returncode:
        raise TraError(command, result)
    return result


def _message(item: dict) -> dict:
    return {"type": "user.message", "content": [{"type": "text", "text": problem_text(item)}]}


def _submit(folder: Path, item: dict, agent: dict, options: list[str]) -> None:
    folder.mkdir()
    state = {"status": "submitting", "prompt": problem_text(item)}
    _save(folder / "state.json", state)
    try:
        result = _tra(
            "sessions create", "--agent", json.dumps(agent), "--title", item["id"],
            "--computers", '[{"networking":{"type":"blocked"}}]', *options,
            "--initial-event", "-", events=[_message(item)],
        )
    except TraError as exc:
        state.update(status="unconfirmed", session_id=exc.session_id)
        _save(folder / "state.json", state)
        if exc.session_id:
            print(f"{item['id']}: check Session {exc.session_id}", file=sys.stderr)
        raise
    state.update(session_id=result["session_id"], status="submitted")
    _save(folder / "state.json", state)
    print(f"{item['id']}: {state['session_id']}", flush=True)
    if result["submission"]["status"] != "admitted":
        raise RuntimeError("Initial message unconfirmed. Check the Session history.")


def _download(session_id: str, path: str, folder: Path) -> str:
    listing = _tra("files list", "--scope-id", session_id, "--path", str(PurePosixPath(path).parent))
    files = [f for c in listing["computers"] for f in (c.get("files") or []) if f["path"] == path]
    if len(files) != 1:
        raise RuntimeError(f"{session_id}: expected one file at {path}, found {len(files)}")
    with tempfile.TemporaryDirectory(dir=folder) as tmp:
        target = Path(tmp) / "response"
        _tra("files download", "--file-id", files[0]["file_id"], "--output", str(target))
        text = target.read_text(encoding="utf-8")
    if path.endswith(".lean") and text.strip():
        return f"```lean\n{text}\n```\n"
    return text


def _record(run_dir: Path, item: dict, session: dict, text: str) -> None:
    response = run_dir / "responses" / f"{item['id']}.md"
    response.write_text(text, encoding="utf-8")
    record = {
        "run_id": run_dir.name, "item_id": item["id"], "kind": kind_of(item),
        "channel": "tra", "session_id": session["id"], "model": session["agent"]["model"]["id"],
        "status": "ok", "error": None, "turns": None, "usage": session.get("usage"),
        "wall_seconds": (session.get("stats") or {}).get("duration_seconds"),
        "final_text": text, "answer": extract_answer(item, text),
        "proof_required": kind_of(item) == "short", "prompt": problem_text(item),
        "response_file": str(response.relative_to(run_dir)),
    }
    _save(run_dir / "items" / f"{item['id']}.json", record)


def _collect(run_dir: Path, item: dict, response_path: str | None) -> bool:
    folder = run_dir / "tra" / item["id"]
    state = _read(folder / "state.json")
    sid = state["session_id"]
    if not isinstance(sid, str) or not sid.strip():
        raise RuntimeError("Missing or invalid recorded TRA Session ID")
    session = _tra("sessions retrieve", "--session-id", sid)
    if not isinstance(session, dict) or session.get("id") != sid:
        raise RuntimeError(f"{sid}: missing or mismatched TRA Session ID")
    _save(folder / "session.json", session)
    if session["status"] in ("running", "rescheduling"):
        return False

    events = _tra("sessions:events list", "--session-id", sid)
    _save(folder / "events.json", events)
    if session["status"] != "idle" or session.get("archived_at"):
        raise RuntimeError(f"{sid}: Session terminated or archived")
    inputs = [e for e in events if e["type"].startswith("user.")]
    if (len(inputs) != 1 or inputs[0]["type"] != "user.message"
            or inputs[0].get("content") != _message(item)["content"]):
        raise RuntimeError(f"{sid}: could not confirm exactly one original question")
    if inputs[0].get("delivery_status") == "undelivered":
        raise RuntimeError(f"{sid}: question undelivered")
    turn = events[events.index(inputs[0]) + 1:]
    idle = [e for e in turn if e["type"] == "session.status_idle"]
    errors = [e["error"] for e in turn if e["type"] == "session.error"]
    if any((error.get("retry_status") or {}).get("type") != "retrying" for error in errors):
        raise RuntimeError(f"{sid}: unresolved Session error, see events.json")
    if not idle:
        return False
    reason = idle[-1]["stop_reason"]["type"]
    if reason != "end_turn":
        raise RuntimeError(f"{sid}: stopped with {reason}")
    if not inputs[0].get("processed_at"):
        return False
    if response_path:
        text = _download(sid, response_path, folder)
    else:
        messages = [e for e in turn if e["type"] == "agent.message"]
        parts = messages[-1]["content"] if messages else []
        text = "".join(p["text"] for p in parts if p["type"] == "text")
    if not text.strip():
        raise RuntimeError(f"{sid}: no final response")
    _record(run_dir, item, session, text)
    state.update(status="collected")
    _save(folder / "state.json", state)
    print(f"{item['id']}: collected", flush=True)
    return True


def _start(args: Namespace, run_dir: Path, bank: dict) -> dict:
    if not args.ids or len(set(args.ids)) != len(args.ids):
        raise ValueError("Supply distinct item IDs with --ids")
    for key in args.ids:
        if key not in bank or not problem_text(bank[key]).strip():
            raise ValueError(f"Unknown or empty problem: {key}")
    if args.response_path:
        path = PurePosixPath(args.response_path)
        if not path.is_absolute() or ".." in path.parts or path.suffix not in (".lean", ".md"):
            raise ValueError("Use an absolute --response-path ending in .lean or .md")
        if path.suffix == ".lean" and any(kind_of(bank[k]) != "lean" for k in args.ids):
            raise ValueError("A .lean response requires formal proof items")
    if args.dry_run:
        for key in args.ids:
            print(json.dumps({"item_id": key, "initial_event": [_message(bank[key])]}, ensure_ascii=False))
        return {}
    if not args.agent or not args.agent.is_file() or args.agent.suffix != ".md":
        raise ValueError("Supply a TRA Agent Markdown file with --agent")
    if args.providers:
        selectors = json.loads(args.providers)
        if not isinstance(selectors, dict) or not all(
            isinstance(v, dict) and set(v) == {"credential_id"} for v in selectors.values()
        ):
            raise ValueError("--providers must map provider names to credential_id selections")
    run_dir.mkdir(parents=True)
    for name in ("tra", "responses", "items"):
        (run_dir / name).mkdir()
    published = _tra("apply", str(args.agent.resolve()))
    model = next((p["model"] for p in published["payers"] if p["role"] == "agent"), None)
    manifest = {
        "run_id": run_dir.name, "created_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "harness_version": __version__, "channel": "tra", "item_ids": args.ids,
        "agent": {"id": published["agent_id"], "version": published["version"]},
        "model": model, "environment_id": args.environment_id,
        "workspace_id": published["workspace_id"], "response_path": args.response_path,
        "conditions": {"network": "blocked on the execution computer", "attempts_per_item": 1},
    }
    _save(run_dir / "manifest.json", manifest)
    return manifest


def _monitor(args: Namespace, run_dir: Path, bank: dict, manifest: dict) -> int:
    active, waiting, incomplete = [], [], []
    options = []
    for vault in args.vault_id or []:
        options.extend(["--vault-id", vault])
    if args.environment_id:
        options.extend(["--environment-id", args.environment_id])
    if args.providers:
        options.extend(["--providers", args.providers])
    for key in manifest["item_ids"]:
        if not args.resume:
            waiting.append(key)
            continue
        path = run_dir / "tra" / key / "state.json"
        state = _read(path) if path.exists() else {}
        if not state.get("session_id"):
            print(f"{key}: no recorded Session ID, inspect before retrying", file=sys.stderr)
            incomplete.append(key)
        elif state["prompt"] != problem_text(bank[key]):
            raise ValueError(f"{key}: item bank changed since submission")
        elif state["status"] != "collected":
            active.append(key)

    deadline = time.monotonic() + args.max_seconds

    def check_time() -> None:
        if time.monotonic() >= deadline:
            raise RuntimeError("Local observation time expired. Check TRA for ongoing work.")

    while active or waiting:
        while waiting and len(active) < args.parallel:
            check_time()
            key = waiting.pop(0)
            _submit(run_dir / "tra" / key, bank[key], manifest["agent"], options)
            active.append(key)
        for key in active.copy():
            check_time()
            try:
                if _collect(run_dir, bank[key], manifest["response_path"]):
                    active.remove(key)
            except (OSError, KeyError, ValueError, RuntimeError) as exc:
                print(f"{key}: {exc}", file=sys.stderr)
                path = run_dir / "tra" / key / "state.json"
                _save(path, {**_read(path), "status": "collection_failed"})
                incomplete.append(key)
                active.remove(key)
                incomplete.extend(waiting)
                waiting.clear()
        if active:
            time.sleep(min(5, max(0, deadline - time.monotonic())))
    if incomplete:
        raise RuntimeError(f"No submission collected for: {', '.join(incomplete)}")
    return 0


def run(args: Namespace, runs: Path) -> int:
    try:
        unsupported = ("kind", "field", "board", "min_difficulty", "max_difficulty", "limit",
                       "sample", "seed", "model", "config", "base_url", "protocol", "system",
                       "prompt_order", "max_tokens", "thinking_budget", "extra_body", "auth_style")
        for name in unsupported:
            if getattr(args, name) is not None:
                raise ValueError(f"--{name.replace('_', '-')} does not apply to TRA runs")
        if args.allow_network_search or args.max_turns != 300 or args.python_timeout != 300:
            raise ValueError("TRA runs use a blocked computer and the published Agent's settings")
        if args.parallel < 1 or not args.max_seconds > 0:
            raise ValueError("--parallel and --max-seconds must be positive")
        if args.resume and (not args.run_id or args.dry_run or args.ids is not None or args.agent
                            or args.environment_id or args.response_path or args.vault_id or args.providers):
            raise ValueError("Resume with --channel tra --run-id NAME --resume")
        name = args.run_id or time.strftime("%Y%m%d-%H%M%S-tra")
        if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]*", name):
            raise ValueError("Use a simple run name")
        run_dir = runs / name
        bank = index_by_id(load_items())
        if args.resume:
            manifest = _read(run_dir / "manifest.json")
            if manifest["channel"] != "tra" or manifest["workspace_id"] != _tra("auth status")["workspace_id"]:
                raise ValueError("Choose a TRA run in the current Workspace")
        else:
            manifest = _start(args, run_dir, bank)
            if args.dry_run:
                return 0
        print(f"TRA run {name}", flush=True)
        return _monitor(args, run_dir, bank, manifest)
    except KeyboardInterrupt:
        print("Local observation stopped. Check TRA for ongoing work.", file=sys.stderr)
        return 130
    except (OSError, KeyError, ValueError, RuntimeError) as exc:
        print(f"TRA: {exc}", file=sys.stderr)
        return 1
