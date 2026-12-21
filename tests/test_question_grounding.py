"""Keep mixed problem statements intact and reject answers to a different task."""
import json
import unittest
from unittest.mock import Mock

from test_review_checklist import report, review
import harness
from mathbench.parse import stmt_parts
from mathbench.prompt import problem_text


class GroundingTests(unittest.TestCase):
    def test_mixed_statement(self):
        code = '<pre class="stmt-code"><code>  1 &amp; 2</code></pre>'
        block = ('<div class="stmt-part"><div class="stmt-lbl">Question</div>'
                 '<div class="stmt-text">Start <div>here.</div></div>' + code +
                 '<div class="stmt-text">Next example</div>' + code +
                 '<div class="stmt-text">How many ways?</div></div>')
        parts = stmt_parts(block)
        self.assertEqual([x["kind"] for x in parts], ["text","code","text","code","text"])
        self.assertEqual(parts[1]["text"], "  1 & 2")
        self.assertEqual([x["label"] for x in parts], ["Question","","","",""])

    def test_repaired_bank(self):
        db = {x["id"]: x for x in harness.load_items()}
        for key, kinds in [("MB13-OWN-P036", ["text","code","text"]),
                           ("MB15-OWN-P099", ["text","code","text"]),
                           ("MB16-OWN-P367", ["text","code"])]:
            self.assertEqual([s["kind"] for s in db[key]["statement"]], kinds)
        self.assertIn("How many methods make me win?", problem_text(db["MB13-OWN-P036"]))

    def test_missing_or_fabricated_quote(self):
        problem = "How many methods make me win?"
        draft = "PROOF: Direct calculation.\\nFINAL ANSWER: 42"
        ids = review.targets(draft)
        for raw in [report(), report(problem="Find the shortest distance.")]:
            with self.assertRaises(ValueError):
                review.validate(raw, ids, draft, problem)
        row = json.loads(report(problem=problem))
        row["question_grounding"].update(status="MISMATCH", submission_target="distance")
        rec, verdict = review.validate(json.dumps(row), ids, draft, problem)
        self.assertEqual(rec["verdict"], "GAP")
        self.assertTrue(verdict.startswith("GAP"))

    def test_invalid_problem_stops_at_each_stage(self):
        for stage in ("input", "solver", "reviewer"):
            run = Mock(problem="Question 1 2 3", turns=0)
            run.item = {"statement": [{"kind": "code" if stage=="input" else "text", "text":"1 2 3"}]}
            run.ask.return_value = "INVALID_PROBLEM" if stage=="solver" else "draft"
            run._review.return_value = "INVALID_PROBLEM"
            result = harness.Run._solve_short(run, "task", None)
            self.assertEqual(result["stage"], stage)
            self.assertEqual(result["verdict"], "INVALID_PROBLEM")
            self.assertEqual(run.ask.call_count, int(stage!="input"))
            self.assertEqual(run._review.call_count, int(stage=="reviewer"))
