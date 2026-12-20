"""Replay one recorded file exchange without any network or model."""

import json
import subprocess
import sys
from pathlib import Path

root = Path(__file__).resolve().parents[1]
folder = Path(sys.argv[1]) if len(sys.argv) > 1 else root / "runs" / "replay"
case = json.loads((root / "examples" / "object.json").read_text(encoding="utf8"))


def execute(command, *args):
    subprocess.run(
        [
            sys.executable,
            "-X",
            "utf8",
            str(root / "agent.py"),
            command,
            "--work",
            str(folder),
            "--config",
            str(root / "configs" / "file.json"),
            *args,
        ],
        check=True,
    )


def submit(stage, value):
    with (folder / (stage + ".reply.json")).open("x", encoding="utf8") as f:
        json.dump([value], f, ensure_ascii=False)
    execute("resume")


execute(
    "run",
    "--workflow",
    "object",
    "--subjects",
    "convex_geometry",
    "--strategies",
    "random_geometry",
)
submit("design", case["design"])
submit("critic-0", case["critic"])
submit("author-0", case["draft"])
review = json.loads((folder / "review-0.request.json").read_text(encoding="utf8"))
submit("review-0", dict(id=review["candidates"][0]["id"], verdict="ACCEPT", note=case["review"]))
