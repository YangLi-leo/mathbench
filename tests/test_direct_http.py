"""Exercise the actual HTTP transport with a loopback stub and no credentials."""
import json
import os
import sys
import tempfile
import threading
import unittest
from test_review_checklist import report
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'scripts/proof'))
import harness

class DirectTest(unittest.TestCase):
    def test_offline_roundtrip(self):
        calls=[]
        class Stub(BaseHTTPRequestHandler):
            def log_message(self,*args): pass
            def do_POST(self):
                body=json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                calls.append((self.path,body))
                msg={"role":"assistant","content":""}
                if len(calls)==1:
                    msg.update(reasoning_content="offline-test",tool_calls=[dict(id="one",type="function",function=dict(name="python",arguments=json.dumps({"code":"print(6*7)"})))])
                else:
                    msg["content"]="PROOF:\nBy multiplication.\nFINAL ANSWER: 42" if len(calls)==2 else report(body["messages"][1]["content"])
                data=json.dumps(dict(choices=[dict(message=msg,finish_reason="tool_calls" if len(calls)==1 else "stop")],usage=dict(prompt_tokens=50,completion_tokens=10))).encode()
                self.send_response(200)
                self.send_header("Content-Type","application/json")
                self.send_header("Content-Length",str(len(data)))
                self.end_headers()
                self.wfile.write(data)
        with HTTPServer(("127.0.0.1",0),Stub) as server,tempfile.TemporaryDirectory() as td:
            t=threading.Thread(target=server.serve_forever,daemon=True)
            t.start()
            env={k:v for k,v in os.environ.items() if not k.upper().startswith("MB_")}
            env.update(MB_API_KEY="offline",MB_BASE_URL=f"http://127.0.0.1:{server.server_port}/v1",NO_PROXY="127.0.0.1")
            try:
                with patch.dict(os.environ,env,clear=True),patch.object(harness,"ROOT",Path(td)):
                    clients=[harness.client(role,"fixture/model") for role in ["solver","coach","reviewer"]]
                    run=harness.Run(Path(td),"six times seven",*clients)
                    result=run.evaluate("six times seven",None)
            finally:
                server.shutdown()
                t.join()
            self.assertEqual(result["verdict"],"ACCEPT")
            self.assertEqual(len(calls),4)
            self.assertTrue(all(path=="/v1/chat/completions" and body["model"]=="fixture/model" for path,body in calls))
            self.assertIn("42",calls[1][1]["messages"][-1]["content"])
            self.assertEqual(calls[1][1]["messages"][-2]["reasoning_content"],"offline-test")
            self.assertEqual(len(calls[2][1]["messages"]),2)

    def test_direct_batch(self):
        import batch
        seen = []
        def post(client, url, headers, body):
            self.assertEqual(url, "https://example.invalid/v1/chat/completions")
            self.assertEqual(body["reasoning_effort"], "max")
            self.assertEqual(body["thinking"], {"type":"enabled"})
            seen.append(body["messages"][1]["content"])
            msg = report(seen[-1]) if len(seen) % 3 != 1 else "PROOF:\nExample.\nFINAL ANSWER: 42"
            return dict(choices=[dict(message=dict(role="assistant", content=msg), finish_reason="stop")])
        ids = ["MB13-OWN-P071", "MB15-OWN-P015"]
        env = {k:v for k,v in os.environ.items() if not k.upper().startswith("MB_")}
        env.update(MB_API_KEY="fixture", MB_BASE_URL="https://example.invalid/v1")
        with tempfile.TemporaryDirectory() as td, patch.dict(os.environ,env,clear=True), patch.object(harness,"ROOT",Path(td)), patch.object(harness.Client,"_post",post):
            batch.main(["ordered", *ids, "--model", "DeepSeek-Flash", "--effort", "max", "--no-reference"])
            path=Path(td)/"runs/proof/ordered/batch.jsonl"
            records=[json.loads(row) for row in path.read_text().splitlines()]
            self.assertEqual([r["item"] for r in records],ids)
            self.assertEqual([r["verdict"] for r in records],["ACCEPT","ACCEPT"])
            self.assertEqual(len(seen),6)
