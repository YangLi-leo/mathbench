"""Offline checks for statement import, blind authoring and design screening."""

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from qlab import adapters, benchmark, core, statements, workflow

ROOT = Path(__file__).parent
SAMPLE = core.read(ROOT / "examples/object.json")
TEX = rb"""A triangle has three sides. % private editorial note
\begin{theorem}[Title]\label{thm:total}
The angles of a Euclidean triangle sum to 180 degrees.
\end{theorem}
\begin{proof}
Private proof.
\end{proof}"""
RECORD = statements.extract(TEX, "private.tex", "thm:total", ["1-1"])
DRAFT = dict(
    SAMPLE["draft"],
    strategy="benchmark",
    title="Angles",
    question="Determine the sum of the interior angles of any Euclidean triangle in degrees. Prove your result.",
    family="triangle angle sum",
    verification="Check Euclidean assumption",
    pitfall="Not spherical",
    tags=["geometry"],
)


def vote(row, decision="ACCEPT", **kwargs):
    return dict(
        id=core.identify(row["question"]),
        verdict=decision,
        note="Check 180 degrees",
        checks={**dict.fromkeys(benchmark.CHECKS, True), **kwargs},
    )


class TestBench(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.work = Path(tmp.name)
        self.runner = workflow.Run(self.work, {"default": {"type": "command"}})

    def run_stages(self, replies):
        with patch.object(adapters, "call", side_effect=[(r, {}) for r in replies]):
            self.runner.execute()

    def test_exact_extraction(self):
        self.assertEqual(RECORD["lines"], [2, 4])
        self.assertEqual(RECORD["definitions"], ["A triangle has three sides."])
        self.assertNotIn("proof", RECORD["statement"])
        for bad in [
            TEX + TEX,
            TEX.replace(b"theorem", b"abstract"),
            TEX.replace(b"180", rb"\ref{answer}"),
            TEX.replace(b"180", rb"\input{file}"),
        ]:
            with self.assertRaises(ValueError):
                statements.extract(bad, "x.tex", "thm:total")
        with self.assertRaises(ValueError):
            statements.extract(TEX, "x.tex", "thm:total", ["1-2"])

    def test_source_integrity(self):
        for bad in [dict(summary="No theorem"), dict(RECORD, statement="Changed")]:
            with self.assertRaises(ValueError):
                benchmark.make_job([bad], "English", "prove")
        with self.assertRaises(ValueError):
            benchmark.make_job([RECORD, RECORD], "English", "prove")

    def test_paths(self):
        commit = "a" * 40
        card = dict(
            commit=commit, url=f"https://github.com/openai/math/blob/{commit}/preprints/A/paper.pdf"
        )
        self.assertTrue(
            statements.github_url(card, "build/paper.tex").endswith("/preprints/A/build/paper.tex")
        )
        for path in [
            "../file.tex",
            "/file.tex",
            r"a\b.tex",
            "%2e%2e/x.tex",
            "x.pdf",
            "https://example.org/y.tex",
        ]:
            with self.assertRaises(ValueError):
                statements.github_url(card, path)

    def test_mask(self):
        for value in [None, "", "absent", "a"]:
            with self.assertRaises(ValueError):
                benchmark.make_job([RECORD], "English", "recover", value)
        for word in [
            "180",
            "[hidden]",
            "thm:total",
            "private.tex",
            "https://example.org",
            "OpenAI",
        ]:
            with self.assertRaises(ValueError):
                benchmark.check_blind([dict(DRAFT, title=word)], [RECORD], "180")

    def test_review_gate(self):
        job = benchmark.make_job([RECORD], "English", "decide")
        audit = core.review_job(job, [DRAFT])
        for bad in [
            vote(DRAFT, quantifiers=False),
            vote(DRAFT, no_leak=1),
            dict(vote(DRAFT), checks={}),
        ]:
            with self.assertRaises(ValueError):
                core.decisions(audit, [bad])

    def test_recover_revision(self):
        job = benchmark.make_job([RECORD], "English", "recover", "180")
        core.save(
            self.work / "plan.json", dict(job=job, revisions=1, records=[RECORD], hidden="180")
        )
        amended = dict(DRAFT, question=DRAFT["question"] + " Include the obtuse case.")
        self.run_stages(
            [[DRAFT], [vote(DRAFT, "REVISE", hypotheses=False)], [amended], [vote(amended)]]
        )
        for name in [
            "author-0.request.json",
            "author-1.request.json",
            "batch/public/questions.json",
            "batch/public/questions.md",
        ]:
            content = (self.work / name).read_text(encoding="utf8")
            for private in ["180", "Private proof", "private.tex", "thm:total"]:
                self.assertNotIn(private, content)
        self.assertIn(
            "180", core.read(self.work / "review-1.request.json")["original"][0]["statement"]
        )
        private = core.read(self.work / "batch/private/review.json")[0]
        self.assertEqual(private["provenance"], RECORD)
        self.assertEqual(private["source_status"], "source_claim_unverified")

    def test_cli(self):
        (self.work / "paper.tex").write_bytes(TEX)

        def invoke(*args):
            subprocess.run(
                [sys.executable, "-X", "utf8", str(ROOT / "agent.py"), *args],
                cwd=self.work,
                capture_output=True,
                check=True,
            )

        invoke("import-tex", "--tex", "paper.tex", "--label", "thm:total", "--out", "record.json")
        invoke(
            "run",
            "--work",
            "draft",
            "--workflow",
            "benchmark",
            "--statement",
            "record.json",
            "--config",
            str(ROOT / "configs/file.json"),
        )
        req = core.read(self.work / "draft/author-0.request.json")
        self.assertEqual(req["mode"], "prove")
        self.assertNotIn("paper.tex", json.dumps(req))

    def test_split_revisions(self):
        second = statements.extract(
            TEX.replace(b"180 degrees", b"pi radians"), "radians.tex", "thm:total"
        )
        job = benchmark.make_job([RECORD, second], "English", "decide")
        core.save(
            self.work / "plan.json",
            dict(job=job, revisions=1, records=[RECORD, second], hidden=None),
        )
        other = dict(DRAFT, question="Check the corresponding radians statement.")
        self.run_stages(
            [[DRAFT, other], [vote(DRAFT, "REJECT"), vote(other, "REVISE")], [other], [vote(other)]]
        )
        original = core.read(self.work / "review-1.request.json")["original"]
        self.assertEqual([x["statement"] for x in original], [second["statement"]])
        private = core.read(self.work / "batch/private/review.json")
        self.assertEqual([x["provenance"] for x in private], [second])

    def object_plan(self, count=1, revisions=1):
        job = core.brief(["random_geometry"], "any", "hard")
        job["tasks"] = [dict(job["tasks"][0]) for _ in range(count)]
        workflow.configure(job, "object", {"action": SAMPLE["design"]["action"]})
        job.pop("design_first", None)  # Resume a legacy plan with design screening.
        core.save(self.work / "plan.json", dict(job=job, revisions=revisions))

    def test_deepen_only_pending(self):
        self.object_plan(count=2)
        design = SAMPLE["design"]
        other = dict(design, target="Compute the dimension distribution")
        revised = dict(other, target="Find a joint distribution")
        ok = SAMPLE["critic"]
        self.runner.agents["author"] = {"type": "file"}
        self.run_stages(
            [
                [design, other],
                [ok, dict(ok, id="D-2", verdict="DEEPEN")],
                [revised],
                [dict(ok, id="D-2")],
            ]
        )
        req = core.read(self.work / "design-1.request.json")
        self.assertEqual(len(req["tasks"]), 1)
        self.assertEqual(req["revision"][0]["previous"], other)
        tasks = core.read(self.work / "author-0.request.json")["tasks"]
        self.assertEqual([x["design"] for x in tasks], [design, revised])

    def test_screen_exhaustion(self):
        self.object_plan(revisions=0)
        self.run_stages([[SAMPLE["design"]], [dict(SAMPLE["critic"], verdict="REDESIGN")]])
        self.assertFalse((self.work / "author-0.request.json").exists())

    def test_lock_survives_redesign(self):
        self.object_plan()
        original = SAMPLE["design"]
        with self.assertRaisesRegex(ValueError, "locked axes"):
            self.run_stages(
                [
                    [original],
                    [dict(SAMPLE["critic"], verdict="REDESIGN")],
                    [dict(original, action="other")],
                ]
            )

    def test_reviewer_id(self):
        with self.assertRaisesRegex(ValueError, "Invalid design review"):
            workflow.check_critique([dict(id="D-2")], [SAMPLE["critic"]])
