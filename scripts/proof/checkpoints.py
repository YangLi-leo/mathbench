import hashlib
import json
import queue
import threading
import time
import weakref

INTERVAL = 600
from progress_gate import RULE, _effective, decide

_CLIENT_LOCKS = weakref.WeakKeyDictionary()
_CLIENT_LOCKS_GUARD = threading.Lock()
_FALLBACK_LOCKS = {}


def _lock_for_client(client):
    with _CLIENT_LOCKS_GUARD:
        try:
            lock = _CLIENT_LOCKS.get(client)
            if lock is None:
                lock = threading.Lock()
                _CLIENT_LOCKS[client] = lock
            return lock
        except TypeError:
            return _FALLBACK_LOCKS.setdefault(id(client), threading.Lock())


def clip(s, n):
    return s if len(s) <= n else s[: n // 2] + " ... " + s[-n // 2 :]


def _result_status(name, raw):
    text = raw.lstrip()
    if not text:
        return None, "empty"
    first = text.splitlines()[0].strip()
    if name == "lean_check":
        if first.startswith("lean_check_status:"):
            status = first.split(":", 1)[1].strip().lower() or "unusable"
            if status in ("ok", "compile_error"):
                return True, status
            return False, status
        if text.startswith("compile: ok"):
            return True, "ok"
        if text.startswith("compile: failed"):
            return True, "compile_error"
        if text.startswith(
            ("Expected JSON arguments", "Use lean_check", "tool error:", "tool_status:")
        ):
            return False, "invalid_arguments"
        return None, "unknown"
    if name == "lean_search":
        if first.startswith("lean_search_status:"):
            status = first.split(":", 1)[1].strip().lower() or "failed"
            return (True, "ok") if status == "ok" else (False, status)
        if text.startswith("local matches for ") or text.startswith(
            "no local matches for "
        ):
            return True, "ok"
        if text.startswith(
            ("empty query", "Expected JSON arguments", "Use lean_check", "tool error:")
        ):
            return False, "failed"
        return None, "unknown"
    if name in ("python", "cpp"):
        if text.startswith("Offline Python policy:"):
            return False, "environment_limit"
        if text.startswith("tool_status: infrastructure_error"):
            return False, "infrastructure_error"
        if text.startswith("Invalid call."):
            return False, "invalid_arguments"
        if text.startswith("exit_code: 122\ncompile_error: true"):
            return False, "compile_error"
        if text.startswith("exit_code: 0"):
            return True, "ok"
        if text.startswith("exit_code:"):
            if text.splitlines()[1:2] and text.splitlines()[1].startswith(
                "timed_out: true"
            ):
                return False, "timeout"
            return False, "nonzero_exit"
    if text.startswith(
        (
            "Offline Python policy:",
            "Invalid call.",
            "Expected JSON arguments",
            "Use lean_check or local lean_search only",
            "tool error:",
            "tool_status:",
        )
    ):
        return False, "unusable"
    return None, "unknown"


def category(name, raw, failed):
    if not failed:
        return "ok"
    status = _result_status(name, raw)[1]
    if status == "compile_error":
        return "lean_feedback" if name == "lean_check" else "cpp_compile_error"
    if status in (
        "environment_limit",
        "timeout",
        "invalid_arguments",
        "infrastructure_error",
    ):
        return status
    if status == "nonzero_exit":
        if "ModuleNotFoundError:" in raw or "ImportError:" in raw:
            return "environment_limit"
        return "code_error"
    return "other_error"


def samples(d, k, end):
    rows = []
    path = d / "events.jsonl"
    if not path.exists():
        return []
    for line in path.read_text(encoding="utf8").splitlines():
        try:
            e = json.loads(line)
        except ValueError:
            continue
        if (
            e.get("event") == "response"
            and str(e.get("key", "")).startswith(k + "-")
            and e.get("time", 0) <= end
        ):
            if end - INTERVAL < e["time"] or any(
                end - INTERVAL < f.stat().st_mtime <= end
                for f in d.glob(e["key"] + "-*.result")
            ):
                rows.append(e)
    items = []
    for e in rows[-8:]:
        key = e["key"]
        try:
            r = json.loads((d / (key + ".json")).read_text(encoding="utf8"))
        except (OSError, ValueError):
            continue
        m = r.get("assistant_message") or {}
        if not isinstance(m, dict):
            m = {}
        thoughts = (
            m.get("reasoning_content")
            or m.get("reasoning")
            or r.get("thinking")
            or r.get("reasoning_content")
            or r.get("reasoning")
            or ""
        )
        if not isinstance(thoughts, str):
            thoughts = str(thoughts)
        visible = r.get("text")
        if not isinstance(visible, str) or not visible:
            content = m.get("content")
            if isinstance(content, str):
                visible = content
            elif isinstance(content, list):
                visible = "".join(
                    b.get("text", "")
                    for b in content
                    if isinstance(b, dict) and b.get("type") == "text"
                )
            else:
                visible = ""
        visible = visible or ""
        calls = []
        for i, c in enumerate(r.get("tool_calls") or []):
            s = json.dumps(c.get("input"), ensure_ascii=False, sort_keys=True)
            f = d / (key + "-" + str(i) + ".result")
            result = "pending"
            ok = None
            status = "pending"
            try:
                if f.exists() and f.stat().st_mtime <= end:
                    raw = f.read_text(encoding="utf8")
                    result = clip(raw, 950)
                    ok, status = _result_status(c.get("name"), raw)
            except OSError:
                pass
            calls.append(
                dict(
                    tool=c.get("name"),
                    input=clip(s, 800),
                    input_hash=hashlib.sha256(s.encode()).hexdigest()[:12],
                    result=result,
                    ok=ok,
                    status=status,
                )
            )
        items.append(
            dict(
                turn=int(str(key).split("-")[-1]),
                reasoning_excerpt=clip(str(thoughts), 3000),
                output_excerpt=clip(str(visible), 3000),
                tools=calls,
            )
        )
    return items


def validate(v, rows):
    """Compatibility for archived coach replies without per-turn assessments."""
    if isinstance(v, dict) and v.get("status") == "low-progress":
        return decide(v, rows)
    if not isinstance(v, dict):
        raise ValueError()
    if v.get("status") not in (
        "progress",
        "loop",
        "insufficient-evidence",
    ) or not isinstance(v.get("summary"), str):
        raise ValueError()
    ids = {r["turn"] for r in rows}
    turns = v.get("turns")
    if not isinstance(turns, list) or any(
        type(n) != int or n not in ids for n in turns
    ):
        raise ValueError()
    if v["status"] == "loop":
        if (
            len(set(turns)) < 3
            or not isinstance(v.get("hint"), str)
            or not v["hint"].strip()
        ):
            raise ValueError()
        hint = v["hint"].strip()
    else:
        hint = ""
    return {
        "status": v["status"],
        "summary": v["summary"],
        "turns": turns,
        "hint": hint,
    }


def _model_name(client):
    for attr in ("model_id", "model_ref", "model", "name"):
        value = getattr(client, attr, None)
        if isinstance(value, str) and value.strip():
            return value
    return "unknown"


class Monitor:
    def __init__(
        self,
        d,
        k,
        start,
        problem,
        client,
        reference=None,
        *,
        stats=None,
        call_lock=None,
        strict=False,
    ):
        self.strict = strict
        self.reference = reference
        self.d, self.k, self.start, self.problem, self.client = (
            d,
            k,
            start,
            problem,
            client,
        )
        self.stats = stats
        self.call_lock = call_lock or _lock_for_client(client)
        self.stop = threading.Event()
        self.queue = queue.Queue()
        self.history = []
        self.evidence_floor = 0
        self.observations = 0
        self.hints_queued = 0
        self.hints_injected = 0
        self.thread = None
        self._watch_done = threading.Event()

    def check(self, tick):
        if self.stop.is_set():
            return
        point = self.start + tick
        fresh = samples(self.d, self.k, point)
        # Allow slow solvers to accumulate evidence across clock ticks.
        combined = {
            r["turn"]: r
            for r in self.history + fresh
            if r["turn"] > self.evidence_floor
        }
        rows = sorted(combined.values(), key=lambda r: r["turn"])[-8:]
        self.history = rows
        body = dict(question=self.problem, checkpoint_seconds=tick, excerpts=rows)
        if self.reference is None:
            context = "Use only the question and recent solver activity. "
        else:
            context = "Read the supplied reference first and keep it confidential. "
            body["reference"] = self.reference
        data = dict(
            role=self.k,
            checkpoint_seconds=tick,
            examined=[r["turn"] for r in rows],
            with_reasoning=sum(bool(r["reasoning_excerpt"]) for r in rows),
            with_output=sum(bool(r["output_excerpt"]) for r in rows),
            tool_calls=sum(len(r.get("tools") or []) for r in rows),
            tool_failures=sum(
                1
                for r in rows
                for c in (r.get("tools") or [])
                if c.get("ok") is not True
            ),
        )
        started = time.monotonic()
        recorded = False
        stopped_before_call = False
        r = None
        try:
            with self.call_lock:
                if self.stop.is_set():
                    stopped_before_call = True
                else:
                    r = self.client.complete(
                        system=context + RULE,
                        messages=[
                            dict(
                                role="user",
                                content=json.dumps(body, ensure_ascii=False),
                            )
                        ],
                        tools=None,
                    )
                    seconds = time.monotonic() - started
            if not stopped_before_call:
                if self.stats is not None:
                    self.stats.record_call(
                        "coach",
                        _model_name(self.client),
                        r.get("usage"),
                        seconds,
                        protocol=getattr(self.client, "protocol", None),
                        ok=True,
                        response=r,
                    )
                    recorded = True
                data["usage"] = r.get("usage")
                if r.get("stop_reason") in ("length", "max_tokens"):
                    raise ValueError()
                raw = str(r.get("text") or "").strip()
                if raw.startswith("```"):
                    parts = raw.split("\n", 1)
                    raw = parts[1].rsplit("```", 1)[0] if len(parts) > 1 else raw
                verdict = json.loads(raw)
                if not isinstance(verdict, dict):
                    raise ValueError("Expected coach object")
                if verdict.get("status") == "low-progress":
                    data["assessments"] = verdict.get("assessments", [])
                if self.strict and verdict.get("status") == "loop":
                    data.update(
                        status="insufficient-evidence",
                        hint="",
                        suppressed_loop="missing-assessments",
                        turns=verdict.get("turns", []),
                    )
                else:
                    data.update(decide(verdict, rows))
                if self.strict and data["status"] == "progress" and data["turns"]:
                    self.evidence_floor = max(self.evidence_floor, max(data["turns"]))
                if data.get("reason") == "recent-progress":
                    self.evidence_floor = max(
                        self.evidence_floor,
                        max(
                            a["turn"]
                            for a in data["assessments"]
                            if a["gain"] == "substantial"
                        ),
                    )
                if data.get("suppressed_loop"):
                    data["cited_turns"] = verdict["turns"]
                if data["status"] == "loop" and not any(_effective(r) for r in fresh):
                    data.update(
                        status="insufficient-evidence",
                        hint="",
                        suppressed_loop="no-new-evidence",
                    )
        except Exception as exc:
            if self.stats is not None and not recorded and not stopped_before_call:
                self.stats.record_call(
                    "coach",
                    _model_name(self.client),
                    None,
                    time.monotonic() - started,
                    protocol=getattr(self.client, "protocol", None),
                    ok=False,
                    error=type(exc).__name__,
                )
            if stopped_before_call:
                data.update(status="insufficient-evidence", stopped=True, hint="")
            else:
                data.update(status="unavailable", error=type(exc).__name__)
        if self.stop.is_set() and data.get("status") == "loop":
            data["suppressed_loop"] = "stopped"
            data["status"] = "insufficient-evidence"
            data["hint"] = ""
        if stopped_before_call:
            data.update(status="insufficient-evidence", stopped=True, hint="")
        with (self.d / "loop_reviews.jsonl").open("a", encoding="utf8") as f:
            f.write(json.dumps(data, ensure_ascii=False) + "\n")
        self.observations += 1
        if self.stats is not None:
            self.stats.record_monitor_check(self.k, data)
        if data.get("status") == "loop" and not self.stop.is_set():
            self.evidence_floor = max(data["turns"])
            self.hints_queued += 1
            if self.stats is not None:
                self.stats.record_hint(self.k, "queued", data)
            self.queue.put(data)

    def watch(self):
        try:
            tick = (int(max(0, time.time() - self.start)) // INTERVAL + 1) * INTERVAL
            while not self.stop.is_set():
                if self.stop.wait(max(0, self.start + tick - time.time())):
                    return
                if self.stop.is_set():
                    return
                self.check(tick)
                tick += INTERVAL
        finally:
            self._watch_done.set()

    def launch(self):
        self.thread = threading.Thread(target=self.watch, daemon=True)
        self.thread.start()

    def close(self, timeout=None):
        self.stop.set()
        thread = self.thread
        if (
            thread is not None
            and thread.is_alive()
            and thread is not threading.current_thread()
        ):
            thread.join(timeout)
        return not (thread is not None and thread.is_alive())

    def inject(self, messages, turn, log):
        if self.stop.is_set():
            return
        if len(messages) <= 1:
            return
        path = self.d / (self.k + "-" + str(turn) + ".hint")
        if path.exists():
            return
        if not self.queue.empty():
            try:
                data = self.queue.get_nowait()
            except queue.Empty:
                return
            if (
                turn > max(data["turns"])
                and (self.d / f"{self.k}-{turn}.json").exists()
            ):
                log(event="stale_hint", turn=turn, turns=data["turns"])
                return
            hint = data["hint"]
            path.write_text(hint, encoding="utf8")
            log(
                event="coach_feedback",
                after=self.k + "-" + str(turn),
                source="checkpoint",
                checkpoint_seconds=data["checkpoint_seconds"],
                turns=data.get("turns"),
            )
        else:
            return
        self.hints_injected += 1
        if self.stats is not None:
            self.stats.record_hint(self.k, "injected")
        messages.append(dict(role="user", content="coach feedback:\n" + hint))
