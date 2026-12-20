"""Unified run statistics, written atomically under the run directory.

Token usage accepts both the existing mathbench.api.Client shape
(input_tokens/output_tokens/cache_read_tokens/cache_write_tokens) and MCode-style
input/output/cache field aliases. Cache accounting is explicit: cached tokens are
never silently added to reported input tokens twice. The per-call convention is
recorded as cache_accounting:
  - included_in_input:  cache_read_tokens are already a subset of input_tokens
  - separate_from_input: input_tokens excludes cache_read/cache_write tokens
  - unspecified: no convention metadata was available; reported input is kept
    as uncached and cache fields are counted separately (documented behavior)
"""
from __future__ import annotations

import copy
import json
import threading
import time
from pathlib import Path

TOKEN_FIELDS = (
    "input_tokens",
    "output_tokens",
    "cache_read_tokens",
    "cache_write_tokens",
    "uncached_input_tokens",
    "total_input_tokens",
    "total_tokens",
)


def _num(value):
    if isinstance(value, bool) or value is None:
        return 0
    if isinstance(value, (int, float)):
        return int(value)
    if isinstance(value, str):
        try:
            return int(float(value))
        except ValueError:
            return 0
    return 0


def _first(usage, paths):
    for path in paths:
        cur = usage
        ok = True
        for key in path.split("."):
            if isinstance(cur, dict) and key in cur:
                cur = cur[key]
            else:
                ok = False
                break
        if ok and cur is not None:
            return _num(cur)
    return 0


INPUT_PATHS = (
    "input_tokens", "prompt_tokens", "input", "inputTokens", "promptTokens",
    "input_token_count", "tokens.input", "usage.input_tokens", "input.tokens",
)
OUTPUT_PATHS = (
    "output_tokens", "completion_tokens", "output", "outputTokens", "completionTokens",
    "output_token_count", "tokens.output", "usage.output_tokens", "output.tokens",
)
CACHE_READ_PATHS = (
    "cache_read_tokens", "cache_read_input_tokens", "cached_tokens", "cache_read",
    "cacheReadTokens", "cache_read_token_count", "cache_hit_tokens",
    "cacheHitTokens", "input_cache_read", "input_cache_read_tokens",
    "input_cache_hit_tokens", "prompt_cache_hit_tokens", "tokens.cache_read",
    "cache.hit_tokens", "cache.read", "cache.read_tokens",
    "prompt_tokens_details.cached_tokens", "input_tokens_details.cached_tokens",
    "input_tokens_details.cache_read_tokens",
)
CACHE_WRITE_PATHS = (
    "cache_write_tokens", "cache_creation_input_tokens", "cache_creation_tokens",
    "cache_write", "cacheWriteTokens", "cache_creation_token_count",
    "input_cache_write", "input_cache_write_tokens", "input_cache_creation",
    "input_cache_creation_tokens", "tokens.cache_write",
    "cache.write", "cache.write_tokens", "cache.creation", "cache.creation_tokens",
    "input_tokens_details.cache_creation_tokens",
)


def normalize_usage(usage, protocol=None):
    """Normalize one API/MCode usage object into explicit token fields."""
    if not isinstance(usage, dict):
        usage = {}
    elif isinstance(usage.get("usage"), dict) and not any(
        key in usage for key in ("input_tokens", "prompt_tokens", "inputTokens", "input")
    ):
        usage = usage["usage"]
    input_tokens = _first(usage, INPUT_PATHS)
    output_tokens = _first(usage, OUTPUT_PATHS)
    cache_read = _first(usage, CACHE_READ_PATHS)
    cache_write = _first(usage, CACHE_WRITE_PATHS)

    explicit = usage.get("cache_accounting")
    if explicit is None:
        explicit = usage.get("cache_in_input", usage.get("cache_included_in_input"))
    convention = None
    if isinstance(explicit, str) and explicit in ("included_in_input", "separate_from_input", "unspecified"):
        convention = explicit
    elif isinstance(explicit, bool):
        convention = "included_in_input" if explicit else "separate_from_input"
    if convention is None:
        proto = (protocol or usage.get("protocol") or "").lower()
        total_explicit = _first(usage, ("totalTokens", "total_tokens", "total"))
        cache_sum = cache_read + cache_write
        if proto == "anthropic":
            convention = "separate_from_input"
        elif proto in ("chat-completions", "openai"):
            convention = "included_in_input"
        elif total_explicit and cache_sum and (
            input_tokens + output_tokens + cache_sum == total_explicit
        ):
            # MCode explicit total: inputTokens + cacheReadTokens + outputTokens = totalTokens.
            convention = "separate_from_input"
        elif total_explicit and input_tokens + output_tokens == total_explicit and cache_read <= input_tokens:
            convention = "included_in_input"
        elif any(k in usage for k in ("prompt_tokens", "completion_tokens")) or isinstance(
            usage.get("prompt_tokens_details"), dict
        ):
            convention = "included_in_input"
        elif any(k in usage for k in (
            "cache_read_input_tokens", "cache_creation_input_tokens",
            "cacheReadInputTokens", "cacheCreationInputTokens",
        )):
            convention = "separate_from_input"
        else:
            convention = "unspecified"

    if convention == "included_in_input":
        uncached = max(0, input_tokens - cache_read)
        total_input = input_tokens + cache_write
    elif convention == "separate_from_input":
        uncached = input_tokens
        total_input = input_tokens + cache_read + cache_write
    else:
        uncached = input_tokens
        total_input = input_tokens + cache_read + cache_write
    return {
        "input_tokens": input_tokens,
        "output_tokens": output_tokens,
        "cache_read_tokens": cache_read,
        "cache_write_tokens": cache_write,
        "uncached_input_tokens": uncached,
        "total_input_tokens": total_input,
        "total_tokens": total_input + output_tokens,
        "cache_accounting": convention,
    }


def _new_tokens():
    out = {key: 0 for key in TOKEN_FIELDS}
    out["cache_accounting"] = []
    return out


def _add_tokens(target, normalized):
    for key in TOKEN_FIELDS:
        target[key] = target.get(key, 0) + normalized.get(key, 0)
    accounting = normalized.get("cache_accounting", "unspecified")
    if accounting not in target["cache_accounting"]:
        target["cache_accounting"].append(accounting)


def model_name(client):
    for attr in ("model_id", "model_ref", "model", "name"):
        value = getattr(client, attr, None)
        if isinstance(value, str) and value.strip():
            return value
    return "unknown"


class RunStats:
    def __init__(
        self,
        path,
        run_id,
        *,
        item_id=None,
        mode=None,
        models=None,
        max_seconds=7200,
        max_turns=300,
    ):
        self.path = Path(path)
        self.lock = threading.RLock()
        self.started = time.time()
        self.started_mono = time.monotonic()
        self.data = {
            "run_id": run_id,
            "item_id": item_id,
            "mode": mode,
            "started_at": self.started,
            "finished_at": None,
            "elapsed_seconds": 0.0,
            "status": "running",
            "final_status": None,
            "verdict": None,
            "error": None,
            "result": None,
            "configured_models": dict(models or {}),
            "budget": {
                "max_seconds": max_seconds,
                "max_turns": max_turns,
                "turns_used": 0,
            },
            "roles": {},
            "models": {},
            "by_role_model": {},
            "tokens": _new_tokens(),
            "tools": {"calls": 0, "failures": 0, "by_name": {}, "by_role": {}},
            "monitor": {
                "observations": 0,
                "loop_verdicts": 0,
                "hints_queued": 0,
                "hints_injected": 0,
                "unavailable": 0,
                "errors": 0,
                "by_role": {},
            },
            "grading": {"calls": 0, "seconds": 0.0, "pass": 0, "fail": 0, "unavailable": 0},
            "routing": [],
            "counts": {"model_calls": 0, "model_call_errors": 0, "blueprint_attempts": 0},
        }
        self._write_locked()

    def _write_locked(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_name(self.path.name + ".tmp")
        tmp.write_text(json.dumps(self.data, ensure_ascii=False, indent=2), encoding="utf-8")
        tmp.replace(self.path)

    def write(self):
        with self.lock:
            self._write_locked()

    def set_context(self, *, item_id=None, mode=None, models=None):
        with self.lock:
            if item_id is not None:
                self.data["item_id"] = item_id
            if mode is not None:
                self.data["mode"] = mode
            if models:
                self.data["configured_models"].update(models)
            self._write_locked()

    def set_turns(self, turns):
        with self.lock:
            self.data["budget"]["turns_used"] = int(turns)

    def _role_bucket(self, role, model):
        bucket = self.data["roles"].setdefault(role, {
            "model": model,
            "models": [],
            "calls": 0,
            "errors": 0,
            "seconds": 0.0,
            "tokens": _new_tokens(),
            "tools": {"calls": 0, "failures": 0, "by_name": {}},
        })
        if isinstance(model, str) and model and model not in bucket["models"]:
            bucket["models"].append(model)
        return bucket

    def _model_bucket(self, model, role):
        bucket = self.data["models"].setdefault(model, {
            "calls": 0,
            "errors": 0,
            "seconds": 0.0,
            "tokens": _new_tokens(),
            "roles": [],
        })
        if role not in bucket["roles"]:
            bucket["roles"].append(role)
        return bucket

    def _role_model_bucket(self, role, model):
        key = f"{role}|{model}"
        return self.data["by_role_model"].setdefault(key, {
            "role": role,
            "model": model,
            "calls": 0,
            "errors": 0,
            "seconds": 0.0,
            "tokens": _new_tokens(),
        })

    def record_call(self, role, model, usage=None, seconds=0.0, *, protocol=None, ok=True, error=None, response=None):
        if usage is None and isinstance(response, dict):
            usage = response.get("usage") if isinstance(response.get("usage"), dict) else response
        normalized = normalize_usage(usage, protocol)
        model = model or "unknown"
        with self.lock:
            self.data["counts"]["model_calls"] += 1
            if not ok:
                self.data["counts"]["model_call_errors"] += 1
            role_bucket = self._role_bucket(role, model)
            role_bucket["calls"] += 1
            role_bucket["seconds"] = round(role_bucket["seconds"] + float(seconds or 0.0), 3)
            if not ok:
                role_bucket["errors"] += 1
            _add_tokens(role_bucket["tokens"], normalized)

            model_bucket = self._model_bucket(model, role)
            model_bucket["calls"] += 1
            model_bucket["seconds"] = round(model_bucket["seconds"] + float(seconds or 0.0), 3)
            if not ok:
                model_bucket["errors"] += 1
            _add_tokens(model_bucket["tokens"], normalized)

            rm_bucket = self._role_model_bucket(role, model)
            rm_bucket["calls"] += 1
            rm_bucket["seconds"] = round(rm_bucket["seconds"] + float(seconds or 0.0), 3)
            if not ok:
                rm_bucket["errors"] += 1
            _add_tokens(rm_bucket["tokens"], normalized)

            self.data["tokens"]["total_tokens"] += normalized["total_tokens"]
            self.data["tokens"]["input_tokens"] += normalized["input_tokens"]
            self.data["tokens"]["output_tokens"] += normalized["output_tokens"]
            self.data["tokens"]["cache_read_tokens"] += normalized["cache_read_tokens"]
            self.data["tokens"]["cache_write_tokens"] += normalized["cache_write_tokens"]
            self.data["tokens"]["uncached_input_tokens"] += normalized["uncached_input_tokens"]
            self.data["tokens"]["total_input_tokens"] += normalized["total_input_tokens"]
            if normalized["cache_accounting"] not in self.data["tokens"]["cache_accounting"]:
                self.data["tokens"]["cache_accounting"].append(normalized["cache_accounting"])
            self._write_locked()

    def record_tool(self, role, model, name, failed=False, seconds=0.0, *, outcome=None):
        name = name or "unknown"
        failed = bool(failed)
        with self.lock:
            tools = self.data["tools"]
            outcome=outcome or ("other_error" if failed else "ok")
            by_outcome=tools.setdefault("by_outcome",{}).setdefault(outcome,{"calls":0,"seconds":0.0})
            by_outcome["calls"]+=1
            by_outcome["seconds"]=round(by_outcome["seconds"]+seconds,3)
            tools["calls"] += 1
            if failed:
                tools["failures"] += 1
            by_name = tools["by_name"].setdefault(name, {"calls": 0, "failures": 0})
            grouped=by_name.setdefault("by_outcome",{})
            grouped[outcome]=grouped.get(outcome,0)+1
            by_name["calls"] += 1
            if failed:
                by_name["failures"] += 1
            by_role = tools["by_role"].setdefault(role, {"calls": 0, "failures": 0})
            by_role["calls"] += 1
            if failed:
                by_role["failures"] += 1
            role_bucket = self._role_bucket(role, model or "unknown")
            role_bucket["tools"]["calls"] += 1
            if failed:
                role_bucket["tools"]["failures"] += 1
            tname = role_bucket["tools"]["by_name"].setdefault(name, {"calls": 0, "failures": 0})
            tname["calls"] += 1
            if failed:
                tname["failures"] += 1
            self._write_locked()

    def record_grading(self, result, seconds=0.0):
        passed = isinstance(result, dict) and result.get("score") == 1
        unavailable = isinstance(result, dict) and result.get("score") is None
        with self.lock:
            grading = self.data["grading"]
            grading["calls"] += 1
            grading["seconds"] = round(grading["seconds"] + float(seconds or 0.0), 3)
            if unavailable:
                grading["unavailable"] += 1
            elif passed:
                grading["pass"] += 1
            else:
                grading["fail"] += 1
            self._write_locked()

    def record_monitor_check(self, key, data):
        status = data.get("status") if isinstance(data, dict) else None
        with self.lock:
            mon = self.data["monitor"]
            mon["observations"] += 1
            if status == "loop":
                mon["loop_verdicts"] += 1
            if status == "unavailable":
                mon["unavailable"] += 1
            if isinstance(data, dict) and data.get("error"):
                mon["errors"] += 1
            entry = mon["by_role"].setdefault(key, {
                "observations": 0,
                "loop_verdicts": 0,
                "hints_queued": 0,
                "hints_injected": 0,
                "unavailable": 0,
                "errors": 0,
            })
            entry["observations"] += 1
            if status == "loop":
                entry["loop_verdicts"] += 1
            if status == "unavailable":
                entry["unavailable"] += 1
            if isinstance(data, dict) and data.get("error"):
                entry["errors"] += 1
            self._write_locked()

    def record_hint(self, key, stage, data=None):
        with self.lock:
            mon = self.data["monitor"]
            if stage == "queued":
                mon["hints_queued"] += 1
            elif stage == "injected":
                mon["hints_injected"] += 1
            entry = mon["by_role"].setdefault(key, {
                "observations": 0,
                "loop_verdicts": 0,
                "hints_queued": 0,
                "hints_injected": 0,
                "unavailable": 0,
                "errors": 0,
            })
            if stage == "queued":
                entry["hints_queued"] += 1
            elif stage == "injected":
                entry["hints_injected"] += 1
            self._write_locked()

    def record_route(self, source, target, reason, detail=None):
        with self.lock:
            self.data["routing"].append({
                "time": round(time.time(), 3),
                "from": source,
                "to": target,
                "reason": reason,
                "detail": detail or {},
            })
            self._write_locked()

    def route(self, source, target, reason, detail=None):
        return self.record_route(source, target, reason, detail)

    def record_blueprint_attempt(self):
        with self.lock:
            self.data["counts"]["blueprint_attempts"] += 1
            self._write_locked()

    def finish(self, status, verdict=None, error=None, result=None):
        with self.lock:
            if self.data["status"] == "completed" and status != "completed":
                return
            now = time.time()
            self.data["finished_at"] = now
            self.data["elapsed_seconds"] = round(now - self.started, 3)
            self.data["status"] = status
            self.data["final_status"] = verdict if verdict is not None else status.upper()
            self.data["verdict"] = verdict
            self.data["error"] = error
            if result is not None:
                self.data["result"] = copy.deepcopy(result)
            self._write_locked()


def stats_path(run_dir):
    return Path(run_dir) / "stats.json"
