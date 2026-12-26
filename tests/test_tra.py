import contextlib
import io
import json
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import mb
from mathbench.report import build_report, load_run
from mathbench.store import index_by_id, load_items

LEAN = "MB16-T4S-P347"
SHORT = "MB13-OWN-P001"


class CloudRun(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.agent = self.root / "leader.md"
        self.agent.write_text("fixture", encoding="utf-8")
        self.run_dir = self.root / "runs" / "batch"
        self.calls = []
        self.histories = {}
        self.lose_reply = False
        self.quota = False
        self.pending = False
        self.file = "theorem wrong : True := by trivial"
        self.output = io.StringIO()

    def cli(self, *args):
        with patch.object(mb, "RUNS", self.run_dir.parent), \
                patch("mathbench.tra.subprocess.run", side_effect=self.tra), \
                contextlib.redirect_stdout(self.output), contextlib.redirect_stderr(self.output):
            return mb.main(list(args))

    def start(self, *args):
        return self.cli("run", "--channel", "tra", "--run-id", "batch", "--agent", str(self.agent), *args)

    def resume(self):
        return self.cli("run", "--channel", "tra", "--run-id", "batch", "--resume")

    def tra(self, argv, *, input, stdout, encoding):
        self.assertEqual(argv[0], "tra")
        self.assertEqual(argv[-2:], ["--format", "json"])
        cmd = "apply" if argv[1] == "apply" else " ".join(argv[1:3])
        self.calls.append(cmd)

        def flag(name):
            return argv[argv.index(name) + 1]

        def reply(data, code=0):
            return subprocess.CompletedProcess(argv, code, json.dumps(data))

        if cmd == "apply":
            self.assertEqual(Path(argv[2]), self.agent.resolve())
            return reply({"agent_id": "leader", "version": 7, "workspace_id": "ws",
                          "payers": [{"role": "agent", "model": "test/model"}]})
        if cmd == "auth status":
            return reply({"workspace_id": "ws"})
        if cmd == "sessions create":
            self.assertEqual(json.loads(flag("--agent")), {"id": "leader", "version": 7})
            self.assertEqual(json.loads(flag("--computers")), [{"networking": {"type": "blocked"}}])
            self.assertEqual(flag("--initial-event"), "-")
            sid = f"session-{len(self.histories)}"
            message, = json.loads(input)
            history = [
                dict(message, id="q", processed_at="2026-01-01T00:00:00Z"),
                {"type": "agent.message", "content": [{"type": "text", "text": "Draft"}]},
                {"type": "session.thread_status_idle"},
                {"type": "session.error", "error": {"retry_status": {"type": "retrying"}}},
            ]
            if self.quota:
                history.append({"type": "session.error", "error": {"retry_status": {"type": "terminal"}}})
            else:
                history.append({"type": "agent.message", "content": [{"type": "text", "text": "Passed!"}]})
            history.append({"type": "session.status_idle", "stop_reason": {"type": "end_turn"}})
            self.histories[sid] = history
            if self.lose_reply:
                return reply({"error": {"outcome": "uncertain"}, "known": {"session_id": sid}}, 1)
            return reply({"session_id": sid, "model": "test/model", "submission": {"status": "admitted"}})
        if cmd == "sessions retrieve":
            return reply({"id": flag("--session-id"), "status": "idle", "agent": {"model": {"id": "test/model"}},
                          "usage": {"input_tokens": 12, "output_tokens": 3}})
        if cmd == "sessions:events list":
            history = self.histories[flag("--session-id")]
            if self.pending:
                self.pending = False
                return reply([dict(history[0], processed_at=None)])
            return reply(history)
        if cmd == "files list":
            self.assertEqual(flag("--scope-id"), "session-0")
            self.assertEqual(flag("--path"), "/workspace")
            return reply({"computers": [{"files": [{"path": "/workspace/solution.lean", "file_id": "chosen"},
                                                   {"path": "/workspace/other.lean", "file_id": "other"}]}]})
        if cmd == "files download":
            self.assertEqual(flag("--file-id"), "chosen")
            Path(flag("--output")).write_text(self.file, encoding="utf-8")
            return reply({"file_id": "chosen"})
        self.fail(argv)

    def test_preview_matches_submission_and_only_the_grader_scores_it(self):
        args = ("--ids", SHORT, LEAN, "--parallel", "2")
        self.assertEqual(self.start(*args, "--dry-run"), 0)
        self.assertEqual(self.calls, [])
        self.assertFalse(self.run_dir.exists())
        preview = [json.loads(line) for line in self.output.getvalue().splitlines()]
        self.assertEqual(self.start(*args), 0, self.output.getvalue())
        self.assertEqual(self.calls[:3], ["apply", "sessions create", "sessions create"])
        items = index_by_id(load_items())
        for i, key in enumerate((SHORT, LEAN)):
            text = "\n\n".join(p["label"] + "\n" + p["text"] for p in items[key]["statement"])
            message = {"type": "user.message", "content": [{"type": "text", "text": text}]}
            self.assertEqual(preview[i], {"item_id": key, "initial_event": [message]})
            self.assertEqual(self.histories[f"session-{i}"][0], dict(message, id="q", processed_at="2026-01-01T00:00:00Z"))
        _, records = load_run(self.run_dir)
        self.assertEqual({r["item_id"]: r["proof_required"] for r in records}, {SHORT: True, LEAN: False})
        self.assertEqual([r["final_text"] for r in records], ["Passed!", "Passed!"])
        self.assertFalse((self.run_dir / "results.json").exists())
        self.assertEqual(self.cli("grade", "--run", "batch", "--ids", LEAN), 0)
        report = build_report(self.run_dir)
        self.assertEqual(report["summary"]["model"], "test/model")
        self.assertEqual(report["summary"]["output_tokens"], 6)
        self.assertEqual(next(r for r in report["rows"] if r["item_id"] == LEAN)["score"], 0)

    def test_initial_idle_waits_for_the_question_before_releasing_the_next_slot(self):
        self.pending = True
        with patch("mathbench.tra.time.sleep") as wait:
            self.assertEqual(self.start("--ids", SHORT, LEAN), 0, self.output.getvalue())
        wait.assert_called_once()
        self.assertEqual(self.calls[1:7], [
            "sessions create", "sessions retrieve", "sessions:events list",
            "sessions retrieve", "sessions:events list", "sessions create",
        ])

    def test_resume_after_lost_reply_reads_only_and_downloads_the_selected_file(self):
        self.lose_reply = True
        self.assertEqual(self.start("--ids", LEAN, "--response-path", "/workspace/solution.lean"), 1)
        self.assertEqual(self.resume(), 0, self.output.getvalue())
        self.assertEqual(self.resume(), 0)
        self.assertEqual(self.calls.count("apply"), 1)
        self.assertEqual(self.calls.count("sessions create"), 1)
        self.assertEqual(self.calls.count("files download"), 1)
        record, = load_run(self.run_dir)[1]
        self.assertEqual(record["answer"].strip(), self.file)
        self.assertEqual(self.cli("grade", "--run", "batch"), 0)
        self.assertEqual(build_report(self.run_dir)["rows"][0]["verdict"], "invalid-submission")

    def test_session_identity_checked_before_saving_or_collecting(self):
        folder = self.run_dir / "tra" / LEAN
        original = self.tra
        for i, invalid in enumerate(({"id": "different"}, {}, {"id": None})):
            def wrong_session(argv, **kwargs):
                result = original(argv, **kwargs)
                if argv[1:3] == ["sessions", "retrieve"]:
                    data = json.loads(result.stdout)
                    del data["id"]
                    result.stdout = json.dumps({**data, **invalid})
                return result

            with patch.object(self, "tra", wrong_session):
                code = self.resume() if i else self.start("--ids", LEAN, "--response-path", "/workspace/solution.lean")
            self.assertEqual(code, 1)
            self.assertIn("mismatched TRA Session ID", self.output.getvalue())
            self.assertFalse((folder / "session.json").exists())
            self.assertNotIn("sessions:events list", self.calls)
            self.assertNotIn("files download", self.calls)
            self.assertEqual(load_run(self.run_dir)[1], [])
            state = json.loads((folder / "state.json").read_text())
            self.assertEqual(state["session_id"], "session-0")
            self.assertEqual(state["status"], "collection_failed")

        self.assertEqual(self.resume(), 0, self.output.getvalue())
        self.assertEqual(self.calls.count("sessions create"), 1)
        self.assertEqual(self.calls.count("files download"), 1)
        self.assertEqual(load_run(self.run_dir)[1][0]["session_id"], "session-0")

    def test_terminal_error_followed_by_idle_keeps_evidence_and_stops_the_queue(self):
        self.quota = True
        self.assertEqual(self.start("--ids", LEAN, SHORT), 1)
        self.assertEqual(self.resume(), 1)
        self.assertEqual(self.calls.count("sessions create"), 1)
        self.assertEqual(load_run(self.run_dir)[1], [])
        folder = self.run_dir / "tra" / LEAN
        self.assertEqual(json.loads((folder / "events.json").read_text(encoding="utf-8")), self.histories["session-0"])
        self.assertEqual(json.loads((folder / "session.json").read_text())["usage"]["input_tokens"], 12)
