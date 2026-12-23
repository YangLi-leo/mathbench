"""Run an ordered, no-reference queue through the same direct API harness."""
import argparse
import json
import re
import time
import harness
from mathbench.api import ApiError


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("batch")
    parser.add_argument("items", nargs="+")
    parser.add_argument("--no-reference", required=True, action="store_true")
    parser.add_argument("--model", required=True)
    harness.add_session_options(parser)
    parser.add_argument("--pause-after-final", action="store_true",
                        help="Stop this item after one final review, even on GAP or invalid report")
    parser.add_argument("--checker", help="Independent final checker model")
    parser.add_argument("--effort", choices=["low", "medium", "high", "xhigh", "max"])
    args = parser.parse_args(argv)
    if not re.fullmatch("[A-Za-z0-9][A-Za-z0-9_-]*", args.batch):
        parser.error("Invalid batch name")
    db = {item["id"]: item for item in harness.load_items()}
    if any(i not in db for i in args.items):
        parser.error("Unknown item")
    ok, reason = harness.leanenv.available()
    if not ok:
        parser.error(reason)
    folder = harness.ROOT / "runs" / "proof" / args.batch
    folder.mkdir(parents=True, exist_ok=False)
    for index, item in enumerate(args.items, 1):
        name = f"{args.batch}_{index}_{item}"
        options = [item, name, "--no-reference", "--model", args.model]
        options.extend(["--solver-session", args.solver_session, "--reviewer-session", args.reviewer_session])
        if args.pause_after_final:
            options.append("--pause-after-final")
        if args.checker:
            options.extend(["--checker", args.checker])
        if args.effort:
            options.extend(["--effort", args.effort])
        record = dict(item=item, run=name, started=time.time(), verdict="INTERRUPTED")
        try:
            harness.main(options)
            record.update(json.loads((folder.parent / name / "status.json").read_bytes()))
        except ApiError as exc:
            record["http_status"] = exc.status
            raise
        except (ValueError, RuntimeError, TimeoutError) as exc:
            record["error"] = type(exc).__name__
        finally:
            record["seconds"] = round(time.time() - record["started"], 2)
            with (folder / "batch.jsonl").open("a", encoding="utf8") as out:
                print(json.dumps(record), file=out)


if __name__ == "__main__":
    main()
