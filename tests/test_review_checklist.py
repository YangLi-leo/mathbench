"""Fixtures and regression tests for the reviewer protocol."""
import json
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts/proof"))
import review_checklist as review


def report(prompt=None, issue="", problem=None):
    keys = (json.loads(prompt.split("Required review targets: ")[-1].splitlines()[0])
            if prompt else review.targets("PROOF: Direct calculation.\nFINAL ANSWER: 42"))
    data = {k: [dict(claim=f"Check {k}", status="PASS", evidence="6 times 7 equals 42", issue="")]
            for k in keys}
    if prompt and "Original problem JSON: " in prompt:
        problem = json.loads(prompt.split("Original problem JSON: ", 1)[1].splitlines()[0])
    if problem:
        data["question_grounding"] = dict(original_quote=problem, target="product",
                                          submission_target="product", status="MATCH")
    for key in keys:
        if key.startswith("prior:"):
            draft = prompt.split("Submission", 1)[1].split(":\n", 1)[1]
            data[key][0]["claim"] = " ".join(draft.split())[:12]
    if issue:
        data["completeness" if "completeness" in data else "verification"][0].update(status="GAP", issue=issue)
    return json.dumps(data)


class ChecklistTests(unittest.TestCase):
    def test_coverage(self):
        draft = "PROOF:\nFirst.\n\nSecond.\nFINAL ANSWER: 42"
        ids = review.targets(draft)
        self.assertEqual(list(ids), ["P1", "P2", "computation", "completeness", "answer"])
        with self.assertRaises(ValueError):
            review.validate(report(), ids, draft)
        bp = dict(lemmas=[dict(id="A"), dict(id="B")], final="B")
        ids = review.targets(draft, bp)
        raw = json.loads(report(review.instructions(ids)))
        self.assertIn("final", raw)
        del raw["lemma:A"]
        with self.assertRaises(ValueError):
            review.validate(json.dumps(raw), ids, draft)

    def test_fail_closed(self):
        ids = review.targets("proof")
        for bad in ["ACCEPT", "GAP", "{}", '{"x":1,"x":2}', report().replace('"PASS"', '"UNSURE"')]:
            with self.assertRaises(ValueError):
                review.validate(bad, ids, "proof")
        for change in [dict(issue="unresolved"), dict(status="GAP"), dict(evidence="  "),
                       dict(claim=None), dict(extra="unexpected")]:
            data = json.loads(report())
            data["P1"][0].update(change)
            with self.assertRaises(ValueError):
                review.validate(json.dumps(data), ids, "proof")

    def test_substep_gap_and_private_evidence(self):
        data = json.loads(report())
        data["P1"].append(dict(status="GAP", evidence="private", claim="coverage", issue="missing case"))
        audit, message = review.validate(json.dumps(data), review.targets("proof"), "proof")
        self.assertEqual(audit["verdict"], "GAP")
        self.assertEqual(message, "GAP P1: missing case")

    def test_pending_gaps_require_each_repair_with_evidence(self):
        draft = "Use the uniform tail bound instead."
        old = json.loads(report())
        old["P1"] = [dict(claim="claim", status="GAP", evidence="counterexample", issue=i)
                     for i in ("fix the series", "justify cancellation")]
        issues = review.pending_gaps({"checks":old}, "check17")
        self.assertEqual(len(issues), 2)
        ids = {**review.targets(draft), **issues}
        checks = json.loads(report())
        with self.assertRaises(ValueError):
            review.validate(json.dumps(checks), ids, draft)
        for key in issues:
            checks[key] = [dict(claim="unrelated passage", evidence="checked", issue="", status="PASS")]
        with self.assertRaises(ValueError):
            review.validate(json.dumps(checks), ids, draft)
        for key in issues:
            checks[key][0]["claim"] = draft
        last = list(issues)[-1]
        checks[last][0].update(status="GAP", issue="cancellation still unjustified")
        record, verdict = review.validate(json.dumps(checks), ids, draft)
        self.assertTrue(verdict.startswith("GAP"))
        self.assertEqual(review.pending_gaps(record, "check18"), {last: issues[last]})

    def test_equivalent_delimiters_preserve_math(self):
        row = dict(original_quote=r"Find \(\lim x\) now.", target="limit",
                   submission_target="limit", status="MATCH")
        review.validate_grounding(row, r"Find $\lim x$ now.")
        self.assertEqual(review.normalize(r"\[x^2\]"), "$$x^2$$")
        with self.assertRaises(ValueError):
            review.validate_grounding(row, r"Find $\lim -x$ now.")

    def test_paragraph_citation(self):
        draft = "PROOF:\nFirst argument.\n\nSecond argument."
        self.assertEqual(review.locate("P2: Second argument.", draft), "P2")
        self.assertIsNone(review.locate("P1: Second argument.", draft))
        self.assertIsNone(review.locate("P2", draft))

    def test_syntax_only_repair(self):
        broken = r'{"claim":"\"quoted,\"" text with \int", "status":"GAP",}'
        obj, repairs = review.decode(broken)
        self.assertEqual(obj, {"claim":r'"quoted," text with \int', "status":"GAP"})
        self.assertEqual(len(repairs), 3)
        with self.assertRaises(ValueError):
            review.decode('{"status":"GAP","status":"PASS"}')

    def test_recover_gap_from_broken_envelope(self):
        row = dict(claim="term", evidence="divergence", status="GAP", issue="fix tail")
        raw = '{"P1":[' + json.dumps(row) + '], "P2": ???'
        audit, verdict = review.recover_rejections(raw, {"P1":"abc"}, "draft", None, "syntax")
        self.assertTrue(audit["incomplete"])
        self.assertEqual(audit["verdict"], "GAP")
        self.assertIn("fix tail", verdict)
        self.assertIsNone(review.recover_rejections("ACCEPT", {}, "", None, "syntax"))

    def test_patch_only_allowed_fields(self):
        raw = report(problem="Other question.")
        req = review.citation_request(raw, "proof", "What is six times seven?")
        with self.assertRaises(ValueError):
            review.patch_citations(raw, req, '{"question":"anything","status":"PASS"}')
        with self.assertRaises(ValueError):
            review.patch_citations(raw, req, '{"question":null}')
