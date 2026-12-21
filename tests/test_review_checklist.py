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
