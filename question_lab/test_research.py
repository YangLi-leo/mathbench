import io
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

from examples.research_replay import CASES, replay
from qlab import checks, core, research, workflow


class ResearchTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)

    def run_case(self, name):
        with redirect_stdout(io.StringIO()):
            return replay(self.root, name)

    def test_default_design_author_review(self):
        for name, (subject, title, question, *_) in CASES.items():
            w = self.root / name
            w.mkdir()
            job = workflow.configure(
                core.brief([name], "a", "b", material="Bound 10.", subjects=[subject]), "direct"
            )
            core.save(w / "plan.json", dict(job=job, revisions=1))
            with redirect_stdout(io.StringIO()):
                run = workflow.Run(w, {})
                run.execute()
                self.assertEqual(
                    [p.name for p in w.glob("*.request.json")], ["design.request.json"]
                )
                design = dict(
                    structure=title,
                    target=question,
                    nontrivial="Calibration",
                    verification="Check independently",
                )
                core.save(w / "design.reply.json", [design])
                run.execute()
                self.assertEqual(
                    core.read(w / "author-0.request.json")["tasks"][0]["design"], design
                )
                core.save(
                    w / "author-0.reply.json",
                    [
                        dict(
                            strategy=name,
                            title=title,
                            question=question,
                            family=name,
                            verification="Inspect conditions",
                            pitfall="Degeneracy",
                            tags=[name],
                        )
                    ],
                )
                run.execute()
                core.save(
                    w / "review-0.reply.json",
                    [dict(id=core.identify(question), verdict="ACCEPT", note="OK")],
                )
                run.execute()
            self.assertEqual(len(list(w.glob("*.request.json"))), 3)
            self.assertNotIn("contract", core.read(w / "batch/private/review.json")[0])
            self.assertFalse((w / "batch/public/formats.json").exists())

    def test_compatibility_and_opt_in(self):
        self.assertTrue(set(CASES) <= workflow.SHORTCUTS.keys())
        for name in CASES:
            job = core.brief(["design"], "a", "b", material="Source")
            workflow.configure(job, name)
            self.assertEqual(job["workflow"]["name"], "strategy")
            self.assertFalse(job["extract"])
            self.assertIn(core.CARDS[name][1], job["tasks"][0]["advice"])
        job = workflow.configure(core.brief(["certificate"], "a", "b"), "direct", verifier="lp")
        self.assertEqual(job["workflow"]["name"], "certificate")
        self.assertEqual(list(job["workflow"]["verifiers"]), ["lp"])

    def test_locked_verifier(self):
        with self.assertRaises(ValueError):
            workflow.configure(core.brief(["design"], "a", "b"), "certificate", verifier="cover")
        job = workflow.configure(core.brief(["design"], "a", "b"), "certificate", verifier="lp")
        with self.assertRaises(ValueError):
            research.verify_specs(
                [{"id": "A"}],
                [
                    dict(
                        id="A",
                        scope="s",
                        negative_control="n",
                        params=dict(kind="external", protocol="external"),
                    )
                ],
                "certificate",
                job["workflow"]["verifiers"],
            )

    def test_all_paths(self):
        outcomes = dict(
            closed_form="NUMERIC_MATCH",
            improvement="IMPROVED",
            unknown_construction="CONSTRUCTION_VALID",
            certificate="CERTIFICATE_VALID",
            exact_value="REFERENCE_MATCH",
            proof="PENDING_REVIEW",
        )
        self.assertEqual(set(outcomes), set(research.KINDS))
        for mode, expected in outcomes.items():
            with self.subTest(mode=mode):
                record = self.run_case(mode)
                self.assertEqual(record["result"]["status"], expected)
                w = self.root / mode
                public = core.read(w / "batch/public/questions.json")[0]
                self.assertEqual(set(public), {"id", "title", "question"})
                private = core.read(w / "batch/private/review.json")[0]
                self.assertEqual(private["status"], "candidate")
                self.assertEqual(private["contract"], record["contract"])
                self.assertIn("checks", private)
                self.assertEqual(
                    core.read(w / "batch/public/formats.json")[0]["params"],
                    {k: v for k, v in CASES[mode][4].items() if k != "protocol"},
                )
                with self.assertRaises(FileExistsError):
                    research.assess(w / "batch", w / "answer.json", w / "archive/attempt-1.json")

    def test_hidden_values(self):
        record = self.run_case("closed_form")
        w = self.root / "closed_form"
        value = record["contract"]["references"][0]["value"]
        for f in [
            w / "crosschecker.request.json",
            w / "author-0.request.json",
            *(w / "batch/public").iterdir(),
        ]:
            self.assertNotIn(value, f.read_text(encoding="utf8"))
        self.assertIn(value, (w / "review-0.request.json").read_text(encoding="utf8"))
        audit = core.read(w / "review-0.request.json")
        votes = core.read(w / "review-0.reply.json")
        del votes[0]["checks"]["limits"]
        with self.assertRaises(ValueError):
            core.decisions(audit, votes)
        with self.assertRaises(ValueError):
            research.assess(w / "batch", w / "answer.json", w / "batch/public/out.json")

    def test_crosscheck(self):
        tasks = [dict(id="V-1", contract=dict(params=dict(kind="expression", digits=15)))]
        a = dict(id="V-1", method="series", value="1.0000000000000000000000", evidence="sum")
        for b in [
            dict(a),
            dict(a, method="other", value="2.0000000000000000000000"),
            dict(a, method="other", value="1.0"),
            dict(a, method="other", value="NaN"),
        ]:
            with self.assertRaises(ValueError):
                research.verify_values(tasks, [b], [a])

    def test_no_code_or_invalid_expressions(self):
        contract = self.run_case("closed_form")["contract"]
        for bad in [
            ["import", 2],
            True,
            ["/", 1, 0],
            ["ln", -1],
            ["exp", ["exp", 1000]],
            "0.693",
            0,
        ]:
            self.assertEqual(research.assess_answer(contract, bad)["status"], "FAILED")

    def test_improvements(self):
        record = self.run_case("improvement")
        contract = record["contract"]
        self.assertEqual(checks.assess(contract, [[0, 0], [1, 0]])["status"], "NO_IMPROVEMENT")
        with self.assertRaises(ValueError):
            checks.assess(contract, [[0, 0], [2, 1]])
        cover = dict(
            params=dict(kind="cover", universe=3, sets=[[0, 1], [1, 2], [2]]), baseline="3"
        )
        self.assertEqual(checks.assess(cover, [0, 1])["status"], "IMPROVED")
        for bad in [[0], [0, 0], [False, 1], [-1, 1]]:
            with self.assertRaises(ValueError):
                checks.assess(cover, bad)

    def test_baseline_provenance(self):
        with self.assertRaises(ValueError):
            workflow.configure(core.brief(["design"], "a", "b"), "improvement")
        job = workflow.configure(
            core.brief(["design"], "a", "b", material="Bound 10."),
            "improvement",
            verifier="packing",
        )
        row = dict(CASES["improvement"][3], quote="Bound 10.")
        with self.assertRaises(ValueError):
            research.check_design(job, row)
        research.check_design(job, dict(row, baseline="10"))
        with self.assertRaises(ValueError):
            research.check_design(job, dict(row, quote="Made up 1."))

    def test_nonexistence(self):
        record = self.run_case("unknown_construction")
        w = self.root / "unknown_construction"
        core.save(
            w / "negative.json",
            dict(id=record["id"], answer={"nonexistence_proof": "Unverified claim"}),
        )
        result = research.assess(w / "batch", w / "negative.json", w / "out.json")["result"]
        self.assertEqual(result["status"], "PENDING_REVIEW")
        self.assertEqual(result["route"], "proof")
        with self.assertRaises(ValueError):
            checks.assess(record["contract"], [CASES["unknown_construction"][5][0]] * 2)

    def test_certificate_counterexamples(self):
        p = CASES["certificate"][4]
        with self.assertRaises(ValueError):
            checks.assess(dict(params=p), [[[1, [0, 0]]], [[1, [0, 1]]]])
        cases = [
            (
                dict(kind="lp", A=[[1, 1], [2, 1]], b=[4, 5], c=[3, 2]),
                dict(x=[1, 3], y=[1, 1]),
                dict(x=[1, 2], y=[1, 1]),
            ),
            (
                dict(kind="homology", lower=[[1, 1, 0]], upper=[[1], [1], [0]]),
                dict(z=[0, 0, 1], phi=[0, 0, 1]),
                dict(z=[1, 1, 0], phi=[0, 0, 1]),
            ),
            (dict(kind="sos", coefficients=["1/4", -1, 1]), [["1/2", -1]], [[1, -1]]),
        ]
        for params, good, bad in cases:
            self.assertEqual(
                checks.assess(dict(params=params), good)["status"], "CERTIFICATE_VALID"
            )
            with self.assertRaises(ValueError):
                checks.assess(dict(params=params), bad)
        with self.assertRaises(ValueError):
            checks.validate(dict(kind="homology", lower=[[1]], upper=[[1]]))
