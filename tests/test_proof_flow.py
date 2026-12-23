import copy
import json
import os
import sys
import tempfile
import threading
import time
import unittest
from test_review_checklist import report
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
PROOF_DIR = ROOT / "scripts" / "proof"
if str(PROOF_DIR) not in sys.path:
    sys.path.insert(0, str(PROOF_DIR))

import blueprint
import checkpoints
import harness
import runstats

FENCE = "```"

LEAN_ITEM = {
    "id": "MB14-MOCK-001",
    "type": "formal_proof",
    "statement": [
        {"label": "Theorem", "text": "theorem mock_theorem (n : Nat) : n = n := by\n  rfl", "kind": "code"}
    ],
}

SHORT_ITEM = {
    "id": "MB15-MOCK-002",
    "type": "short_answer",
    "statement": [{"label": "Question", "text": "Compute 6 * 7."}],
}


def make_blueprint(final="L2", reverse=False):
    lemmas = [
        {
            "id": "L1",
            "statement": "Auxiliary lemma one.",
            "proof": "Proof of lemma one.",
            "deps": [],
            "search_terms": ["L1.first", "L1.second", "L1.third"],
        },
        {
            "id": "L2",
            "statement": "Final goal.",
            "proof": "Proof of final goal using lemma one.",
            "deps": ["L1"],
            "search_terms": ["L2.first", "L2.second"],
        },
    ]
    if reverse:
        lemmas = list(reversed(lemmas))
    return {
        "protocol": blueprint.BLUEPRINT_PROTOCOL,
        "final": final,
        "lemmas": lemmas,
    }


def proof_response(bp=None, body="This is the complete natural-language proof."):
    bp = bp if bp is not None else make_blueprint()
    return f"PROOF:\n{body}\n\n{FENCE}json\n{json.dumps(bp, ensure_ascii=False, indent=2)}\n{FENCE}"


def api_response(text="", *, tool_calls=None, usage=None, reasoning=None, stop_reason="stop"):
    assistant = {"role": "assistant", "content": text}
    if reasoning is not None:
        assistant["reasoning_content"] = reasoning
        assistant["content"] = ""
    return {
        "text": text,
        "thinking": reasoning or "",
        "tool_calls": tool_calls or [],
        "stop_reason": stop_reason,
        "assistant_message": assistant,
        "usage": usage if usage is not None else {
            "input_tokens": 100,
            "output_tokens": 20,
            "cache_read_tokens": 10,
            "cache_write_tokens": 5,
        },
        "model": "mock-model",
    }


def approved(client, messages):
    return report(messages[-1]["content"])


def rejected(issue):
    return lambda client, messages: report(messages[-1]["content"], issue)


class FakeClient:
    def __init__(self, role, model, replies, *, protocol="anthropic", usage=None):
        self.role = role
        self.model_id = model
        self.model_ref = "custom/" + model
        self.protocol = protocol
        self.replies = list(replies)
        self.calls = []
        self.usage = usage
        self.timeout = None

    def complete(self, *, system, messages, tools):
        self.calls.append({
            "system": system,
            "messages": copy.deepcopy(messages),
            "tools": tools,
            "timeout": self.timeout,
        })
        if not self.replies:
            raise AssertionError(f"unexpected extra call to {self.role}: {messages[-1] if messages else ''}")
        reply = self.replies.pop(0)
        if callable(reply):
            reply = reply(self, messages)
        if isinstance(reply, str):
            reply = api_response(reply, usage=self.usage)
        elif isinstance(reply, dict) and "assistant_message" not in reply:
            reply = api_response(reply.get("text", ""), **{k: v for k, v in reply.items() if k != "text"})
        if self.usage is not None and "usage" not in reply:
            reply["usage"] = self.usage
        return reply

    def tool_result_messages(self, results):
        return [
            {"role": "tool", "tool_call_id": r["id"], "content": r["text"]}
            for r in results
        ]


class FakeWorker:
    def __init__(self):
        self.done = False

    def poll(self):
        return None

    def wait(self, timeout=None):
        self.done = True
        return 0


def make_run(tmp, *, solver_replies, referee_replies, coach_replies=None,
             formalizer_replies=None, problem="Mock problem statement.",
             reference=None, item=None, solver_usage=None):
    d = Path(tmp) / "run"
    d.mkdir(parents=True)
    solver = FakeClient("solver", "solver-model", solver_replies, usage=solver_usage)
    referee = FakeClient("reviewer", "reviewer-model", referee_replies)
    coach = FakeClient("coach", "coach-model", coach_replies or [])
    formalizer = FakeClient("formalizer", "formalizer-model", formalizer_replies or []) if formalizer_replies is not None else None
    run = harness.Run(d, problem, solver, coach, referee, FakeClient("checker", "check-model", [approved]))
    return run, solver, referee, coach, formalizer


def evaluate_mocked(run, task, reference, item=None, formalizer=None,
                    grade_side_effect=None, search_func=None):
    patches = [
        mock.patch.object(harness.subprocess, "Popen", return_value=FakeWorker()),
        mock.patch.object(harness, "load_common", return_value=[]),
        mock.patch.object(
            harness, "instruction_for",
            return_value="LEAN INSTRUCTION\n\nThe final theorem must commit to one side.",
        ),
    ]
    if item is None and formalizer is None:
        item = SHORT_ITEM
        formalizer = FakeClient("formalizer", "lean", ["mock Lean proof"] * 3)
        patches.append(mock.patch.object(harness.short_target, "load",
                                         return_value={"type": "ℕ", "predicate": "answer = 6 * 7"}))
        grade_side_effect = lambda *a, **k: dict(score=1, verdict="pass", checks={}, errors=[], notes=[])
    if grade_side_effect is not None:
        patches.append(mock.patch.object(harness.grade, "grade_lean", side_effect=grade_side_effect))
    if search_func is not None:
        patches.append(mock.patch.object(harness.leanenv, "lean_search", side_effect=search_func))
    from contextlib import ExitStack
    with ExitStack() as stack:
        for p in patches:
            stack.enter_context(p)
        return run.evaluate(task, reference, item=item, formalizer=formalizer)


class AnswerBindingTests(unittest.TestCase):
    def test_exact_goal_and_domains(self):
        row = {"type": "ℝ", "predicate": "answer = 2"}
        bound = harness.short_target.bind(SHORT_ITEM, row, "sqrt(4)/1")
        self.assertIn("Real.sqrt", harness.leanenv.header_for(bound))
        goal = harness.leanenv.theorem_decl(bound)
        for clause in ("0 ≤", "≠ 0", "MBTarget MBAnswer"):
            self.assertIn(clause, goal)

    def test_invalid_answer_cannot_redefine_goal(self):
        for expr in ("MBTarget", "by sorry", "4 # answer", "4.0", "f(4)", "6//2"):
            with self.assertRaises(ValueError):
                harness.short_target.bind(SHORT_ITEM, {"type": "ℕ"}, expr)

    def test_no_target_without_answer(self):
        with self.assertRaises(ValueError):
            harness.short_target.header({"type": "ℕ", "predicate": "True"})


class BlueprintTests(unittest.TestCase):
    def test_validate_and_topological_order(self):
        bp = blueprint.validate_blueprint(make_blueprint(reverse=True))
        self.assertEqual(bp["final"], "L2")
        self.assertEqual(blueprint.topological_order(bp), ["L1", "L2"])
        parsed = blueprint.parse_proof_submission(proof_response(make_blueprint(reverse=True)))
        self.assertEqual(parsed["errors"], [])
        self.assertIsNotNone(parsed["blueprint"])

    def test_validation_fields_nonempty_unique_cycles_and_coverage(self):
        bad = {
            "protocol": "wrong",
            "final": "MISSING",
            "lemmas": [
                {"id": "A", "statement": "", "proof": "p", "deps": ["B", "A"], "search_terms": []},
                {"id": "B", "statement": "s", "proof": "p", "deps": ["A"], "search_terms": ["x"]},
                {"id": "B", "statement": "s2", "proof": "p2", "deps": ["ZZ"], "search_terms": ["y"]},
                {"id": "C", "statement": "s3", "proof": "p3", "deps": [], "search_terms": ["z"], "extra": 1},
            ],
        }
        with self.assertRaises(blueprint.BlueprintError) as ctx:
            blueprint.validate_blueprint(bad)
        text = "\n".join(ctx.exception.errors)
        self.assertIn("protocol", text)
        self.assertIn("duplicate lemma id 'B'", text)
        self.assertIn("statement must be a nonempty string", text)
        self.assertIn("search_terms must be a nonempty list", text)
        self.assertIn("unknown lemma id 'ZZ'", text)
        self.assertIn("unexpected field 'extra'", text)
        self.assertIn("own id 'A'", text)
        self.assertIn("final lemma id 'MISSING' does not exist", text)

        cycle = make_blueprint()
        cycle["lemmas"][1]["deps"] = ["L1"]
        cycle["lemmas"][0]["deps"] = ["L2"]
        with self.assertRaises(blueprint.BlueprintError) as ctx:
            blueprint.validate_blueprint(cycle)
        self.assertIn("dependency cycle", str(ctx.exception))

        uncovered = make_blueprint()
        uncovered["lemmas"].append({
            "id": "L3", "statement": "extra", "proof": "extra proof",
            "deps": [], "search_terms": ["extra"],
        })
        with self.assertRaises(blueprint.BlueprintError) as ctx:
            blueprint.validate_blueprint(uncovered)
        self.assertIn("does not cover lemmas: L3", str(ctx.exception))

        dup_deps = make_blueprint()
        dup_deps["lemmas"][1]["deps"] = ["L1", "L1"]
        with self.assertRaises(blueprint.BlueprintError) as ctx:
            blueprint.validate_blueprint(dup_deps)
        self.assertIn("duplicate id 'L1'", str(ctx.exception))

    def test_proof_submission_format_gate(self):
        parsed = blueprint.parse_proof_submission("INCOMPLETE PROOF:\nmissing step")
        self.assertTrue(parsed["errors"])
        parsed = blueprint.parse_proof_submission("PROOF:\nOnly prose without blueprint")
        self.assertTrue(any("exactly one fenced json" in e for e in parsed["errors"]))
        parsed = blueprint.parse_proof_submission(f"PROOF:\n\nprose\n{FENCE}json\n{{bad\n{FENCE}")
        self.assertTrue(any("blueprint JSON is invalid" in e for e in parsed["errors"]))
        two = proof_response() + "\n" + FENCE + "json\n{}\n" + FENCE
        parsed = blueprint.parse_proof_submission(two)
        self.assertTrue(any("found 2" in e for e in parsed["errors"]))
        parsed = blueprint.parse_proof_submission(f"PROOF:\n{FENCE}json\n{json.dumps(make_blueprint())}\n{FENCE}")
        self.assertIn("PROOF body must be nonempty", "\n".join(parsed["errors"]))

    def test_bounded_search_dependency_order_dedupe_candidates(self):
        bp = blueprint.validate_blueprint(make_blueprint(reverse=True))
        calls = []

        def search(query):
            calls.append(query)
            return {
                "ok": True,
                "text": (
                    f"local matches for {query!r} (showing 10):\n"
                    f"  Mathlib/A.lean:1: theorem {query} : True\n"
                    f"  Mathlib/A.lean:2: theorem shared : True\n"
                    "  Mathlib/A.lean:3: line three\n"
                    "  Mathlib/A.lean:4: line four\n"
                    "  Mathlib/A.lean:5: line five\n"
                ),
            }

        index = blueprint.build_search_index(
            {"id": "ITEM"}, bp, search, version=1,
            max_queries_per_lemma=2, max_queries=3, max_candidates=10,
        )
        self.assertEqual(calls, ["L1.first", "L1.second", "L2.first"])
        self.assertEqual(index["order"], ["L1", "L2"])
        self.assertEqual(index["version"], 1)
        self.assertTrue(index["truncated"])
        self.assertTrue(index["candidates"])
        self.assertTrue(all(c["status"] == "candidate" for c in index["candidates"]))
        texts = [c["text"] for c in index["candidates"]]
        self.assertEqual(len(texts), len(set(texts)))
        self.assertNotIn("local matches for", "\n".join(texts))
        self.assertLessEqual(len([c for c in index["candidates"] if c["lemma"] == "L1"]), 8)
        formatted = blueprint.format_search_candidates(index, max_chars=260)
        self.assertIn("[candidate]", formatted)
        self.assertLessEqual(len(formatted), 330)

        duplicate_calls = []
        bp_dup = make_blueprint()
        bp_dup["lemmas"][0]["search_terms"] = ["same", "same2"]
        bp_dup["lemmas"][1]["search_terms"] = ["SAME", "unique"]
        idx2 = blueprint.build_search_index(
            {"id": "ITEM"}, blueprint.validate_blueprint(bp_dup),
            lambda q: (duplicate_calls.append(q) or {"ok": True, "text": "no local matches for x"}),
            max_queries_per_lemma=2,
        )
        self.assertEqual(duplicate_calls, ["same", "same2", "unique"])
        self.assertEqual(idx2["candidates"], [])

        failed = blueprint.supplemental_search(
            ["q1", "q2"],
            lambda q: {"ok": False, "text": "grep failed"} if q == "q1" else {"ok": True, "text": "candidate line"},
            max_queries=4,
        )
        self.assertFalse(failed["queries"][0]["ok"])
        self.assertEqual(len(failed["candidates"]), 1)
        self.assertEqual(failed["candidates"][0]["status"], "candidate")

    def test_structured_request_parsers_and_unknown_extraction(self):
        req = blueprint.parse_missing_lemma('MISSING_LEMMA: {"queries": ["Finset.sum_comm", "foo"], "reason": "need"}')
        self.assertTrue(req["matched"])
        self.assertIsNone(req["error"])
        self.assertEqual(req["queries"], ["Finset.sum_comm", "foo"])
        bad = blueprint.parse_missing_lemma("MISSING_LEMMA: not json")
        self.assertTrue(bad["matched"])
        self.assertTrue(bad["error"])
        gap = blueprint.parse_math_gap('MATH_GAP: {"node": "L2", "reason": "gap"}', ["L1", "L2"])
        self.assertTrue(gap["matched"])
        self.assertIsNone(gap["error"])
        self.assertEqual(gap["node"], "L2")
        bad_gap = blueprint.parse_math_gap('MATH_GAP: {"node": "NOPE", "reason": "gap"}', ["L1", "L2"])
        self.assertTrue(bad_gap["matched"])
        self.assertIn("not in the current blueprint", bad_gap["error"])

        result = {
            "errors": [
                {"message": "unknown identifier 'Nat.foo'", "extra": ["unknown constant \u0060Bar.baz\u0060"]},
                {"message": "type mismatch"},
            ],
            "notes": ["unknown namespace 'Baz.Qux'"],
        }
        queries = blueprint.extract_unknown_lemma_queries(result)
        self.assertEqual(queries, ["Nat.foo", "Bar.baz", "Baz.Qux"])


class StatsTests(unittest.TestCase):
    def test_normalize_usage_api_and_mcode_cache_conventions(self):
        openai = runstats.normalize_usage({
            "prompt_tokens": 100,
            "completion_tokens": 30,
            "prompt_tokens_details": {"cached_tokens": 40},
        }, protocol="chat-completions")
        self.assertEqual(openai["cache_accounting"], "included_in_input")
        self.assertEqual(openai["input_tokens"], 100)
        self.assertEqual(openai["cache_read_tokens"], 40)
        self.assertEqual(openai["uncached_input_tokens"], 60)
        self.assertEqual(openai["total_input_tokens"], 100)
        self.assertEqual(openai["total_tokens"], 130)

        anthropic = runstats.normalize_usage({
            "input_tokens": 100,
            "output_tokens": 30,
            "cache_read_input_tokens": 40,
            "cache_creation_input_tokens": 10,
        })
        self.assertEqual(anthropic["cache_accounting"], "separate_from_input")
        self.assertEqual(anthropic["uncached_input_tokens"], 100)
        self.assertEqual(anthropic["total_input_tokens"], 150)
        self.assertEqual(anthropic["total_tokens"], 180)

        api_mapped = runstats.normalize_usage({
            "input_tokens": 100, "output_tokens": 5,
            "cache_read_tokens": 20, "cache_write_tokens": 0,
        }, protocol="chat-completions")
        self.assertEqual(api_mapped["cache_accounting"], "included_in_input")
        self.assertEqual(api_mapped["uncached_input_tokens"], 80)
        self.assertEqual(api_mapped["total_input_tokens"], 100)

        mcode_nested = runstats.normalize_usage({
            "inputTokens": 50,
            "outputTokens": 8,
            "cache": {"hit_tokens": 30, "write_tokens": 4},
        })
        self.assertEqual(mcode_nested["input_tokens"], 50)
        self.assertEqual(mcode_nested["cache_read_tokens"], 30)
        self.assertEqual(mcode_nested["cache_write_tokens"], 4)
        self.assertEqual(mcode_nested["output_tokens"], 8)
        self.assertEqual(mcode_nested["cache_accounting"], "unspecified")

    def test_run_stats_per_role_model_tools_monitor_routes_and_failure(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "stats.json"
            stats = runstats.RunStats(path, "run-x", item_id="I", mode="no-reference",
                                      models={"solver": "m1", "coach": "m2"})
            stats.record_call("solver", "m1", {
                "input_tokens": 100, "output_tokens": 10, "cache_read_tokens": 20,
            }, 1.25, protocol="chat-completions")
            stats.record_call("coach", "m2", {
                "prompt_tokens": 50, "completion_tokens": 5,
                "prompt_tokens_details": {"cached_tokens": 10},
            }, 0.5, protocol="chat-completions")
            stats.record_tool("solver", "m1", "python", failed=True, seconds=0.2)
            stats.record_tool("solver", "m1", "python", failed=False, seconds=0.3)
            stats.record_tool("harness", None, "lean_search", failed=False, seconds=0.1)
            stats.record_monitor_check("draft1", {"status": "loop"})
            stats.record_hint("draft1", "queued")
            stats.record_hint("draft1", "injected")
            stats.record_grading({"score": 0}, 2.0)
            stats.record_grading({"score": 1}, 3.0)
            stats.record_route("validator", "solver", "blueprint-invalid")
            stats.set_turns(3)
            stats.finish("failed", verdict="INTERRUPTED", error="ValueError: bad")
            saved = json.loads(path.read_text(encoding="utf8"))
            self.assertEqual(saved["status"], "failed")
            self.assertEqual(saved["final_status"], "INTERRUPTED")
            self.assertIn("ValueError", saved["error"])
            self.assertEqual(saved["budget"]["turns_used"], 3)
            self.assertEqual(saved["roles"]["solver"]["calls"], 1)
            self.assertEqual(saved["roles"]["solver"]["tokens"]["input_tokens"], 100)
            self.assertEqual(saved["roles"]["solver"]["tokens"]["cache_read_tokens"], 20)
            self.assertEqual(saved["roles"]["solver"]["tokens"]["uncached_input_tokens"], 80)
            self.assertEqual(saved["models"]["m1"]["tokens"]["total_tokens"], 110)
            self.assertEqual(saved["models"]["m2"]["tokens"]["total_tokens"], 55)
            self.assertEqual(saved["by_role_model"]["coach|m2"]["calls"], 1)
            self.assertEqual(saved["tokens"]["cache_accounting"], ["included_in_input"])
            self.assertEqual(saved["tools"]["calls"], 3)
            self.assertTrue(saved["roles"]["harness"]["model"])
            self.assertEqual(saved["tools"]["failures"], 1)
            self.assertEqual(saved["monitor"]["observations"], 1)
            self.assertEqual(saved["monitor"]["loop_verdicts"], 1)
            self.assertEqual(saved["monitor"]["hints_queued"], 1)
            self.assertEqual(saved["monitor"]["hints_injected"], 1)
            self.assertEqual(saved["grading"], {
                "calls": 2, "seconds": 5.0, "pass": 1, "fail": 1, "unavailable": 0,
            })
            self.assertEqual(saved["routing"][0]["reason"], "blueprint-invalid")


class MonitorTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.d = Path(self.tmp.name)
        (self.d / "loop_reviews.jsonl").write_text("", encoding="utf8")

    def tearDown(self):
        self.tmp.cleanup()

    def add_turn(self, role, turn, event_time, text="visible output", reasoning=None,
                 tool=None, result_text=None, result_ok=True, pending=False):
        key = f"{role}-{turn}"
        event = {"event": "response", "key": key, "time": event_time, "usage": {}}
        with (self.d / "events.jsonl").open("a", encoding="utf8") as f:
            f.write(json.dumps(event) + "\n")
        tool_calls = []
        if tool:
            tool_calls.append({"id": f"call-{turn}", "name": tool, "input": {"code": "print(1)"}})
            if not pending:
                dest = self.d / f"{key}-0.result"
                dest.write_text(result_text if result_text is not None else "exit_code: 0\n1\n", encoding="utf8")
                now = time.time()
                os.utime(dest, (now, min(now, event_time)))
        r = api_response(text, tool_calls=tool_calls, reasoning=reasoning)
        (self.d / f"{key}.json").write_text(json.dumps(r), encoding="utf8")

    def test_samples_recent_eight_output_and_tools_without_reasoning(self):
        start = time.time()
        self.add_turn("draft1", 0, start - 100, text="too old")
        for turn in range(1, 11):
            self.add_turn(
                "draft1", turn, start + turn, text=f"visible answer {turn}",
                tool="python" if turn == 10 else None,
                result_text="exit_code: 0\n42\n" if turn == 10 else None,
            )
        rows = checkpoints.samples(self.d, "draft1", start + 600)
        self.assertEqual([r["turn"] for r in rows], list(range(3, 11)))
        self.assertTrue(all(r["reasoning_excerpt"] == "" for r in rows))
        self.assertIn("visible answer 10", rows[-1]["output_excerpt"])
        self.assertEqual(rows[-1]["tools"][0]["result"], "exit_code: 0\n42\n")
        self.assertTrue(rows[-1]["tools"][0]["ok"])

        self.add_turn("draft1", 11, start + 20, text="", reasoning="internal reasoning text")
        rows = checkpoints.samples(self.d, "draft1", start + 600)
        self.assertTrue(rows[-1]["reasoning_excerpt"].startswith("internal reasoning"))

    def test_validate_loop_needs_three_distinct_turns_and_hint(self):
        rows = [{"turn": 1}, {"turn": 2}, {"turn": 3}]
        with self.assertRaises(ValueError):
            checkpoints.validate({"status": "loop", "summary": "s", "turns": [1, 2], "hint": "h"}, rows)
        with self.assertRaises(ValueError):
            checkpoints.validate({"status": "loop", "summary": "s", "turns": [1, 2, 3], "hint": ""}, rows)
        with self.assertRaises(ValueError):
            checkpoints.validate({"status": "loop", "summary": "s", "turns": [1, 1, 2], "hint": "h"}, rows)
        ok = checkpoints.validate({"status": "loop", "summary": "s", "turns": [1, 2, 3], "hint": " try another route "}, rows)
        self.assertEqual(ok["hint"], "try another route")
        progress = checkpoints.validate({"status": "progress", "summary": "s", "turns": [1], "hint": "ignored"}, rows)
        self.assertEqual(progress["hint"], "")

    def test_monitor_first_turn_no_hint_same_conversation_and_stats(self):
        start = time.time()
        for turn in (1, 2, 3):
            self.add_turn("draft1", turn, start + turn, text=f"same failed route {turn}")
        verdict = {"status": "loop", "summary": "三次重复", "turns": [1, 2, 3], "hint": "Change route."}
        coach = FakeClient("coach", "coach-model", [json.dumps(verdict)])
        stats = runstats.RunStats(self.d / "stats.json", "run-m", models={"coach": "coach-model"})
        monitor = checkpoints.Monitor(self.d, "draft1", start, "Problem?", coach, None, stats=stats)
        self.assertEqual(checkpoints.INTERVAL, 600)
        monitor.check(600)
        self.assertEqual(monitor.hints_queued, 1)
        self.assertEqual(coach.calls[0]["messages"][0]["role"], "user")
        self.assertEqual(len(coach.calls[0]["messages"]), 1)
        body = json.loads(coach.calls[0]["messages"][0]["content"])
        self.assertNotIn("reference", body)
        self.assertEqual(body["excerpts"][0]["output_excerpt"], "same failed route 1")
        # First message turn: no hint may be injected.
        messages = [{"role": "user", "content": "initial"}]
        monitor.inject(messages, 3, lambda **kw: None)
        self.assertEqual(len(messages), 1)
        messages.append({"role": "assistant", "content": "working"})
        monitor.inject(messages, 4, lambda **kw: None)
        self.assertEqual(len(messages), 3)
        self.assertEqual(messages[-1]["role"], "user")
        self.assertTrue(messages[-1]["content"].startswith("coach feedback:\n"))
        self.assertIn("Change route.", messages[-1]["content"])
        self.assertEqual(monitor.hints_injected, 1)
        saved = json.loads((self.d / "stats.json").read_text(encoding="utf8"))
        self.assertEqual(saved["roles"]["coach"]["calls"], 1)
        self.assertEqual(saved["roles"]["coach"]["tokens"]["input_tokens"], 100)
        self.assertEqual(saved["monitor"]["observations"], 1)
        self.assertEqual(saved["monitor"]["hints_queued"], 1)
        self.assertEqual(saved["monitor"]["hints_injected"], 1)
        # The injected hint remains in the same conversation on later turns.
        monitor.inject(messages, 5, lambda **kw: None)
        self.assertEqual(len(messages), 3)
        self.assertTrue(any("coach feedback:" in str(m.get("content", "")) for m in messages))

    def test_invalid_loop_verdict_is_not_queued(self):
        start = time.time()
        for turn in (1, 2, 3):
            self.add_turn("draft1", turn, start + turn, text=f"turn {turn}")
        bad = {"status": "loop", "summary": "s", "turns": [1, 2], "hint": "hint"}
        coach = FakeClient("coach", "coach-model", [json.dumps(bad), json.dumps(bad)])
        monitor = checkpoints.Monitor(self.d, "draft1", start, "P", coach)
        monitor.check(600)
        self.assertTrue(monitor.queue.empty())
        self.assertEqual(monitor.observations, 1)
        line = json.loads((self.d / "loop_reviews.jsonl").read_text(encoding="utf8").splitlines()[0])
        self.assertEqual(line["status"], "unavailable")
        self.assertEqual(line["error"], "ValueError")

    def test_with_and_without_reference_monitor_boundaries(self):
        start = time.time()
        for turn in (1, 2, 3):
            self.add_turn("draft1", turn, start + turn, text=f"turn {turn}")
        verdict = json.dumps({"status": "progress", "summary": "s", "turns": [1], "hint": ""})
        with_ref = FakeClient("coach", "coach-model", [verdict])
        ref_mon = checkpoints.Monitor(self.d, "draft1", start, "P", with_ref, "SECRET_REF")
        ref_mon.check(600)
        body_ref = json.loads(with_ref.calls[0]["messages"][0]["content"])
        self.assertEqual(body_ref["reference"], "SECRET_REF")
        self.assertIn("confidential", with_ref.calls[0]["system"])
        no_ref = FakeClient("coach", "coach-model", [verdict])
        plain_mon = checkpoints.Monitor(self.d, "draft1", start, "P", no_ref, None)
        plain_mon.check(600)
        body_plain = json.loads(no_ref.calls[0]["messages"][0]["content"])
        self.assertNotIn("reference", body_plain)
        self.assertIn("Use only the question", no_ref.calls[0]["system"])

    def test_tool_failure_loops_are_suppressed_but_math_loops_hint(self):
        start = time.time()
        for turn in (1, 2, 3):
            self.add_turn(
                "draft1", turn, start + turn, text=f"tool repair attempt {turn}",
                tool="python", result_text="Offline Python policy: unavailable",
            )
        loop = {"status": "loop", "summary": "same error", "turns": [1, 2, 3], "hint": "hint"}
        coach = FakeClient("coach", "coach-model", [json.dumps(loop), json.dumps(loop)])
        monitor = checkpoints.Monitor(self.d, "draft1", start, "P", coach)
        monitor.check(600)
        self.assertTrue(monitor.queue.empty())
        row = json.loads((self.d / "loop_reviews.jsonl").read_text(encoding="utf8").splitlines()[0])
        self.assertEqual(row["status"], "insufficient-evidence")
        self.assertEqual(row["suppressed_loop"], "tool-failure")
        self.assertEqual(row["tool_failures"], 3)
        self.assertIn("tooling issues", coach.calls[0]["system"])

        # Same loop shape without failed tools is a real mathematical loop.
        start2 = time.time()
        for turn in (4, 5, 6):
            self.add_turn("draft2", turn, start2 + turn, text=f"same mathematical dead end {turn}")
        coach2 = FakeClient("coach", "coach-model", [json.dumps({"status": "loop", "summary": "s", "turns": [4, 5, 6], "hint": "Try induction."})])
        monitor2 = checkpoints.Monitor(self.d, "draft2", start2, "P", coach2)
        monitor2.check(600)
        self.assertEqual(monitor2.hints_queued, 1)


class HarnessFlowTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()

    def tearDown(self):
        self.tmp.cleanup()

    def test_bare_accept_requires_review_retry(self):
        run, solver, referee, _, _ = make_run(
            self.tmp.name, solver_replies=["PROOF: Multiplication.\nFINAL ANSWER: 42"],
            referee_replies=["ACCEPT", approved],
        )
        result = evaluate_mocked(run, "Compute it.", None, None, None)
        self.assertEqual(result["verdict"], "PASS")
        self.assertEqual(len(referee.calls), 2)
        self.assertEqual(len(solver.calls), 1)
        audit = json.loads((run.d / "check1.json").read_text(encoding="utf8"))
        self.assertEqual(audit["source"], "check1_retry.md")
        self.assertEqual(audit["checks"]["P1"][0]["status"], "PASS")

    def test_default_final_gap_revises(self):
        run, solver, reviewer, _, _ = make_run(
            self.tmp.name, problem="Compute six times seven.",
            solver_replies=["PROOF: First attempt.\nFINAL ANSWER: 41",
                            "PROOF: Corrected.\nFINAL ANSWER: 42"],
            referee_replies=[approved, approved])
        run.checker = FakeClient("checker", "separate", [rejected("recompute product"), approved])
        result = evaluate_mocked(run, "Compute six times seven.", "PRIVATE_REFERENCE")
        self.assertEqual((result["verdict"], result["draft"]), ("PASS", 2))
        self.assertIn("recompute product", solver.calls[1]["messages"][-1]["content"])
        self.assertEqual(len(reviewer.calls), 2)
        self.assertEqual(len(run.checker.calls), 2)

    def test_final_checker_gap_pauses_without_revision(self):
        run, solver, reviewer, _, _ = make_run(
            self.tmp.name, problem="Compute six times seven.",
            solver_replies=["PROOF: First attempt.\nFINAL ANSWER: 41",
                            "PROOF: Corrected.\nFINAL ANSWER: 42"],
            referee_replies=[approved, approved])
        run.pause_after_final = True
        run.checker = FakeClient("checker", "separate", [rejected("recompute product"), approved])
        result = evaluate_mocked(run, "Compute six times seven.", "PRIVATE_REFERENCE")
        self.assertEqual((result["verdict"], result["draft"]), ("GAP", 1))
        self.assertTrue(result["paused"])
        for agent in (solver, reviewer, run.checker):
            self.assertEqual(len(agent.calls), 1)
        self.assertNotIn("PRIVATE_REFERENCE", str(run.checker.calls))
        self.assertEqual(len(run.checker.calls[0]["messages"]), 1)
        rec = json.loads((run.d / result["report"]).read_bytes())
        self.assertEqual(rec["verdict"], "GAP")
        self.assertIn("recompute product", rec["pending_gaps"].values())
        self.assertIn("question_grounding", rec)
        self.assertIn("verification", rec["checks"])

    def test_citation_retry_preserves_review_and_does_not_send_reference(self):
        run, _, reviewer, _, _ = make_run(
            self.tmp.name, problem="What is six times seven?",
            solver_replies=["PROOF: Direct calculation.\nFINAL ANSWER: 42"],
            referee_replies=[report(problem="Wrong quote."), '{"question":"What is six times seven?"}'])
        result = evaluate_mocked(run, "What is six times seven?", "PRIVATE_REFERENCE")
        self.assertEqual(result["verdict"], "PASS")
        repair = reviewer.calls[1]["messages"][-1]["content"]
        self.assertIn("Repair citations only", repair)
        self.assertNotIn("PRIVATE_REFERENCE", repair)
        rec = json.loads((run.d / "check1.json").read_bytes())
        self.assertEqual(rec["source"], "check1.md")
        self.assertEqual(rec["citation_patch"], "check1_retry.md")

    def test_prior_objection_survives_unrelated_quote_failure(self):
        run, *_ = make_run(self.tmp.name, solver_replies=[],
                          referee_replies=[report(problem="Wrong quote.", issue="fix tail")])
        run.pending_gaps = {"prior:old":"justify convergence"}
        verdict = run._review(2, "audit", "PROOF: Direct calculation.\nFINAL ANSWER: 42")
        self.assertIn("fix tail", verdict)
        self.assertIn("prior:old", run.pending_gaps)
        self.assertIn("fix tail", run.pending_gaps.values())
        self.assertTrue(json.loads((run.d / "check2.json").read_bytes())["incomplete"])

    def test_bare_checker_accept_cannot_pass(self):
        run, *_ = make_run(self.tmp.name, solver_replies=["PROOF: Compute.\nFINAL ANSWER: 42"],
                           referee_replies=[approved])
        run.pause_after_final = True
        run.checker = FakeClient("checker", "separate", ["ACCEPT", "ACCEPT"])
        result = evaluate_mocked(run, "Compute.", None)
        self.assertEqual(result["verdict"], "REVIEW_INCOMPLETE")
        self.assertTrue(result["paused"])
        self.assertEqual(len(run.checker.calls), 1)
        self.assertTrue(json.loads((run.d / result["report"]).read_bytes())["incomplete"])

    def test_default_lean_final_gap_regrades(self):
        run, _, reviewer, _, formalizer = make_run(
            self.tmp.name, problem="Original theorem.",
            solver_replies=[proof_response(), proof_response(body="Corrected proof.")],
            referee_replies=[approved, approved],
            formalizer_replies=[FENCE+"lean\nfirst\n"+FENCE, FENCE+"lean\nsecond\n"+FENCE])
        run.checker = FakeClient("checker", "separate", [rejected("check assumptions"), approved])
        result = evaluate_mocked(run, "Original theorem.", None, item=LEAN_ITEM, formalizer=formalizer,
            grade_side_effect=lambda *a, **k: dict(score=1,verdict="pass",checks={},errors=[],notes=[]),
            search_func=lambda *a, **k: dict(ok=True,text="local"))
        self.assertEqual(result["verdict"], "PASS")
        self.assertEqual(len(formalizer.calls), 2)
        self.assertEqual(len(run.checker.calls), 2)

    def test_lean_checker_gap_pauses_after_one_formalization(self):
        run, _, reviewer, _, formalizer = make_run(
            self.tmp.name, problem="Original theorem.",
            solver_replies=[proof_response(), proof_response(body="Corrected proof.")],
            referee_replies=[approved, approved],
            formalizer_replies=[FENCE+"lean\nfirst\n"+FENCE, FENCE+"lean\nsecond\n"+FENCE])
        run.pause_after_final = True
        run.checker = FakeClient("checker", "separate", [rejected("check assumptions"), approved])
        result = evaluate_mocked(run, "Original theorem.", None, item=LEAN_ITEM, formalizer=formalizer,
            grade_side_effect=lambda *a, **k: dict(score=1,verdict="pass",checks={},errors=[],notes=[]),
            search_func=lambda *a, **k: dict(ok=True,text="local"))
        self.assertEqual(result["verdict"], "GAP")
        self.assertTrue(result["paused"])
        for agent in (reviewer, formalizer, run.checker):
            self.assertEqual(len(agent.calls), 1)
        self.assertIn("first", str(run.checker.calls[0]))
        audit = json.loads((run.d / "final1.json").read_bytes())
        self.assertIn("lean_sha256", audit)
        self.assertIn("alignment", audit["checks"])

    def test_independent_session_modes(self):
        for solver_mode in ("fresh", "continue"):
            for reviewer_mode in ("fresh", "continue"):
                with self.subTest(solver=solver_mode, reviewer=reviewer_mode), tempfile.TemporaryDirectory() as d:
                    run, solver, reviewer, *_ = make_run(d,
                        solver_replies=["PROOF: First attempt.\nFINAL ANSWER: 42",
                                        "PROOF: Second attempt.\nFINAL ANSWER: 42"],
                        referee_replies=[rejected("justify result"), approved])
                    run.solver_session, run.reviewer_session = solver_mode, reviewer_mode
                    evaluate_mocked(run, "Compute it.", None)
                    sm = solver.calls[1]["messages"]
                    rm = reviewer.calls[1]["messages"]
                    self.assertEqual(len(sm), 3 if solver_mode == "continue" else 1)
                    self.assertEqual(len(rm), 3 if reviewer_mode == "continue" else 1)
                    self.assertIn("First attempt.", str(sm))
                    self.assertIn("Compute it.", str(sm))
                    self.assertIn("justify result", sm[-1]["content"])
                    self.assertIn("prior:", rm[-1]["content"])
                    self.assertIn("Second attempt.", rm[-1]["content"])
                    self.assertEqual(len(run.checker.calls[0]["messages"]), 1)

    def test_solver_keeps_tools_across_revisions(self):
        call = {"id": "calc", "name": "python", "input": {"code": "print(42)"}}
        run, solver, *_ = make_run(
            self.tmp.name, solver_replies=[api_response(tool_calls=[call]), "Draft one", "Draft two"],
            referee_replies=[])
        with mock.patch.object(run, "tool", return_value="exit_code: 0\n42"), \
             mock.patch.object(harness, "Monitor"):
            run.ask("draft1", "Compute")
            run.ask("draft2", "Justify the calculation")
        history = solver.calls[-1]["messages"]
        self.assertEqual(history[:-2], solver.calls[1]["messages"])
        self.assertEqual(history[-3]["tool_call_id"], "calc")
        self.assertEqual(history[-2]["content"], "Draft one")
        self.assertEqual(history[-1]["content"], "Justify the calculation")

    def test_short_answer_accept_gap_and_failure_stats(self):
        run, solver, referee, coach, _ = make_run(
            self.tmp.name,
            solver_replies=[
                "PROOF:\nFirst try.\nFINAL ANSWER: 42",
                "PROOF:\nCorrected proof.\nFINAL ANSWER: 42",
            ],
            referee_replies=[rejected("justify the final line"), approved],
        )
        result = evaluate_mocked(run, "Compute it.", None, None, None)
        self.assertEqual(result, {"verdict": "PASS", "draft": 2, "turns": 6, "formalization": 1, "reviewed_version": 2})
        self.assertEqual(len(solver.calls), 2)
        self.assertEqual(len(referee.calls), 2)
        self.assertTrue(solver.calls[0]["messages"][0]["content"].startswith("Compute it."))
        self.assertEqual(len(solver.calls[0]["messages"]), 1)
        history = solver.calls[1]["messages"]
        self.assertEqual([m["role"] for m in history], ["user", "assistant", "user"])
        self.assertEqual(history[0], solver.calls[0]["messages"][0])
        self.assertIn("First try.", history[1]["content"])
        self.assertNotIn("First try.", history[2]["content"])
        self.assertEqual(len(referee.calls[1]["messages"]), 3)
        self.assertIn("GAP completeness: justify the final line", solver.calls[1]["messages"][-1]["content"])
        self.assertEqual(len(referee.calls[0]["messages"]), 1)
        self.assertFalse((run.d / "solution.md").exists())
        self.assertTrue((run.d / "draft1.md").exists() and (run.d / "check2.md").exists())
        stats = json.loads((run.d / "stats.json").read_text(encoding="utf8"))
        self.assertEqual(stats["final_status"], "PASS")
        self.assertEqual(stats["status"], "completed")
        self.assertEqual(stats["roles"]["solver"]["calls"], 2)
        self.assertEqual(stats["roles"]["reviewer"]["calls"], 2)
        self.assertGreater(stats["roles"]["solver"]["tokens"]["total_tokens"], 0)
        self.assertEqual([r["reason"] for r in stats["routing"]], ["GAP", "ACCEPT", "PASS", "PASS", "ACCEPT"])

        # Failure path still writes queryable stats.
        run2, solver2, referee2, coach2, _ = make_run(
            Path(self.tmp.name) / "second",
            solver_replies=["PROOF:\nok\nFINAL ANSWER:"],
            referee_replies=[approved],
        )
        with self.assertRaises(ValueError):
            evaluate_mocked(run2, "Compute it.", None, None, None)
        stats2 = json.loads((run2.d / "stats.json").read_text(encoding="utf8"))
        self.assertEqual(stats2["status"], "failed")
        self.assertEqual(stats2["final_status"], "INTERRUPTED")
        self.assertIn("ValueError", stats2["error"])
        self.assertTrue((run2.d / "jobs" / "done").exists())

    def test_lean_blueprint_gating_review_accept_search_and_pass(self):
        good = proof_response()
        bad_bp = make_blueprint()
        bad_bp["lemmas"][1]["deps"] = ["NOPE"]
        bad = proof_response(bad_bp)
        run, solver, referee, coach, formalizer = make_run(
            self.tmp.name,
            solver_replies=[bad, good],
            referee_replies=[approved],
            formalizer_replies=[FENCE + "lean\ntheorem mock_theorem (n : Nat) : n = n := by rfl\n" + FENCE],
            problem="Original Lean problem.",
            item=LEAN_ITEM,
            reference=None,
        )
        search_calls = []

        def fake_search(item, query, src="local"):
            search_calls.append((item["id"], query, src))
            return {"ok": True, "text": f"local matches for {query!r} (showing 2):\n  Mathlib/X.lean:1: theorem {query} : True\n"}

        def fake_grade(item, response, workdir, timeout=300):
            self.assertIs(item, LEAN_ITEM)
            self.assertIn("theorem mock_theorem", response)
            return {"kind": "lean", "score": 1, "verdict": "pass", "checks": {"no_sorry": True}, "errors": [], "notes": []}

        task = "Original Lean problem.\n\n" + blueprint.BLUEPRINT_INSTRUCTIONS
        result = evaluate_mocked(
            run, task, None, item=LEAN_ITEM, formalizer=formalizer,
            grade_side_effect=fake_grade, search_func=fake_search,
        )
        self.assertEqual(result["verdict"], "PASS")
        self.assertEqual(result["reviewed_version"], 1)
        self.assertEqual(result["draft"], 2)
        # Validator gated the malformed blueprint: reviewer only saw the second draft.
        self.assertEqual(len(solver.calls), 2)
        self.assertEqual(len(referee.calls), 1)
        self.assertEqual(len(formalizer.calls), 1)
        self.assertEqual(len(formalizer.calls[0]["messages"]), 1)
        self.assertIn("Blueprint/format validation errors", solver.calls[1]["messages"][-1]["content"])
        self.assertIn("unknown lemma id 'NOPE'", solver.calls[1]["messages"][-1]["content"])
        validation = json.loads((run.d / "validation1.json").read_text(encoding="utf8"))
        self.assertTrue(validation["errors"])
        # Versioned reviewed proof/graph saved only after strict ACCEPT.
        self.assertTrue((run.d / "reviewed" / "v1.proof.md").exists())
        self.assertTrue((run.d / "reviewed" / "v1.blueprint.json").exists())
        self.assertTrue((run.d / "accepted.md").exists())
        graph = json.loads((run.d / "reviewed" / "v1.blueprint.json").read_text(encoding="utf8"))
        self.assertEqual(graph["certification"], "natural-language-review-only")
        self.assertEqual(graph["natural_language_review"], "ACCEPT")
        # Local search follows dependency order with src=local and candidate marking.
        self.assertEqual(search_calls, [
            ("MB14-MOCK-001", "L1.first", "local"),
            ("MB14-MOCK-001", "L1.second", "local"),
            ("MB14-MOCK-001", "L2.first", "local"),
            ("MB14-MOCK-001", "L2.second", "local"),
        ])
        index = json.loads((run.d / "search_index_v1.json").read_text(encoding="utf8"))
        self.assertEqual(index["order"], ["L1", "L2"])
        self.assertTrue(all(c["status"] == "candidate" for c in index["candidates"]))
        formal_prompt = formalizer.calls[0]["messages"][0]["content"]
        self.assertIn("Original Lean problem.", formal_prompt)
        self.assertIn("This is the complete natural-language proof.", formal_prompt)
        self.assertIn("[candidate]", formal_prompt)
        self.assertIn(json.dumps("L1.first"), formal_prompt)
        self.assertIn(blueprint.BLUEPRINT_PROTOCOL, formal_prompt)
        self.assertIn("version: 1", formal_prompt)
        self.assertEqual(formal_prompt.count('"search_terms"'), 2)
        self.assertEqual(formal_prompt.count('"protocol"'), 1)
        referee_prompt = referee.calls[0]["messages"][0]["content"]
        self.assertIn(blueprint.BLUEPRINT_PROTOCOL, referee_prompt)
        self.assertIn("Candidate proof version: 1", referee_prompt)
        self.assertEqual(referee_prompt.count('"search_terms"'), 2)
        self.assertEqual(referee_prompt.count('"protocol"'), 1)
        self.assertEqual(formalizer.calls[0]["system"], harness.FORMAL)
        # Formalizer tool specs include local search/check; no reference anywhere.
        self.assertEqual({t["name"] for t in formalizer.calls[0]["tools"]}, {"lean_search", "lean_check"})
        stats = json.loads((run.d / "stats.json").read_text(encoding="utf8"))
        self.assertEqual(stats["final_status"], "PASS")
        self.assertEqual(stats["roles"]["solver"]["calls"], 2)
        self.assertEqual(stats["roles"]["reviewer"]["calls"], 1)
        self.assertEqual(stats["roles"]["formalizer"]["calls"], 1)
        self.assertEqual(stats["tools"]["by_role"]["harness"]["calls"], 4)
        self.assertEqual(stats["grading"]["pass"], 1)
        reasons = [r["reason"] for r in stats["routing"]]
        self.assertIn("blueprint-invalid", reasons)
        self.assertIn("ACCEPT", reasons)
        self.assertIn("PASS", reasons)

    def test_review_gap_reference_boundaries_and_strict_accept(self):
        with tempfile.TemporaryDirectory() as tmp2:
            run, solver, referee, coach, formalizer = make_run(
                tmp2,
                solver_replies=[proof_response(body="first draft"), proof_response(body="second draft")],
                referee_replies=[rejected("lemma L1 needs proof"), approved],
                formalizer_replies=[FENCE + "lean\nproof\n" + FENCE],
                problem="Original problem.",
                item=LEAN_ITEM,
                reference="SECRET_REFERENCE_CONTENT",
            )
            result = evaluate_mocked(
                run, "Original problem.", "SECRET_REFERENCE_CONTENT", item=LEAN_ITEM,
                formalizer=formalizer,
                grade_side_effect=lambda *a, **k: {"score": 1, "verdict": "pass", "checks": {}, "errors": [], "notes": []},
                search_func=lambda item, query, src="local": {"ok": True, "text": "no local matches for x"},
            )
            self.assertEqual(result["verdict"], "PASS")
            self.assertEqual(len(solver.calls), 2)
            self.assertEqual(len(referee.calls), 2)
            for call in solver.calls:
                self.assertNotIn("SECRET_REFERENCE_CONTENT", call["messages"][0]["content"])
            self.assertIn("SECRET_REFERENCE_CONTENT", referee.calls[0]["messages"][0]["content"])
            self.assertIn(blueprint.BLUEPRINT_PROTOCOL, referee.calls[0]["messages"][0]["content"])
            self.assertIn("Candidate proof version: 1", referee.calls[0]["messages"][0]["content"])
            self.assertEqual(referee.calls[0]["messages"][0]["content"].count('"search_terms"'), 2)
            self.assertIn("first draft", referee.calls[0]["messages"][0]["content"])
            self.assertIn("GAP completeness: lemma L1 needs proof", solver.calls[1]["messages"][-1]["content"])
            for call in formalizer.calls:
                content = call["messages"][0]["content"]
                self.assertNotIn("SECRET_REFERENCE_CONTENT", content)
                self.assertIn("second draft", content)
                self.assertIn("Original problem.", content)
            reviewed = (run.d / "reviewed" / "v1.proof.md").read_text(encoding="utf8")
            self.assertIn("second draft", reviewed)
            self.assertNotIn("first draft", reviewed)
            stats = json.loads((run.d / "stats.json").read_text(encoding="utf8"))
            self.assertEqual([r["reason"] for r in stats["routing"]][:2], ["GAP", "ACCEPT"])

        # Strict ACCEPT: "ACCEPT with caveat" is invalid and never saves a version.
        with tempfile.TemporaryDirectory() as tmp3:
            run2, solver2, referee2, coach2, formalizer2 = make_run(
                tmp3, solver_replies=[proof_response()], referee_replies=["ACCEPT with caveat", "ACCEPT with caveat"],
                formalizer_replies=[], problem="P", item=LEAN_ITEM, reference=None,
            )
            with self.assertRaises(ValueError):
                evaluate_mocked(run2, "P", None, item=LEAN_ITEM, formalizer=formalizer2,
                                grade_side_effect=lambda *a, **k: {"score": 1},
                                search_func=lambda item, query, src="local": {"ok": True, "text": "none"})
            self.assertFalse((run2.d / "reviewed").exists())

    def test_ordinary_compile_failure_returns_only_to_formalizer(self):
        run, solver, referee, coach, formalizer = make_run(
            self.tmp.name,
            solver_replies=[proof_response()],
            referee_replies=[approved],
            formalizer_replies=[FENCE + "lean\nbad\n" + FENCE, FENCE + "lean\ngood\n" + FENCE],
            problem="P", item=LEAN_ITEM, reference=None,
        )
        grades = [
            {"score": 0, "verdict": "fail", "checks": {"no_sorry": False},
             "errors": [{"line": 1, "message": "type mismatch", "extra": []}],
             "notes": ["type mismatch in proof"]},
            {"score": 1, "verdict": "pass", "checks": {"no_sorry": True}, "errors": [], "notes": []},
        ]
        searches = []
        result = evaluate_mocked(
            run, "P", None, item=LEAN_ITEM, formalizer=formalizer,
            grade_side_effect=lambda *a, **k: grades.pop(0),
            search_func=lambda item, query, src="local": (searches.append(query) or {"ok": True, "text": "no local matches for x"}),
        )
        self.assertEqual(result["verdict"], "PASS")
        self.assertEqual(result["formalization"], 2)
        self.assertEqual(len(solver.calls), 1)
        self.assertEqual(len(referee.calls), 1)
        self.assertEqual(len(formalizer.calls), 2)
        self.assertEqual(searches, ["L1.first", "L1.second", "L2.first", "L2.second"])
        second_prompt = formalizer.calls[1]["messages"][0]["content"]
        self.assertIn("Previous submission:", second_prompt)
        self.assertIn("Compiler feedback:", second_prompt)
        self.assertIn("type mismatch", second_prompt)
        stats = json.loads((run.d / "stats.json").read_text(encoding="utf8"))
        reasons = [r["reason"] for r in stats["routing"]]
        self.assertIn("compile-feedback", reasons)
        self.assertNotIn("MATH_GAP", reasons)
        self.assertNotIn("blueprint-invalid", reasons)
        self.assertEqual(stats["roles"]["solver"]["calls"], 1)
        self.assertEqual(stats["roles"]["formalizer"]["calls"], 2)
        self.assertEqual(stats["grading"]["calls"], 2)
        self.assertEqual(stats["tools"]["by_role"]["harness"]["calls"], 4)

    def test_missing_lemma_and_unknown_lemma_diagnostic_search(self):
        run, solver, referee, coach, formalizer = make_run(
            self.tmp.name,
            solver_replies=[proof_response()],
            referee_replies=[approved],
            formalizer_replies=[
                'MISSING_LEMMA: {"queries": ["Foo.bar"], "reason": "need declaration"}',
                FENCE + "lean\nunknown attempt\n" + FENCE,
                FENCE + "lean\ncorrected\n" + FENCE,
            ],
            problem="P", item=LEAN_ITEM, reference=None,
        )
        grades = [
            {"score": 0, "verdict": "fail", "checks": {},
             "errors": [{"line": 1, "message": "unknown identifier 'Baz.qux'", "extra": []}],
             "notes": []},
            {"score": 1, "verdict": "pass", "checks": {}, "errors": [], "notes": []},
        ]
        searches = []

        def fake_search(item, query, src="local"):
            searches.append(query)
            return {"ok": True, "text": f"local matches for {query!r}:\n  Mathlib/Y.lean:1: theorem {query} : True\n"}

        result = evaluate_mocked(
            run, "P", None, item=LEAN_ITEM, formalizer=formalizer,
            grade_side_effect=lambda *a, **k: grades.pop(0),
            search_func=fake_search,
        )
        self.assertEqual(result["verdict"], "PASS")
        self.assertEqual(searches, [
            "L1.first", "L1.second", "L2.first", "L2.second",
            "Foo.bar", "Baz.qux",
        ])
        self.assertEqual(len(solver.calls), 1)
        self.assertEqual(len(referee.calls), 1)
        self.assertEqual(len(formalizer.calls), 3)
        self.assertIn("Foo.bar", formalizer.calls[1]["messages"][0]["content"])
        self.assertIn("[candidate]", formalizer.calls[1]["messages"][0]["content"])
        self.assertIn("Baz.qux", formalizer.calls[2]["messages"][0]["content"])
        self.assertIn("unknown identifier", formalizer.calls[2]["messages"][0]["content"])
        self.assertTrue((run.d / "missing_lemma_v1_f1.json").exists())
        self.assertTrue((run.d / "supplemental_v1_f1.json").exists())
        self.assertTrue((run.d / "supplemental_v1_g1.json").exists())
        stats = json.loads((run.d / "stats.json").read_text(encoding="utf8"))
        reasons = [r["reason"] for r in stats["routing"]]
        self.assertIn("MISSING_LEMMA", reasons)
        self.assertIn("unknown-lemma-search", reasons)
        self.assertEqual(stats["tools"]["by_role"]["harness"]["calls"], 6)
        self.assertEqual(stats["roles"]["formalizer"]["calls"], 3)
        self.assertEqual(stats["roles"]["solver"]["calls"], 1)

    def test_math_gap_returns_to_solver_complete_revision_and_new_review(self):
        bp1 = make_blueprint()
        bp1["lemmas"][0]["search_terms"] = ["OLD_L1_TERM", "OLD_L1_SECOND"]
        bp1["lemmas"][1]["search_terms"] = ["OLD_L2_TERM"]
        bp2 = {
            "protocol": blueprint.BLUEPRINT_PROTOCOL,
            "final": "L3",
            "lemmas": [
                {"id": "L1", "statement": "fixed aux 1", "proof": "p1 new",
                 "deps": [], "search_terms": ["NEW_L1_TERM"]},
                {"id": "L2", "statement": "fixed aux 2", "proof": "p2 new",
                 "deps": ["L1"], "search_terms": ["NEW_L2_TERM"]},
                {"id": "L3", "statement": "goal", "proof": "p3 new",
                 "deps": ["L2"], "search_terms": ["NEW_L3_TERM"]},
            ],
        }
        run, solver, referee, coach, formalizer = make_run(
            self.tmp.name,
            solver_replies=[proof_response(bp1, "first reviewed proof"), proof_response(bp2, "revised complete proof")],
            referee_replies=[approved, approved],
            formalizer_replies=[
                'MATH_GAP: {"node": "L2", "reason": "L2 has a missing convergence argument"}',
                FENCE + "lean\nfinal proof\n" + FENCE,
            ],
            problem="P", item=LEAN_ITEM, reference=None,
        )
        searches = []

        def fake_search(item, query, src="local"):
            searches.append(query)
            return {"ok": True, "text": f"local matches for {query!r}:\n  candidate for {query}\n"}

        result = evaluate_mocked(
            run, "P", None, item=LEAN_ITEM, formalizer=formalizer,
            grade_side_effect=lambda *a, **k: {"score": 1, "verdict": "pass", "checks": {}, "errors": [], "notes": []},
            search_func=fake_search,
        )
        self.assertEqual(result["verdict"], "PASS")
        self.assertEqual(result["reviewed_version"], 2)
        self.assertEqual(len(solver.calls), 2)
        self.assertEqual(len(referee.calls), 2)
        self.assertEqual(len(formalizer.calls), 2)
        # Old graph searched then new graph searched in its own dependency order.
        self.assertEqual(searches, [
            "OLD_L1_TERM", "OLD_L1_SECOND", "OLD_L2_TERM",
            "NEW_L1_TERM", "NEW_L2_TERM", "NEW_L3_TERM",
        ])
        self.assertTrue((run.d / "reviewed" / "v1.proof.md").exists())
        self.assertTrue((run.d / "reviewed" / "v2.proof.md").exists())
        self.assertTrue((run.d / "search_index_v1.json").exists())
        self.assertTrue((run.d / "search_index_v2.json").exists())
        self.assertTrue((run.d / "math_gap_v1_f1.json").exists())
        self.assertIn("MATH_GAP on node 'L2'", solver.calls[1]["messages"][-1]["content"])
        self.assertIn("missing convergence argument", solver.calls[1]["messages"][-1]["content"])
        self.assertIn("OLD_L1_TERM", solver.calls[1]["messages"][-2]["content"])
        # The reviewer sees both versions and checks the latest one.
        self.assertEqual(len(referee.calls[1]["messages"]), 3)
        self.assertIn("revised complete proof", referee.calls[1]["messages"][-1]["content"])
        self.assertIn("NEW_L3_TERM", referee.calls[1]["messages"][-1]["content"])
        # Formalizer after re-review receives only version 2 graph, not the old graph as accepted.
        second_formal = formalizer.calls[1]["messages"][0]["content"]
        self.assertIn("version 2", second_formal)
        self.assertIn("NEW_L1_TERM", second_formal)
        self.assertNotIn("OLD_L1_TERM", second_formal)
        self.assertNotIn("first reviewed proof", second_formal)
        self.assertIn("revised complete proof", second_formal)
        stats = json.loads((run.d / "stats.json").read_text(encoding="utf8"))
        routes = [(r["from"], r["to"], r["reason"]) for r in stats["routing"]]
        self.assertIn(("formalizer", "solver", "MATH_GAP"), routes)
        self.assertEqual(routes.count(("reviewer", "formalizer", "ACCEPT")), 2)
        self.assertEqual(stats["final_status"], "PASS")
        self.assertEqual(stats["roles"]["solver"]["calls"], 2)
        self.assertEqual(stats["roles"]["reviewer"]["calls"], 2)

    def test_formalizer_proactive_tools_and_tool_failure_stats(self):
        run, solver, referee, coach, formalizer = make_run(
            self.tmp.name,
            solver_replies=[proof_response()],
            referee_replies=[approved],
            formalizer_replies=[
                {
                    "text": "",
                    "tool_calls": [
                        {"id": "t1", "name": "lean_search", "input": {"query": "Nat.add_comm", "src": "local"}},
                        {"id": "t2", "name": "lean_check", "input": {"text": "bad lean"}},
                        {"id": "t3", "name": "python", "input": {"code": "print(1)"}},
                    ],
                },
                FENCE + "lean\nfinal\n" + FENCE,
            ],
            problem="P", item=LEAN_ITEM, reference=None,
        )

        def fake_search(item, query, src="local"):
            if query == "Nat.add_comm":
                return {"ok": True, "text": "local matches for 'Nat.add_comm':\n  Nat.add_comm"}
            return {"ok": True, "text": "no local matches for x"}

        def fake_check(item, code, workdir, timeout=300):
            return {"ok": False, "raw": "compile: failed\n1 error", "text": ""}

        with mock.patch.object(harness.subprocess, "Popen", return_value=FakeWorker()), \
             mock.patch.object(harness, "load_common", return_value=[]), \
             mock.patch.object(harness, "instruction_for", return_value="LEAN"), \
             mock.patch.object(harness.leanenv, "lean_search", side_effect=fake_search), \
             mock.patch.object(harness.leanenv, "lean_check", side_effect=fake_check), \
             mock.patch.object(harness.grade, "grade_lean", return_value={
                 "score": 1, "verdict": "pass", "checks": {}, "errors": [], "notes": [],
             }):
            result = run.evaluate("P", None, item=LEAN_ITEM, formalizer=formalizer)
        self.assertEqual(result["verdict"], "PASS")
        self.assertEqual(len(formalizer.calls), 2)
        tool_msgs = formalizer.calls[1]["messages"]
        self.assertEqual(len(tool_msgs), 5)
        self.assertTrue(any("Nat.add_comm" in str(m) for m in tool_msgs))
        stats = json.loads((run.d / "stats.json").read_text(encoding="utf8"))
        form_tools = stats["roles"]["formalizer"]["tools"]
        self.assertEqual(form_tools["calls"], 3)
        self.assertEqual(form_tools["failures"], 2)
        self.assertEqual(form_tools["by_name"]["lean_search"]["calls"], 1)
        self.assertEqual(form_tools["by_name"]["lean_check"]["failures"], 1)
        self.assertEqual(form_tools["by_name"]["python"]["failures"], 1)

    def test_main_mcode_client_factory_and_no_reference_run_directory(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp) / "root"
            calls = []

            def factory(role, model):
                calls.append((role, model))
                if role == "solver":
                    return FakeClient(role, model, ["PROOF:\nComplete.\nFINAL ANSWER: 42"],
                                      protocol="chat-completions",
                                      usage={"prompt_tokens": 10, "completion_tokens": 4,
                                             "prompt_tokens_details": {"cached_tokens": 2}})
                if role in ("reviewer", "checker"):
                    return FakeClient(role, model, [approved])
                return FakeClient(role, model, [])

            with mock.patch.object(harness.leanenv, "available", return_value=(True, "ok")), \
                 mock.patch.object(harness, "ROOT", root), \
                 mock.patch.object(harness, "load_items", return_value=[SHORT_ITEM]), \
                 mock.patch.object(harness, "load_common", return_value=[]), \
                 mock.patch.object(harness, "instruction_for", return_value="Short instruction"), \
                 mock.patch.object(harness, "client", side_effect=factory), \
                 mock.patch.object(harness.subprocess, "Popen", return_value=FakeWorker()), \
                 mock.patch.object(sys, "argv", [
                     "harness.py", "MB15-MOCK-002", "run-main", "--no-reference",
                     "--model", "m-solver", "--coach", "m-coach", "--reviewer", "m-reviewer",
                 ]):
                harness.main()
            run_dir = root / "runs" / "proof" / "run-main"
            case = json.loads((run_dir / "case.json").read_text(encoding="utf8"))
            self.assertEqual(case["mode"], "no-reference")
            self.assertEqual(case["solver"], "m-solver")
            self.assertEqual(case["reviewer"], "m-reviewer")
            self.assertFalse((run_dir / "solution.md").exists())
            status = json.loads((run_dir / "status.json").read_text(encoding="utf8"))
            self.assertEqual(status["verdict"], "LEAN_TARGET_PENDING")
            stats = json.loads((run_dir / "stats.json").read_text(encoding="utf8"))
            self.assertEqual(stats["final_status"], "LEAN_TARGET_PENDING")
            self.assertIn("included_in_input", stats["tokens"]["cache_accounting"])
            self.assertEqual(stats["roles"]["solver"]["tokens"]["cache_read_tokens"], 2)
            self.assertEqual(stats["roles"]["solver"]["tokens"]["uncached_input_tokens"], 8)
            self.assertEqual(calls, [
                ("formalizer", "m-solver"),
                ("solver", "m-solver"),
                ("coach", "m-coach"),
                ("reviewer", "m-reviewer"),
                ("checker", "m-solver"),
            ])

    def test_malformed_control_requests_feedback_to_formalizer_without_resolve(self):
        run, solver, referee, coach, formalizer = make_run(
            self.tmp.name,
            solver_replies=[proof_response()],
            referee_replies=[approved],
            formalizer_replies=[
                'MISSING_LEMMA: {"queries": []}',
                'MATH_GAP: {"node": "NOPE", "reason": "x"}',
                FENCE + "lean\\nfinal\\n" + FENCE,
            ],
            problem="P", item=LEAN_ITEM, reference=None,
        )
        grade = mock.Mock(return_value={"score": 1, "verdict": "pass", "checks": {}, "errors": [], "notes": []})
        with mock.patch.object(harness.subprocess, "Popen", return_value=FakeWorker()), \
             mock.patch.object(harness, "load_common", return_value=[]), \
             mock.patch.object(harness, "instruction_for", return_value="LEAN"), \
             mock.patch.object(harness.leanenv, "lean_search", return_value={"ok": True, "text": "none"}), \
             mock.patch.object(harness.grade, "grade_lean", grade):
            result = run.evaluate("P", None, item=LEAN_ITEM, formalizer=formalizer)
        self.assertEqual(result["verdict"], "PASS")
        self.assertEqual(grade.call_count, 1)
        self.assertEqual(len(solver.calls), 1)
        self.assertEqual(len(referee.calls), 1)
        self.assertEqual(len(formalizer.calls), 3)
        self.assertIn("Invalid MISSING_LEMMA request", formalizer.calls[1]["messages"][0]["content"])
        self.assertIn("Invalid MATH_GAP request", formalizer.calls[2]["messages"][0]["content"])
        stats = json.loads((run.d / "stats.json").read_text(encoding="utf8"))
        reasons = [r["reason"] for r in stats["routing"]]
        self.assertNotIn("MISSING_LEMMA", reasons)
        self.assertNotIn("MATH_GAP", reasons)
        self.assertIn("PASS", reasons)

    def test_shared_turn_limit_across_phases(self):
        run, solver, referee, coach, formalizer = make_run(
            self.tmp.name,
            solver_replies=[proof_response()],
            referee_replies=[approved],
            formalizer_replies=[FENCE + "lean\\nfinal\\n" + FENCE],
            problem="P", item=LEAN_ITEM, reference=None,
        )
        run.max_turns = 2
        with self.assertRaises(TimeoutError):
            evaluate_mocked(
                run, "P", None, item=LEAN_ITEM, formalizer=formalizer,
                grade_side_effect=lambda *a, **k: {"score": 1},
                search_func=lambda item, query, src="local": {"ok": True, "text": "none"},
            )
        self.assertEqual(len(solver.calls), 1)
        self.assertEqual(len(referee.calls), 1)
        self.assertEqual(len(formalizer.calls), 0)
        stats = json.loads((run.d / "stats.json").read_text(encoding="utf8"))
        self.assertEqual(stats["status"], "failed")
        self.assertEqual(stats["final_status"], "INTERRUPTED")
        self.assertIn("TimeoutError", stats["error"])
        self.assertEqual(stats["budget"]["turns_used"], 2)

    def test_failure_in_model_call_still_writes_stats(self):
        run, solver, referee, coach, _ = make_run(
            self.tmp.name,
            solver_replies=[],
            referee_replies=[],
        )
        solver.complete = mock.Mock(side_effect=RuntimeError("network down"))
        with self.assertRaises(RuntimeError):
            evaluate_mocked(run, "Task", None, None, None)
        stats = json.loads((run.d / "stats.json").read_text(encoding="utf8"))
        self.assertEqual(stats["status"], "failed")
        self.assertEqual(stats["final_status"], "INTERRUPTED")
        self.assertEqual(stats["error"], "RuntimeError")
        self.assertNotIn("network down", (run.d / "stats.json").read_text(encoding="utf8"))
        self.assertEqual(stats["counts"]["model_call_errors"], 1)
        self.assertEqual(stats["roles"]["solver"]["errors"], 1)


class ReviewFixTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.d = Path(self.tmp.name)
        (self.d / "loop_reviews.jsonl").write_text("", encoding="utf8")

    def tearDown(self):
        self.tmp.cleanup()

    def add_tool_turn(self, role, turn, event_time, tool, result_text=None, pending=False, text=""):
        key = f"{role}-{turn}"
        with (self.d / "events.jsonl").open("a", encoding="utf8") as f:
            f.write(json.dumps({"event": "response", "key": key, "time": event_time, "usage": {}}) + "\n")
        call = {"id": f"call-{turn}", "name": tool, "input": {"text": "x", "query": "x"}}
        if not pending:
            dest = self.d / f"{key}-0.result"
            dest.write_text(result_text or "", encoding="utf8")
            now = time.time()
            os.utime(dest, (now, min(now, event_time)))
        r = api_response(text, tool_calls=[call])
        (self.d / f"{key}.json").write_text(json.dumps(r), encoding="utf8")

    def test_lean_compile_errors_are_valid_but_pending_and_infra_are_not(self):
        start = time.time()
        for turn in (1, 2, 3):
            self.add_tool_turn(
                "lean1", turn, start + turn, "lean_check",
                "lean_check_status: compile_error\nfile.lean:1:0: error: type mismatch\n",
            )
        rows = checkpoints.samples(self.d, "lean1", start + 600)
        self.assertTrue(all(r["tools"][0]["ok"] is True for r in rows))
        self.assertTrue(all(r["tools"][0]["status"] == "compile_error" for r in rows))
        loop = {"status": "loop", "summary": "s", "turns": [1, 2, 3], "hint": "Try a different tactic."}
        coach = FakeClient("coach", "coach-model", [json.dumps(loop)])
        monitor = checkpoints.Monitor(self.d, "lean1", start, "P", coach)
        monitor.check(600)
        self.assertEqual(monitor.hints_queued, 1)
        self.assertFalse(monitor.queue.empty())

        start2 = time.time()
        self.add_tool_turn("mix", 1, start2 + 1, "python", "exit_code: 0\n1\n")
        self.add_tool_turn("mix", 2, start2 + 2, "python", pending=True)
        self.add_tool_turn("mix", 3, start2 + 3, "python", pending=True)
        coach2 = FakeClient("coach", "coach-model", [json.dumps(loop)])
        monitor2 = checkpoints.Monitor(self.d, "mix", start2, "P", coach2)
        monitor2.check(600)
        self.assertTrue(monitor2.queue.empty())
        row = json.loads((self.d / "loop_reviews.jsonl").read_text(encoding="utf8").splitlines()[-1])
        self.assertEqual(row["suppressed_loop"], "insufficient-valid-turns")
        self.assertEqual(row["cited_turns"], [1, 2, 3])
        self.assertEqual(row["status"], "insufficient-evidence")

        start3 = time.time()
        for turn in (1, 2, 3):
            self.add_tool_turn("infra", turn, start3 + turn, "lean_check",
                                "lean_check_status: timeout\n")
        coach3 = FakeClient("coach", "coach-model", [json.dumps(loop)])
        monitor3 = checkpoints.Monitor(self.d, "infra", start3, "P", coach3)
        monitor3.check(600)
        self.assertTrue(monitor3.queue.empty())
        row3 = json.loads((self.d / "loop_reviews.jsonl").read_text(encoding="utf8").splitlines()[-1])
        self.assertEqual(row3["suppressed_loop"], "tool-failure")

    def test_harness_lean_tool_status_headers_and_raw_diagnostics(self):
        run, solver, referee, coach, _ = make_run(
            self.tmp.name, solver_replies=[], referee_replies=[],
        )
        with mock.patch.object(harness.leanenv, "lean_check", return_value={
            "ok": False, "exit_code": 1, "timed_out": False, "raw": "file.lean:1:0: error: bad tactic",
        }):
            body, failed = run.lean_tool({"name": "lean_check", "input": {"text": "x"}})
        self.assertTrue(failed)
        self.assertTrue(body.startswith("lean_check_status: compile_error\n"))
        self.assertIn("file.lean:1:0: error: bad tactic", body)
        with mock.patch.object(harness.leanenv, "lean_check", return_value={
            "ok": True, "exit_code": 0, "timed_out": False, "raw": "ok output",
        }):
            body, failed = run.lean_tool({"name": "lean_check", "input": {"text": "x"}})
        self.assertFalse(failed)
        self.assertTrue(body.startswith("lean_check_status: ok\n"))
        with mock.patch.object(harness.leanenv, "lean_check", return_value={
            "ok": False, "exit_code": -1, "timed_out": True, "raw": "",
        }):
            body, failed = run.lean_tool({"name": "lean_check", "input": {"text": "x"}})
        self.assertTrue(failed)
        self.assertTrue(body.startswith("lean_check_status: timeout\n"))
        with mock.patch.object(harness.leanenv, "lean_check", side_effect=RuntimeError("SECRET-ish detail")):
            body, failed = run.lean_tool({"name": "lean_check", "input": {"text": "x"}})
        self.assertTrue(failed)
        self.assertTrue(body.startswith("lean_check_status: infrastructure_error\n"))
        self.assertNotIn("SECRET-ish detail", body)
        body, failed = run.lean_tool({"name": "lean_check", "input": {}})
        self.assertTrue(failed)
        self.assertTrue(body.startswith("lean_check_status: invalid_arguments\n"))
        with mock.patch.object(harness.leanenv, "lean_search", return_value={
            "ok": True, "text": "local matches for 'x':\n  Mathlib/X.lean:1: theorem x",
        }), mock.patch.object(run, "remaining", return_value=10):
            body, failed = run.lean_tool({"name": "lean_search", "input": {"query": "x"}})
        self.assertFalse(failed)
        self.assertTrue(body.startswith("lean_search_status: ok\n"))
        self.assertIn("Mathlib/X.lean:1: theorem x", body)

    def test_shared_coach_client_no_overlap_and_close_drains_usage(self):
        class BlockingCoach(FakeClient):
            def __init__(self, replies):
                super().__init__("coach", "coach-model", replies)
                self.entered = threading.Event()
                self.release = threading.Event()
                self.guard = threading.Lock()
                self.active = 0
                self.max_active = 0

            def complete(self, *, system, messages, tools):
                with self.guard:
                    self.active += 1
                    self.max_active = max(self.max_active, self.active)
                try:
                    self.entered.set()
                    self.release.wait(5)
                    return super().complete(system=system, messages=messages, tools=tools)
                finally:
                    with self.guard:
                        self.active -= 1

        start = time.time()
        progress = json.dumps({"status": "progress", "summary": "s", "turns": [1], "hint": ""})
        for role in ("a", "b"):
            for turn in (1, 2, 3):
                with (self.d / "events.jsonl").open("a", encoding="utf8") as f:
                    f.write(json.dumps({"event": "response", "key": f"{role}-{turn}",
                                        "time": start + turn, "usage": {}}) + "\n")
                (self.d / f"{role}-{turn}.json").write_text(
                    json.dumps(api_response(f"visible {turn}")), encoding="utf8")
        coach = BlockingCoach([progress, progress])
        m1 = checkpoints.Monitor(self.d, "a", start, "P", coach)
        m2 = checkpoints.Monitor(self.d, "b", start, "P", coach)
        t1 = threading.Thread(target=m1.check, args=(600,))
        t2 = threading.Thread(target=m2.check, args=(600,))
        t1.start()
        self.assertTrue(coach.entered.wait(2))
        t2.start()
        time.sleep(0.1)
        self.assertEqual(coach.active, 1)
        self.assertEqual(len(coach.calls), 0)
        coach.release.set()
        t1.join(3)
        t2.join(3)
        self.assertEqual(coach.max_active, 1)
        self.assertEqual(len(coach.calls), 2)

        # Stopping a monitor waits for an in-flight coach call, records its usage,
        # and does not queue a hint from the stopped session.
        start2 = time.time()
        for turn in (1, 2, 3):
            with (self.d / "events.jsonl").open("a", encoding="utf8") as f:
                f.write(json.dumps({"event": "response", "key": f"c-{turn}",
                                    "time": start2 + turn, "usage": {}}) + "\n")
            (self.d / f"c-{turn}.json").write_text(
                json.dumps(api_response(f"visible {turn}")), encoding="utf8")
        loop = json.dumps({"status": "loop", "summary": "s", "turns": [1, 2, 3], "hint": "hint"})
        blocking = BlockingCoach([loop])
        stats = runstats.RunStats(self.d / "stats.json", "run-block", models={"coach": "coach-model"})
        m3 = checkpoints.Monitor(self.d, "c", start2, "P", blocking, stats=stats)
        worker = threading.Thread(target=m3.check, args=(600,))
        m3.thread = worker
        worker.start()
        self.assertTrue(blocking.entered.wait(2))
        closer = threading.Thread(target=m3.close)
        closer.start()
        time.sleep(0.1)
        self.assertTrue(closer.is_alive())
        blocking.release.set()
        closer.join(3)
        self.assertFalse(closer.is_alive())
        self.assertTrue(m3.queue.empty())
        saved = json.loads((self.d / "stats.json").read_text(encoding="utf8"))
        self.assertEqual(saved["roles"]["coach"]["calls"], 1)
        self.assertEqual(saved["roles"]["coach"]["tokens"]["input_tokens"], 100)
        self.assertEqual(saved["monitor"]["hints_queued"], 0)
        row = json.loads((self.d / "loop_reviews.jsonl").read_text(encoding="utf8").splitlines()[-1])
        self.assertEqual(row.get("suppressed_loop"), "stopped")

    def test_mcode_total_tokens_separate_accounting_and_git_grep_candidates(self):
        usage = runstats.normalize_usage({
            "inputTokens": 100, "cacheReadTokens": 20, "outputTokens": 10, "totalTokens": 130,
        })
        self.assertEqual(usage["cache_accounting"], "separate_from_input")
        self.assertEqual(usage["input_tokens"], 100)
        self.assertEqual(usage["cache_read_tokens"], 20)
        self.assertEqual(usage["uncached_input_tokens"], 100)
        self.assertEqual(usage["total_input_tokens"], 120)
        self.assertEqual(usage["total_tokens"], 130)

        fake_subprocess = mock.Mock()
        fake_subprocess.run.return_value = mock.Mock(
            stdout="Mathlib/Data/Nat/Basic.lean:12:theorem nat_add_comm : True\n",
            returncode=0,
        )
        with mock.patch.object(harness.leanenv, "subprocess", fake_subprocess):
            result = harness.leanenv.lean_search(LEAN_ITEM, "UNIQUE_GIT_GREP_TOKEN", src="local")
            self.assertTrue(result["ok"])
            self.assertIn("Mathlib/Data/Nat/Basic.lean:12:theorem nat_add_comm : True", result["text"])
            index = blueprint.supplemental_search(
                ["UNIQUE_GIT_GREP_TOKEN"],
                lambda q: harness.leanenv.lean_search(LEAN_ITEM, q, src="local"),
            )
            self.assertEqual(len(index["candidates"]), 1)
            cand = index["candidates"][0]
            self.assertEqual(cand["status"], "candidate")
            self.assertIn("Mathlib/Data/Nat/Basic.lean:12:theorem nat_add_comm : True", cand["text"])
            bp = blueprint.validate_blueprint({
                "protocol": blueprint.BLUEPRINT_PROTOCOL, "final": "L",
                "lemmas": [{"id": "L", "statement": "s", "proof": "p", "deps": [],
                            "search_terms": ["UNIQUE_GIT_GREP_TOKEN"]}],
            })
            prefetched = blueprint.build_search_index(
                LEAN_ITEM, bp,
                lambda q: harness.leanenv.lean_search(LEAN_ITEM, q, src="local"),
            )
            self.assertEqual(len(prefetched["candidates"]), 1)
            self.assertEqual(prefetched["candidates"][0]["status"], "candidate")


if __name__ == "__main__":
    unittest.main(verbosity=2)
