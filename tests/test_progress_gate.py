import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts" / "proof"))
import unittest

import progress_gate as gate


class Base(unittest.TestCase):
    def rows(self):
        return [
            {
                "turn": 1,
                "output_excerpt": "attempt one",
                "reasoning_excerpt": "",
                "tools": [],
            },
            {
                "turn": 2,
                "output_excerpt": "attempt two",
                "reasoning_excerpt": "",
                "tools": [],
            },
            {
                "turn": 3,
                "output_excerpt": "attempt three",
                "reasoning_excerpt": "",
                "tools": [],
            },
        ]

    def v(
        self,
        status="low-progress",
        turns=(1, 2, 3),
        hint="Check the missing lemma.",
        **kw,
    ):
        d = {
            "status": status,
            "turns": list(turns),
            "summary": "Observed low progress.",
            "hint": hint,
        }
        d.update(kw)
        return d

    def assessments(self, turns=(1, 2, 3), gain="low"):
        return [{"turn": t, "gain": gain} for t in turns]


class Tests(Base):
    def test_rule_is_string(self):
        self.assertIsInstance(gate.RULE, str)
        self.assertIn("three", gate.RULE.lower())

    def test_qualified_low_progress_normalizes_to_loop(self):
        out = gate.decide(self.v(assessments=self.assessments()), self.rows())
        self.assertEqual(out["status"], "loop")
        self.assertEqual(out["turns"], [1, 2, 3])
        self.assertEqual(out["hint"], "Check the missing lemma.")
        self.assertEqual(out["assessments"], self.assessments())

    def test_tool_ok_counts_as_effective(self):
        rows = [
            {
                "turn": i,
                "output_excerpt": "",
                "reasoning_excerpt": "",
                "tools": [{"ok": True, "status": "ok"}],
            }
            for i in (1, 2, 3)
        ]
        out = gate.decide(self.v(assessments=self.assessments()), rows)
        self.assertEqual(out["status"], "loop")

    def test_pending_and_failed_alone_not_effective(self):
        rows = self.rows()
        for r in rows:
            r["output_excerpt"] = ""
            r["tools"] = [
                {"ok": False, "status": "failed"},
                {"ok": None, "status": "pending"},
            ]
        out = gate.decide(self.v(assessments=self.assessments()), rows)
        self.assertEqual(out["status"], "insufficient-evidence")
        self.assertEqual(out["hint"], "")
        self.assertEqual(out["suppressed_loop"], "tool-failure")

    def test_fewer_than_three_effective_turns(self):
        rows = self.rows()[:2]
        out = gate.decide(
            self.v(turns=(1, 2), assessments=self.assessments((1, 2))), rows
        )
        self.assertEqual(out["status"], "insufficient-evidence")
        self.assertEqual(out["suppressed_loop"], "insufficient-valid-turns")

    def test_missing_latest_effective_turn(self):
        rows = self.rows()
        rows.append(
            {
                "turn": 4,
                "output_excerpt": "new attempt",
                "reasoning_excerpt": "",
                "tools": [],
            }
        )
        out = gate.decide(self.v(assessments=self.assessments()), rows)
        self.assertEqual(out["status"], "insufficient-evidence")
        self.assertEqual(out["suppressed_loop"], "insufficient-valid-turns")

    def test_cherry_picking_rejected(self):
        rows = self.rows() + [
            {"turn": 4, "output_excerpt": "more", "reasoning_excerpt": "", "tools": []}
        ]
        out = gate.decide(
            self.v(turns=(1, 2, 4), assessments=self.assessments((1, 2, 4))), rows
        )
        self.assertEqual(out["status"], "insufficient-evidence")
        self.assertIn("suppressed_loop", out)

    def test_any_substantial_gain_resets(self):
        a = self.assessments()
        a[1]["gain"] = "substantial"
        out = gate.decide(self.v(assessments=a), self.rows())
        self.assertEqual(out["status"], "insufficient-evidence")
        self.assertEqual(out["hint"], "")
        self.assertEqual(out["suppressed_loop"], "recent-progress")

    def test_low_progress_requires_assessments(self):
        with self.assertRaises(ValueError):
            gate.decide(self.v(), self.rows())

    def test_assessment_coverage(self):
        with self.assertRaises(ValueError):
            gate.decide(self.v(assessments=self.assessments((1, 2))), self.rows())
        with self.assertRaises(ValueError):
            gate.decide(
                self.v(assessments=self.assessments() + [{"turn": 1, "gain": "low"}]),
                self.rows(),
            )

    def test_progress_never_hints(self):
        out = gate.decide(self.v("progress", hint="nope"), self.rows())
        self.assertEqual(out["status"], "progress")
        self.assertEqual(out["hint"], "")

    def test_insufficient_evidence_never_hints(self):
        out = gate.decide(self.v("insufficient-evidence", hint="nope"), self.rows())
        self.assertEqual(out["hint"], "")

    def test_legacy_loop_valid(self):
        out = gate.decide(self.v("loop"), self.rows())
        self.assertEqual(out["status"], "loop")
        self.assertEqual(out["hint"], "Check the missing lemma.")

    def test_legacy_loop_with_assessments_rejected(self):
        with self.assertRaises(ValueError):
            gate.decide(self.v("loop", assessments=self.assessments()), self.rows())

    def test_malformed_inputs(self):
        with self.assertRaises(ValueError):
            gate.decide(None, self.rows())
        with self.assertRaises(ValueError):
            gate.decide(self.v(), [])
        with self.assertRaises(ValueError):
            gate.decide(self.v(), [{"turn": 1}])
        with self.assertRaises(ValueError):
            gate.decide(self.v(turns=(1, 1, 2)), self.rows())
        with self.assertRaises(ValueError):
            gate.decide(self.v(turns=(3, 2, 1)), self.rows())
        with self.assertRaises(ValueError):
            gate.decide(self.v(status="weird"), self.rows())
        with self.assertRaises(ValueError):
            gate.decide(self.v(turns=(1, 2, 99)), self.rows())

    def test_citations_cover_distinct_consecutive_effective_turns(self):
        rows = self.rows()
        rows.insert(
            1,
            {
                "turn": 9,
                "output_excerpt": "",
                "reasoning_excerpt": "",
                "tools": [{"ok": False, "status": "failed"}],
            },
        )
        out = gate.decide(self.v(assessments=self.assessments()), rows)
        self.assertEqual(out["status"], "loop")

    def test_candidate_answer_never_triggers(self):
        rows = self.rows()
        rows[2]["output_excerpt"] = "Final answer: 42"
        out = gate.decide(self.v("progress"), rows)
        self.assertEqual(out["status"], "progress")


if __name__ == "__main__":
    unittest.main()
