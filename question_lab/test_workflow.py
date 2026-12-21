import io
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

import sync_openai
from qlab import adapters, core, workflow

ROOT = Path(__file__).resolve().parent
SAMPLE = core.read(ROOT / "examples/object.json")


class Workflow(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.w = Path(self.tmp.name)
        self.job = core.brief(["random_geometry"], "不限", "困难", subjects=["convex_geometry"])
        self.row = SAMPLE["draft"]

    def run_command(self, *args, ok=True):
        result = subprocess.run(
            [
                sys.executable,
                "-S",
                "-X",
                "utf8",
                str(ROOT / "agent.py"),
                *args,
                "--work",
                "job",
                "--config",
                str(ROOT / "configs/file.json"),
            ],
            cwd=self.w,
            capture_output=True,
        )
        self.assertEqual(result.returncode == 0, ok, result.stderr)

    def test_resume_and_isolation(self):
        d = self.w / "job"
        d.mkdir()
        self.job.update(workflow=dict(name="object", **workflow.WORKFLOWS["object"]), extract=False)
        core.save(d / "plan.json", dict(job=self.job, revisions=1))
        self.run_command("resume")
        core.save(d / "design.reply.json", [SAMPLE["design"]])
        self.run_command("resume")
        core.save(d / "critic-0.reply.json", [SAMPLE["critic"]])
        self.run_command("resume")
        core.save(d / "author-0.reply.json", [self.row])
        self.run_command("resume")
        req = core.read(d / "review-0.request.json")
        core.save(
            d / "review-0.reply.json",
            [dict(id=req["candidates"][0]["id"], verdict="ACCEPT", note="OK")],
        )
        self.run_command("resume")
        self.assertEqual(core.read(d / "batch/private/review.json")[0]["design"], SAMPLE["design"])
        self.assertEqual(
            set(core.read(d / "batch/public/questions.json")[0]), {"id", "title", "question"}
        )
        self.run_command("resume", ok=False)

    def test_shortcuts(self):
        for name, method in workflow.SHORTCUTS.items():
            job = core.brief(
                ["random_geometry"],
                "any",
                "hard",
                "excerpt",
                subjects=["convex_geometry", "real_analysis"],
                combine=True,
            )
            workflow.configure(job, name)
            self.assertTrue(job["design_first"])
            self.assertFalse(job["extract"])
            self.assertEqual(len(job["tasks"]), 1)
            if name != "cross":
                self.assertIn(core.CARDS[method][1], job["tasks"][0]["advice"])

    def test_literature(self):
        source = self.w / "source.txt"
        source.write_text("Source material", encoding="utf8")
        self.run_command("run", "--workflow", "literature", "--source", str(source))
        d = self.w / "job"
        req = core.read(d / "design.request.json")
        self.assertEqual(req["tasks"][0]["strategy"], "literature")
        self.assertEqual(req["source_data"], "Source material")
        self.assertEqual(len(list(d.glob("*.request.json"))), 1)

    def test_locked_design_goes_straight_to_author_and_survives_revision(self):
        axis = self.w / "axis.json"
        core.save(axis, {"action": SAMPLE["design"]["action"]})
        self.run_command("run", "--strategies", "random_geometry", "--axes", str(axis))
        d = self.w / "job"
        core.save(d / "design.reply.json", [SAMPLE["design"]])
        self.run_command("resume")
        core.save(d / "author-0.reply.json", [self.row])
        self.run_command("resume")
        candidate = core.read(d / "review-0.request.json")["candidates"][0]
        core.save(
            d / "review-0.reply.json",
            [dict(id=candidate["id"], verdict="REVISE", note="Clarify the boundary.")],
        )
        self.run_command("resume")
        self.assertEqual(
            core.read(d / "author-1.request.json")["tasks"][0]["design"], SAMPLE["design"]
        )
        self.assertEqual(
            {p.name for p in d.glob("*.request.json")},
            {
                "design.request.json",
                "author-0.request.json",
                "review-0.request.json",
                "author-1.request.json",
            },
        )

    def test_locked_axis(self):
        workflow.configure(self.job, "object", {"action": "specified action"})
        with self.assertRaises(ValueError):
            workflow.check_design(self.job, [SAMPLE["design"]])

    def test_custom_pack(self):
        subprocess.run(
            [
                sys.executable,
                "-S",
                str(ROOT / "agent.py"),
                "--pack",
                str(ROOT / "configs/extension.json"),
                "run",
                "--workflow",
                "inverse",
                "--subjects",
                "tomography",
                "--strategies",
                "ambiguity",
                "--work",
                "experiment",
                "--config",
                str(ROOT / "configs/file.json"),
            ],
            check=True,
            cwd=self.w,
            capture_output=True,
        )
        req = core.read(self.w / "experiment/design.request.json")
        self.assertEqual(req["workflow"]["name"], "inverse")
        self.assertEqual(req["tasks"][0]["subjects"][0]["id"], "tomography")

    def test_bad_design(self):
        workflow.configure(self.job, "object", {"action": SAMPLE["design"]["action"]})
        for value in ("not an array", []):
            with self.assertRaises(ValueError):
                workflow.check_design(self.job, [SAMPLE["design"] | {"observables": value}])

    def test_individual_revision(self):
        self.job["tasks"] *= 2
        second = dict(self.row, question="A second independent math question")
        amended = dict(second, question="A different revised mathematical question")

        def decision(row, verdict):
            return dict(id=core.identify(row["question"]), note="Review", verdict=verdict)

        core.save(self.w / "plan.json", dict(job=self.job, revisions=1))
        replies = [
            [self.row, second],
            [decision(self.row, "ACCEPT"), decision(second, "REVISE")],
            [amended],
            [decision(amended, "ACCEPT")],
        ]
        with patch.object(adapters, "call", side_effect=[(x, {}) for x in replies]):
            workflow.Run(self.w, {"default": {"type": "command"}}).execute()
        self.assertEqual(len(core.read(self.w / "author-1.request.json")["tasks"]), 1)
        self.assertEqual(
            core.read(self.w / "batch/public/questions.json")[1]["question"], amended["question"]
        )

    def test_no_fallback(self):
        core.save(self.w / "plan.json", dict(job=self.job, revisions=0))
        with (
            patch.object(adapters, "call", side_effect=OSError("offline")),
            self.assertRaises(OSError),
        ):
            workflow.Run(self.w, {"default": {"type": "command"}}).execute()
        self.assertFalse((self.w / "batch").exists())

    def test_reader(self):
        with self.assertRaises(ValueError):
            workflow.configure(self.job, "literature")
        item = dict(
            id="local",
            quote="bounded",
            objects=["domain"],
            definitions=[],
            operations=[],
            claims=[],
            dependencies=[],
            questions=[],
        )
        source = [dict(id="local", text="bounded domain")]
        workflow.check_reading(source, [item])
        with self.assertRaises(ValueError):
            workflow.check_reading(source, [dict(item, quote="invented")])

    def test_command(self):
        spec = {
            "type": "command",
            "argv": [
                sys.executable,
                "-X",
                "utf8",
                "-c",
                "import json,sys,os;assert 'QL_API_KEY' not in os.environ;print(json.dumps(json.load(sys.stdin)))",
            ],
        }
        with patch.dict(os.environ, {"QL_API_KEY": "example"}):
            self.assertEqual(adapters.call(spec, SAMPLE)[0], SAMPLE)

    def test_no_credential_forwarding(self):
        with patch.dict(
            os.environ,
            dict(
                QL_BASE_URL="https://a.example/v1",
                QL_API_KEY="unused",
                QL_MODEL="test",
                QL_AUTHOR_BASE_URL="https://b.example/v1",
            ),
            clear=True,
        ):
            self.assertNotIn("key_env", adapters.env_config()["author"])
            self.assertEqual(adapters.env_config()["designer"]["key_env"], "QL_API_KEY")
        for base in (
            "http://example.org",
            "https://user:password@example.org",
            "https://example.org/?secret",
        ):
            with self.assertRaises(ValueError):
                adapters.endpoint(base, "anthropic")

    def test_protocols(self):
        payloads = {
            "chat-completions": {
                "choices": [{"message": {"content": "[]", "reasoning_content": "omit"}}]
            },
            "responses": {
                "status": "completed",
                "output": [{"type": "message", "content": [{"type": "output_text", "text": "[]"}]}],
            },
            "anthropic": {
                "content": [{"type": "thinking", "text": "omit"}, {"type": "text", "text": "[]"}]
            },
        }
        for kind, payload in payloads.items():
            opener = MagicMock()
            payload["usage"] = {"input_tokens": 3, "other": "omit"}
            opener.open.return_value.__enter__.return_value = io.BytesIO(
                json.dumps(payload).encode()
            )
            spec = dict(
                type=kind, base_url="https://example.org/v1", model="demo", key_env="TEST_KEY"
            )
            with (
                patch.dict(os.environ, {"TEST_KEY": "dummy"}),
                patch.object(adapters.urllib.request, "build_opener", return_value=opener),
            ):
                self.assertEqual(adapters.call(spec, self.job), ([], {"input_tokens": 3}))
            req = opener.open.call_args.args[0]
            self.assertTrue(req.full_url.endswith(adapters.HTTP[kind]))
            self.assertNotIn(b"dummy", req.data)
            self.assertEqual(json.loads(req.data)["model"], "demo")

    def test_github_catalog(self):
        text = "1 manuscripts covering 1 result families\n**001. Family.** ([Lean](lean/docs/001.md))\n&emsp;[A](preprints/CAT(0)/paper.pdf)\nAbstract\n</td>"
        with patch.object(sync_openai, "ROUTES", {"graphs": [1]}):
            rows = sync_openai.parse(text, "a" * 40, "2026-01-01")
            self.assertIn("CAT%280%29", rows[0]["url"])
            self.assertIn("family_lean_index", rows[0])
            with self.assertRaises(ValueError):
                sync_openai.parse(
                    text.replace("1 manuscripts", "2 manuscripts"), "a" * 40, "2026-01-01"
                )
        some = self.w / "sample.json"
        core.save(some, rows)
        self.assertIn("oa-001-01", core.catalog([some]))
