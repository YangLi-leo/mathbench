"""Integration coverage for progress gates, real offline jobs and telemetry."""

import json
import os
import sys
import tempfile
import time
import unittest
from test_review_checklist import report
from pathlib import Path
from unittest.mock import Mock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts" / "proof"))
import checkpoints as cp
import harness
from math_worker import denial, run_job
from runstats import RunStats


class Tools(unittest.TestCase):
    def setUp(self):
        td = tempfile.TemporaryDirectory()
        self.addCleanup(td.cleanup)
        self.d = Path(td.name)

    def job(self, code=None, lang="python", role="solver", **kw):
        return run_job(self.d, dict(code=code, lang=lang, role=role, **kw))

    def test_identifiers_and_limits(self):
        self.assertFalse(denial("vars=[]; vars.append(3)"))
        self.assertFalse(denial("dir=-1; input=[1,2]; print(input[dir])"))
        self.assertTrue(denial("fn=vars; fn()"))
        self.assertTrue(denial("open=0; open('x')"))
        for code in [
            "vars()",
            "import socket",
            "import sys",
            "open('x')",
            "exec('pass')",
            "import networkx as nx;nx.read_graphml('x')",
            "import scipy.io",
        ]:
            self.assertTrue(denial(code), code)
        self.assertTrue(self.job("print(1)", job="../x").startswith("Invalid"))
        self.assertTrue(self.job("print(1)", seconds=1801).startswith("Invalid"))

    def test_science(self):
        out = self.job(
            "import networkx as nx\nfrom scipy.special import factorial\nvars=[]\nvars.append(nx.diameter(nx.path_graph(5)))\nprint(vars[0],int(factorial(4)))"
        )
        self.assertIn("4 24", out)

    def test_resume_after_timeout(self):
        code = "import time\nif resume_state is None:\n checkpoint({'i':41})\n time.sleep(30)\nelse:\n print(resume_state['i']+1)"
        first = self.job(code, job="long", seconds=2)
        self.assertIn("timed_out: true", first)
        self.assertIn("saved: 1", first)
        self.assertIn("42", self.job(job="long", resume=True))
        self.assertIn(
            "No saved state", self.job(job="long", role="reviewer", resume=True)
        )
        self.assertIn("Source changed", self.job("print(0)", job="long", resume=True))

    def test_categories(self):
        stats = RunStats(self.d / "stats.json", "test")
        for name, raw, expected in [
            ("lean_check", "lean_check_status: compile_error", "lean_feedback"),
            ("cpp", "exit_code: 122\ncompile_error: true", "cpp_compile_error"),
            ("python", "exit_code: -1\ntimed_out: true", "timeout"),
            ("python", "exit_code: 1\nTypeError", "code_error"),
            ("python", "Offline Python policy: sys", "environment_limit"),
            ("cpp", "tool_status: infrastructure_error", "infrastructure_error"),
        ]:
            outcome = cp.category(name, raw, True)
            self.assertEqual(outcome, expected)
            stats.record_tool("solver", "test", name, True, 0.5, outcome=outcome)
        self.assertEqual(len(stats.data["tools"]["by_outcome"]), 6)

    def test_three_intervals(self):
        client = Mock()
        m = cp.Monitor(self.d, "draft1", time.time(), "statement", client, strict=True)

        def attempt(i):
            row = dict(
                turn=i, output_excerpt="candidate", reasoning_excerpt="", tools=[]
            )
            verdict = dict(
                status="low-progress" if i >= 3 else "insufficient-evidence",
                summary="test",
                turns=list(range(max(1, i - 2), i + 1)),
                hint="Check coverage.",
            )
            if i >= 3:
                verdict["assessments"] = [
                    dict(turn=j, gain="low") for j in verdict["turns"]
                ]
            client.complete.return_value = {"text": json.dumps(verdict)}
            with patch.object(cp, "samples", return_value=[row]):
                m.check(i * 600)

        attempt(1)
        attempt(2)
        self.assertEqual(m.hints_queued, 0)
        attempt(3)
        self.assertEqual(m.hints_queued, 1)
        messages = [{}, {}]
        m.inject(messages, 3, lambda **kw: None)
        self.assertEqual(len(messages), 3)
        attempt(4)
        self.assertEqual(m.hints_queued, 1)

    def test_strict_legacy_and_no_candidate_shortcut(self):
        rows = [
            dict(turn=i, output_excerpt="candidate 17", reasoning_excerpt="", tools=[])
            for i in (1, 2, 3)
        ]
        for status in ("progress", "loop", "insufficient-evidence"):
            client = Mock()
            m = cp.Monitor(
                self.d, "draft1", time.time(), "statement", client, strict=True
            )
            client.complete.return_value = {
                "text": json.dumps(
                    dict(
                        status=status, turns=[1, 2, 3], summary="candidate", hint="hint"
                    )
                )
            }
            with patch.object(cp, "samples", return_value=rows):
                m.check(600)
            self.assertTrue(m.queue.empty())

    def test_previous_progress_cannot_be_reclassified(self):
        client = Mock()
        mon = cp.Monitor(self.d, "draft1", time.time(), "math", client, strict=True)
        for tick, ids in [(600, [1]), (1200, [2, 3]), (1800, [4])]:
            rows = [
                dict(turn=i, output_excerpt="work", reasoning_excerpt="", tools=[])
                for i in ids
            ]
            turns = [1] if tick == 600 else [ids[-1] - 2, ids[-1] - 1, ids[-1]]
            verdict = dict(
                status="progress" if tick == 600 else "low-progress",
                summary="test",
                turns=turns,
                hint="Hint",
                assessments=[dict(turn=i, gain="low") for i in turns],
            )
            client.complete.return_value = {"text": json.dumps(verdict)}
            with patch.object(cp, "samples", return_value=rows):
                mon.check(tick)
            self.assertEqual(mon.hints_queued, int(tick == 1800))
        (self.d / "draft1-5.json").write_text("{}")
        messages = [{}, {}]
        mon.inject(messages, 5, lambda **kw: None)
        self.assertEqual(len(messages), 2)

    def test_cpp_explicit_opt_out(self):
        with patch.dict(os.environ, {"MB_ENABLE_CPP": "0"}):
            solver = Mock(model_id="test")
            solver.complete.return_value = dict(text="draft")
            run = harness.Run(self.d, "?", solver, Mock(), Mock())
            run.ask("draft1", "?")
            self.assertEqual(
                [t["name"] for t in solver.complete.call_args.kwargs["tools"]],
                ["python"],
            )
            self.assertIn(
                "Invalid call",
                run.tool(
                    "draft1-1-0", {"name": "cpp", "input": {"code": "int main(){}"}}
                ),
            )

    @unittest.skipUnless(
        os.getenv("MB_TEST_CPP") == "1", "requires Linux isolation tools"
    )
    def test_default_cpp_through_harness(self):
        with patch.dict(os.environ):
            os.environ.pop("MB_ENABLE_CPP", None)
            solver = Mock(model_id="test")
            solver.complete.side_effect = [
                dict(
                    text="",
                    tool_calls=[
                        dict(
                            name="cpp",
                            input=dict(
                                code="#include <iostream>\nint main(){std::cout<<6*7;}"
                            ),
                            id="one",
                        )
                    ],
                ),
                dict(text="PROOF: Direct calculation.\nFINAL ANSWER: 42"),
            ]
            solver.tool_result_messages.return_value = []
            reviewer = Mock(model_id="test")
            reviewer.complete.side_effect = lambda **kw: dict(text=report(kw["messages"][0]["content"]))
            run = harness.Run(self.d, "Compute 6 times 7", solver, Mock(model_id="test"), reviewer)
            result = run.evaluate("?", None)
            self.assertEqual(result["verdict"], "LEAN_TARGET_PENDING")
            for agent in (solver, reviewer):
                self.assertEqual(
                    {t["name"] for t in agent.complete.call_args.kwargs["tools"]},
                    {"python", "cpp"},
                )
            self.assertIn("42", (self.d / "draft1-1-0.result").read_text())
            self.assertEqual(run.stats.data["tools"]["by_outcome"]["ok"]["calls"], 1)

    def test_end_to_end(self):
        solver = Mock(model_id="test")
        solver.complete.side_effect = [
            dict(
                text="",
                tool_calls=[
                    dict(name="python", input=dict(code="print(42)"), id="one")
                ],
            ),
            dict(text="PROOF: Direct calculation.\nFINAL ANSWER: 42"),
        ]
        solver.tool_result_messages.return_value = []
        reviewer = Mock(model_id="test")
        reviewer.complete.side_effect = lambda **kw: dict(text=report(kw["messages"][0]["content"]))
        runner = harness.Run(self.d, "Compute 6 times 7", solver, Mock(model_id="test"), reviewer)
        result = runner.evaluate("?", None)
        self.assertEqual(result["verdict"], "LEAN_TARGET_PENDING")
        self.assertIn("42", (self.d / "draft1-1-0.result").read_text())
        self.assertEqual(runner.stats.data["tools"]["by_outcome"]["ok"]["calls"], 1)

    @unittest.skipUnless(
        os.getenv("MB_TEST_CPP") == "1", "requires Linux isolation tools"
    )
    def test_cpp(self):
        code = """#include <iostream>
#include <string>
#include <unistd.h>
#include <net/if.h>
int main(){
 std::string state;
 std::getline(std::cin,state);
 if(state=="null"){
    std::cout<<"MB_STATE 41"<<std::endl;
    return 0;
 }
 if(access("/mnt/d",F_OK)==0 || access("/etc/passwd",F_OK)==0 || if_nametoindex("eth0")) return 9;
 std::cout<<"isolated "<<std::stoi(state)+1<<std::endl;
}"""
        self.assertIn("saved: 1", self.job(code, lang="cpp", job="native"))
        self.assertIn("isolated 42", self.job(lang="cpp", job="native", resume=True))
        self.assertIn("compile_error: true", self.job("not cpp", lang="cpp"))
        self.assertIn(
            "timed_out: true", self.job("int main(){for(;;){}}", lang="cpp", seconds=2)
        )


if __name__ == "__main__":
    unittest.main()
