import json
import math
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import graphs
import hulls
import lines
from qlab import core as agent

ROOT = Path(__file__).resolve().parent


class Lines(unittest.TestCase):
    def test_classics(self):
        for n, ds, d in [(3, [3], 27), (4, [5], 2875), (5, [2, 4], 1280), (5, [3, 3], 1053)]:
            values = lines.make(n, ds)["values"]
            self.assertEqual(values, dict(dimension=0, plucker_degree=d))

    def test_genus(self):
        self.assertEqual(lines.make(4, [4])["values"]["sectional_arithmetic_genus"], 801)
        self.assertEqual(lines.make(5, [5])["values"]["sectional_arithmetic_genus"], 30626)

    def test_parameters(self):
        self.assertEqual(lines.make(6, [2, 3]), lines.make(6, [3, 2]))
        with self.assertRaises(ValueError):
            lines.make(3, [5])
        self.assertEqual(len(list(lines.generate(5, 2))), 4)


class Graphs(unittest.TestCase):
    def test_counts(self):
        for n, gs in graphs.levels(6):
            self.assertEqual(len(gs), graphs.TOTALS[n])
            # Every generated representative is connected and simple.
            for E in gs:
                self.assertEqual(len(E), len(set(E)))
                graphs.features(n, E)

    def test_path(self):
        classes, v = graphs.features(6, [(j, j + 1) for j in range(5)])
        self.assertIn("tree", classes)
        self.assertEqual([v[k] for k in ("a", "p", "d", "2g", "2r")], [3, 6, 5, 4, 6])

    def test_witnesses(self):
        questions = list(graphs.mine())
        self.assertGreaterEqual(len(questions), 5)
        for r in questions:
            m, count = r["answer"]
            self.assertEqual(count, len(r["witnesses"]))
            for w in r["witnesses"]:
                self.assertGreater(w["lhs"], w["rhs"])
                self.assertIn(r["graph_class"], graphs.features(m, w["edges"])[0])
        # Diameter > twice domination number first happens on P6.
        self.assertEqual(dict((r["id"], r["answer"]) for r in questions)["GC-all-d-LE-2g"], [6, 1])


class Hulls(unittest.TestCase):
    def test_derivative(self):
        poly = hulls.hull([(0, 0), (2, 0), (2, 1), (0, 1), (1, 0.5)])
        self.assertEqual(len(poly), 4)
        for q in (1, 2, 3):
            area, response = hulls.observe(poly, q)
            self.assertEqual(area, 2)
            self.assertEqual(response, 2 * q * q * (2**q + 1))

    def test_sloping_edges(self):
        poly = [(0, 0), (3, 1), (1, 4)]
        for q in (1, 2, 3):

            def f(t, q=q):
                return sum(
                    math.hypot((x - a) * math.exp(t), (y - b) * math.exp(-t)) ** q
                    for (x, y), (a, b) in zip(poly, poly[1:] + poly[:1], strict=False)
                )

            h = 0.0001
            self.assertAlmostEqual(
                hulls.observe(poly, q)[1], (f(h) + f(-h) - 2 * f(0)) / h**2, delta=0.0001
            )

    def test_pilot(self):
        for k in hulls.REGIONS:
            r = hulls.make(k, 6, 1, seed=100, trials=32)
            self.assertEqual(r, hulls.make(k, 6, 1, seed=100, trials=32))
            self.assertNotIn("answer", r)
            self.assertNotIn("question", r)


class Authoring(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.w = Path(self.tmp.name)
        path = ROOT / "examples" / "elementary"
        a = agent.read(path / "public/questions.json")
        strategies = ["elementary_game", "elementary_count", "construction"]
        self.rows = [
            dict(strategy=k, title=p["title"], question=p["question"], family=k,
                 verification="独立检查小规模实例", pitfall="检查边界条件", tags=[k])
            for p, k in zip(a, strategies, strict=True)
        ]
        self.job = agent.brief([r["strategy"] for r in self.rows], "初等", "高")
        self.reviews = [
            dict(id=p["id"], verdict=v, note="审题意见")
            for p, v in zip(a, ["ACCEPT", "REVISE", "REJECT"], strict=False)
        ]

    def test_matrix(self):
        fields = ["algebraic_topology", "linear"]
        methods = ["classification", "cell_complex"]
        job = agent.brief(methods, *agent.PROFILES["graduate-hard"], subjects=fields)
        self.assertEqual(
            [(t["subjects"][0]["id"], t["strategy"]) for t in job["tasks"]],
            [(s, k) for s in fields for k in methods],
        )
        self.assertIn("高难", job["difficulty"])
        merged = agent.brief(methods, "不限", "高", subjects=fields, combine=True)
        self.assertEqual(len(merged["tasks"]), 2)
        self.assertEqual([s["id"] for s in merged["tasks"][0]["subjects"]], fields)

    def test_subject_defaults(self):
        for name, x in agent.SUBJECTS.items():
            job = agent.brief([], "不限", "高", subjects=[name], material="材料")
            self.assertEqual([t["strategy"] for t in job["tasks"]], x["recommend"])
        self.assertEqual(self.job["tasks"][1]["subjects"][0]["id"], "combinatorics")
        self.assertEqual(self.job["tasks"][0]["subjects"][0]["id"], "games")

    def test_source_trace(self):
        job = agent.brief(
            ["literature"], "不限", "高", subjects=["logic"], refs=["ant-flt", "oa-ten"]
        )
        rows = [dict(self.rows[0], strategy="literature")]
        for bad in ["no reference", "[fake]", "[ant-flt] [wrong]"]:
            with self.assertRaises(ValueError):
                agent.validate(job, [dict(rows[0], verification=bad)])
        rows[0]["verification"] = "[ant-flt] 仅作流程示例"
        with self.assertRaises(ValueError):
            agent.validate(job, [dict(rows[0], title="[ant-flt]")])
        agent.export(job, rows, self.reviews[:1], self.w / "source", "a", "b")
        r = agent.read(self.w / "source/private/review.json")[0]
        self.assertEqual(r["references"], [agent.SOURCES["ant-flt"]])
        self.assertNotIn(
            "ant-flt", (self.w / "source/public/questions.json").read_text(encoding="utf8")
        )

    def test_profile_cli(self):
        subprocess.run(
            [
                sys.executable,
                "-S",
                str(ROOT / "agent.py"),
                "brief",
                "--work",
                "job",
                "--subjects",
                "algebraic_topology",
                "linear",
                "--combine",
                "--profile",
                "graduate-hard",
                "--strategies",
                "literature",
                "--refs",
                "ax-persistence",
            ],
            cwd=self.w,
            capture_output=True,
            check=True,
        )
        job = agent.read(self.w / "job/brief.json")
        self.assertEqual(job["level"], "研究生")
        self.assertEqual(len(job["tasks"][0]["subjects"]), 2)
        self.assertEqual(job["references"][0]["provider"], "arXiv")

    def test_require_source(self):
        for k in ("experimental", "transfer", "literature"):
            with self.assertRaises(ValueError):
                agent.brief([k], "any", "any")

    def test_rejects_invalid(self):
        for change in (
            dict(answer=2),
            dict(question=""),
            dict(strategy="x"),
            dict(question=self.rows[1]["question"]),
        ):
            with self.assertRaises(ValueError):
                agent.validate(self.job, [self.rows[0] | change] + self.rows[1:])
        with self.assertRaises(ValueError):
            agent.decisions(agent.review_job(self.job, self.rows), self.reviews[::-1])

    def test_all_strategies(self):
        for s in agent.CARDS:
            self.assertEqual(agent.brief([s], "any", "any", "材料")["tasks"][0]["strategy"], s)

    def test_manual(self):
        def invoke(stage, *args, ok=True):
            r = subprocess.run(
                [
                    sys.executable,
                    "-S",
                    "-X",
                    "utf8",
                    str(ROOT / "agent.py"),
                    stage,
                    "--work",
                    "job",
                    *args,
                ],
                cwd=self.w,
                capture_output=True,
            )
            self.assertEqual(r.returncode == 0, ok, r.stderr)

        invoke("brief", "--strategies", *[r["strategy"] for r in self.rows])
        work = self.w / "job"
        agent.save(work / "draft.json", self.rows)
        invoke("audit")
        agent.save(work / "decisions.json", self.reviews)
        args = ["--author", "a", "--reviewer", "b"]
        self.rows[0]["title"] += "改变"
        (work / "draft.json").write_text(json.dumps(self.rows), encoding="utf8")
        invoke("publish", *args, ok=False)
        self.rows[0]["title"] = self.rows[0]["title"][:-2]
        (work / "draft.json").write_text(json.dumps(self.rows), encoding="utf8")
        invoke("publish", *args)
        invoke("publish", *args, ok=False)

    def test_helpers_are_evidence_only(self):
        for name in ("lines", "graphs", "hulls"):
            subprocess.run(
                [sys.executable, "-S", str(ROOT / (name + ".py")), "--out", name],
                check=True,
                cwd=self.w,
                capture_output=True,
            )
            rows = agent.read(self.w / name / "evidence.json")
            self.assertTrue(rows and all("question" not in r for r in rows))

    def test_preview_certificates(self):
        from collections import Counter
        from itertools import combinations

        schedule = [sorted((i + j) % 21 for j in (0, 1, 4, 14, 16)) for i in range(21)]
        self.assertEqual(
            Counter(x for day in schedule for x in combinations(day, 2)),
            Counter(combinations(range(21), 2)),
        )
        for x in range(21):
            self.assertEqual(
                sorted(
                    min(b - a, 21 - b + a)
                    for a, b in combinations([i for i, row in enumerate(schedule) if x in row], 2)
                ),
                list(range(1, 11)),
            )
        # Exhaustive small board, no use of the proposed winning rule in the recursion.
        win = [False]
        for mask in range(1, 1 << 12):
            moves = []
            for j in range(1, 13):
                if mask >> (j - 1) & 1:
                    if j <= 2:
                        moves.append(mask ^ ((1 << j) - 1))
                    else:
                        moves.extend(
                            mask ^ (1 << (j - 1)) ^ (1 << (j - d - 1)) ^ (1 << (j - 2 * d - 1))
                            for d in range(1, (j + 1) // 2)
                            if d % 3
                        )
            win.append(any(not win[m] for m in moves))
            self.assertEqual(win[-1], (mask & 0b001001001001).bit_count() % 2)


if __name__ == "__main__":
    unittest.main()
