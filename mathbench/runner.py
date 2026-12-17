"""Model runner: the tool loop that solves one item under the official conditions."""

from __future__ import annotations

import json
import queue
import threading
import time
from dataclasses import dataclass, field
from pathlib import Path

from . import api, grade, leanenv, tools
from .prompt import build_prompt
from .store import kind_of

PYTHON_TOOL = {
    "name": "python",
    "description": (
        "Run Python 3 code offline (sympy and numpy are available). Network access is "
        "disabled. Files written to the working directory persist between calls. "
        "Returns exit code, stdout and stderr."
    ),
    "schema": {
        "type": "object",
        "properties": {
            "code": {"type": "string", "description": "Python source to execute"}
        },
        "required": ["code"],
    },
}

LEAN_CHECK_TOOL = {
    "name": "lean_check",
    "description": (
        "Compile Lean 4 text in the problem context (the header is prepended "
        "automatically). Returns compile errors with line numbers relative to your text, "
        "the output of #check/#print/#eval, the number of sorrys, and #print axioms for "
        "every theorem/lemma you declare. Partial proofs with sorry are fine while "
        "developing. 300 s wall limit."
    ),
    "schema": {
        "type": "object",
        "properties": {"text": {"type": "string", "description": "Lean 4 source"}},
        "required": ["text"],
    },
}

def lean_search_tool(allow_network: bool) -> dict:
    """The search tool. The official conditions forbid network access, so only the
    local Mathlib search is offered unless a run explicitly opts in."""
    sources = ["local", "leansearch", "loogle"] if allow_network else ["local"]
    description = "Search declarations. src=local: names and statements available in this context"
    if allow_network:
        description += (
            "; src=leansearch: natural-language search over Mathlib; src=loogle: "
            "type-pattern search over Mathlib"
        )
    return {
        "name": "lean_search",
        "description": description + ".",
        "schema": {
            "type": "object",
            "properties": {
                "query": {"type": "string"},
                "src": {"type": "string", "enum": sources},
            },
            "required": ["query", "src"],
        },
    }


def tool_specs(kind: str, allow_network_search: bool = False) -> list[dict]:
    specs = [PYTHON_TOOL]
    if kind == "lean":
        specs += [LEAN_CHECK_TOOL, lean_search_tool(allow_network_search)]
    return specs


@dataclass
class RunOptions:
    system: str | None = None
    prompt_order: str | None = None
    max_turns: int | None = 300
    max_seconds: float = 6 * 3600
    python_timeout: int = 300
    context_limit_tokens: int | None = None
    tool_output_limit: int = 20000
    allow_network_search: bool = False
    live_progress: bool = False


def execute_tool(
    call: dict,
    item: dict,
    workdir: Path,
    python_timeout: int,
    allow_network_search: bool = False,
) -> dict:
    name = call.get("name")
    args = call.get("input") or {}
    started = time.time()
    try:
        if name == "python":
            out = tools.run_python(str(args.get("code", "")), workdir=workdir, timeout=python_timeout)
        elif name == "lean_check":
            out = leanenv.lean_check(item, str(args.get("text", "")), workdir=workdir)
        elif name == "lean_search":
            src = str(args.get("src", "local"))
            if src != "local" and not allow_network_search:
                return {
                    "name": name,
                    "text": "network search is disabled for this run: use src=local",
                    "is_error": True,
                    "seconds": 0.0,
                }
            out = leanenv.lean_search(item, str(args.get("query", "")), src)
        else:
            return {
                "name": name,
                "text": f"unknown tool: {name}",
                "is_error": True,
                "seconds": 0.0,
            }
    except Exception as exc:  # noqa: BLE001 - reported back to the model
        return {
            "name": name,
            "text": f"tool error: {exc}",
            "is_error": True,
            "seconds": round(time.time() - started, 2),
        }
    return {
        "name": name,
        "text": out["text"],
        "is_error": not out.get("ok", True),
        "seconds": out.get("seconds", round(time.time() - started, 2)),
    }


def estimate_tokens(messages: list[dict]) -> int:
    total = 0
    for message in messages:
        content = message.get("content")
        if isinstance(content, str):
            total += len(content)
            continue
        for block in content or []:
            if not isinstance(block, dict):
                total += len(str(block))
                continue
            for key in ("text", "content", "thinking", "input", "arguments"):
                value = block.get(key)
                if isinstance(value, str):
                    total += len(value)
                elif value is not None:
                    total += len(json.dumps(value, ensure_ascii=False))
    return total // 4


def _clip_tool_outputs(messages: list[dict], limit: int) -> None:
    for message in messages:
        content = message.get("content")
        if isinstance(content, list):
            for block in content:
                if isinstance(block, dict) and block.get("type") == "tool_result":
                    text = block.get("content")
                    if isinstance(text, str) and len(text) > limit:
                        block["content"] = text[:limit] + f"\n... [truncated {len(text) - limit} chars]"
        elif message.get("role") == "tool" and isinstance(content, str) and len(content) > limit:
            message["content"] = content[:limit] + f"\n... [truncated {len(content) - limit} chars]"


def _drop_oldest_turn(messages: list[dict]) -> bool:
    for index in range(1, len(messages)):
        if messages[index].get("role") != "assistant":
            continue
        end = index + 1
        while end < len(messages) and messages[end].get("role") == "tool":
            end += 1
        if end < len(messages) and messages[end].get("role") == "user":
            content = messages[end].get("content")
            if isinstance(content, list) and any(
                isinstance(b, dict) and b.get("type") == "tool_result" for b in content
            ):
                end += 1
        del messages[index:end]
        return True
    return False


def trim_messages(messages: list[dict], limit_tokens: int, tool_output_limit: int) -> None:
    _clip_tool_outputs(messages, tool_output_limit)
    while estimate_tokens(messages) > limit_tokens and len(messages) > 3:
        if not _drop_oldest_turn(messages):
            break


def extract_answer(item: dict, response: str) -> str | None:
    if kind_of(item) == "lean":
        block, _ = leanenv.extract_final_block(response or "")
        return block
    answer, _ = grade.extract_final_answer(response or "")
    return answer


def _interruptible_completion(client, system, messages, specs, stop):
    pending = queue.Queue(maxsize=1)

    def request():
        try:
            result = client.complete(system=system, messages=messages, tools=specs)
        except Exception as exc:
            pending.put((None, exc))
        else:
            pending.put((result, None))

    threading.Thread(target=request, daemon=True).start()
    while True:
        if stop():
            return None
        try:
            result, error = pending.get(timeout=0.5)
        except queue.Empty:
            continue
        if error is not None:
            raise error
        return result


def run_item_api(
    client: api.Client,
    item: dict,
    common: list[dict],
    *,
    run_dir: Path,
    options: RunOptions,
    dialogue: list[dict] | None = None,
) -> dict:
    kind = kind_of(item)
    prompt = dialogue[0]["content"] if dialogue else build_prompt(item, common, options.prompt_order)
    workdir = run_dir / "work" / item["id"]
    workdir.mkdir(parents=True, exist_ok=True)

    limit_tokens = options.context_limit_tokens
    if limit_tokens is None:
        window = client.context_window or 200000
        limit_tokens = int(window * 0.8)

    messages: list[dict] = list(dialogue) if dialogue else [{"role": "user", "content": prompt}]
    transcript: list[dict] = []
    usage = {
        "input_tokens": 0,
        "output_tokens": 0,
        "cache_read_tokens": 0,
        "cache_write_tokens": 0,
    }
    tool_log: list[dict] = []
    turns = 0
    status = "ok"
    error: str | None = None
    final_text = ""
    started = time.time()
    specs = tool_specs(kind, options.allow_network_search)

    def checkpoint(event: str, **fields):
        if options.live_progress:
            now = time.time()
            with (run_dir / "live.jsonl").open("a", encoding="utf-8") as out:
                out.write(json.dumps(dict(event=event, unix_time=now, elapsed_seconds=round(now - started, 1),
                                          **fields), ensure_ascii=False) + "\n")

    def stop() -> bool:
        nonlocal status, error
        marker = run_dir / "stop.txt"
        if options.live_progress and marker.is_file():
            error = marker.read_text(encoding="utf-8-sig").strip() or "Stopped by review."
            status = "cancelled" if error.startswith("Cancelled by user") else "loop_stopped"
            return True
        if time.time() - started >= options.max_seconds:
            status = "timeout"
            return True
        return False

    checkpoint("start", item_id=item["id"], limit_seconds=options.max_seconds, review_interval_seconds=600)

    while True:
        if options.max_turns is not None and turns >= options.max_turns:
            status = "max_turns"
            break
        if stop():
            break
        trim_messages(messages, limit_tokens, options.tool_output_limit)
        try:
            checkpoint("request", turn=turns + 1)
            if options.live_progress:
                response = _interruptible_completion(client, options.system, messages, specs, stop)
                if response is None:
                    break
            else:
                response = client.complete(system=options.system, messages=messages, tools=specs)
        except api.ApiError as exc:
            status = "api_error"
            error = str(exc)
            break
        turns += 1
        for key in usage:
            usage[key] += response["usage"].get(key, 0) or 0
        messages.append(response["assistant_message"])
        transcript.append(
            {
                "turn": turns,
                "assistant": response["assistant_message"],
                "usage": response["usage"],
                "stop_reason": response["stop_reason"],
            }
        )
        if options.live_progress:
            message = response["assistant_message"]
            checkpoint("response", turn=turns, stop_reason=response["stop_reason"],
                       reasoning=message.get("reasoning_content") or message.get("reasoning") or response.get("thinking") or "",
                       tools=[{"name": call.get("name"), "input": call.get("input")} for call in response["tool_calls"]])
        if not response["tool_calls"]:
            final_text = response["text"]
            break
        results = []
        for call in response["tool_calls"]:
            if options.live_progress and stop():
                break
            timeout = options.python_timeout
            if options.live_progress:
                timeout = min(timeout, max(0.1, options.max_seconds - (time.time() - started)))
            out = execute_tool(
                call, item, workdir, timeout, options.allow_network_search
            )
            checkpoint("tool_result", turn=turns, **out)
            tool_log.append(
                {
                    "turn": turns,
                    "name": out["name"],
                    "seconds": out["seconds"],
                    "is_error": out["is_error"],
                    "input": call.get("input"),
                }
            )
            results.append(
                {"id": call["id"], "text": out["text"], "is_error": out["is_error"]}
            )
        for message in client.tool_result_messages(results):
            messages.append(message)
        transcript.append({"turn": turns, "tool_results": results})

    wall = round(time.time() - started, 2)
    transcripts = run_dir / "transcripts"
    transcripts.mkdir(parents=True, exist_ok=True)
    (transcripts / f"{item['id']}.json").write_text(
        json.dumps(transcript, ensure_ascii=False, indent=1), encoding="utf-8"
    )

    response_file = None
    if final_text:
        path = run_dir / "responses" / f"{item['id']}.md"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(final_text, encoding="utf-8")
        response_file = str(path)

    record = {
        "run_id": run_dir.name,
        "item_id": item["id"],
        "kind": kind,
        "channel": "api",
        "model": client.model_ref,
        "status": status,
        "error": error,
        "turns": turns,
        "usage": usage,
        "wall_seconds": wall,
        "tool_calls": tool_log,
        "final_text": final_text,
        "answer": extract_answer(item, final_text),
        "proof_required": kind == "short",
        "response_file": response_file,
        "prompt": prompt,
        "transcript": f"transcripts/{item['id']}.json",
    }
    items_dir = run_dir / "items"
    items_dir.mkdir(parents=True, exist_ok=True)
    (items_dir / f"{item['id']}.json").write_text(
        json.dumps(record, ensure_ascii=False, indent=1), encoding="utf-8"
    )
    checkpoint("finish", status=status, answer=record["answer"], turns=turns)
    return record
