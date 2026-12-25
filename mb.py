#!/usr/bin/env python3
"""MathBench local harness CLI."""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent
RUNS = ROOT / "runs"
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from mathbench import __version__  # noqa: E402


# --- helpers ---------------------------------------------------------------
def _items_from_args(args: argparse.Namespace) -> list[dict]:
    from mathbench.store import filter_items, load_items

    return filter_items(
        load_items(),
        kind=getattr(args, "kind", None),
        field=getattr(args, "field", None),
        board=getattr(args, "board", None),
        min_difficulty=getattr(args, "min_difficulty", None),
        max_difficulty=getattr(args, "max_difficulty", None),
        ids=getattr(args, "ids", None),
        limit=getattr(args, "limit", None),
        sample=getattr(args, "sample", None),
        seed=getattr(args, "seed", None),
    )


def _add_filter_args(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--kind", choices=["short", "lean"], help="short-answer or Lean items")
    parser.add_argument("--field", help="substring match on the mathematical field")
    parser.add_argument("--board", help="item set: Lite, v1.3, v1.4, v1.5, Hard, Hard2, Challenge")
    parser.add_argument("--min-difficulty", type=float)
    parser.add_argument("--max-difficulty", type=float)
    parser.add_argument("--ids", nargs="*", help="explicit item ids")
    parser.add_argument("--limit", type=int)
    parser.add_argument("--sample", type=int, help="random sample of N items")
    parser.add_argument("--seed", type=int)


def _read_text(args: argparse.Namespace) -> str:
    if getattr(args, "file", None):
        return Path(args.file).read_text(encoding="utf-8")
    for attr in ("code", "text"):
        value = getattr(args, attr, None)
        if value:
            return value
    if not sys.stdin.isatty():
        return sys.stdin.read()
    raise SystemExit("no input: pass --file, --code/--text, or pipe stdin")


def _workdir(args: argparse.Namespace) -> Path:
    run = getattr(args, "run", None) or "_scratch"
    item = getattr(args, "item", None) or "misc"
    path = RUNS / run / "work" / item
    path.mkdir(parents=True, exist_ok=True)
    return path


def _item(item_id: str) -> dict:
    from mathbench.store import index_by_id, load_items

    items = index_by_id(load_items())
    if item_id not in items:
        raise SystemExit(f"unknown item id: {item_id}")
    return items[item_id]


def _print_record(record: dict) -> None:
    usage = record.get("usage") or {}
    print(
        f"  {record['item_id']}: {record['status']} turns={record.get('turns')} "
        f"out_tokens={usage.get('output_tokens')} wall={record.get('wall_seconds')}s "
        f"answer={'yes' if record.get('answer') else 'no'}"
        + (f" error={record['error'][:120]}" if record.get("error") else ""),
        flush=True,
    )


# --- commands --------------------------------------------------------------
def cmd_sync(args: argparse.Namespace) -> int:
    from mathbench.sync import sync

    meta = sync(limit=args.limit, ids=args.ids, workers=args.workers)
    if meta["failures"]:
        print(f"[sync] {len(meta['failures'])} item(s) failed:", file=sys.stderr)
        for failure in meta["failures"][:20]:
            print(f"  {failure['id']}: {failure['error']}", file=sys.stderr)
        return 1
    return 0


def cmd_list(args: argparse.Namespace) -> int:
    from mathbench.store import kind_of

    items = _items_from_args(args)
    if args.json:
        payload = [
            {
                "id": item["id"],
                "kind": kind_of(item),
                "difficulty": item.get("difficulty"),
                "board": item.get("board"),
                "field": item.get("field"),
                "title": item.get("title"),
                "version": item.get("version"),
            }
            for item in items
        ]
        print(json.dumps(payload, ensure_ascii=False, indent=1))
        return 0
    print(f"{len(items)} item(s)")
    for item in items:
        title = (item.get("title") or "")[:60]
        print(
            f"{item['id']:<18} {kind_of(item):<5} d={item.get('difficulty')!s:<4} "
            f"{(item.get('board') or '-'):<9} {(item.get('field') or '-')[:22]:<22} {title}"
        )
    return 0


def cmd_show(args: argparse.Namespace) -> int:
    from mathbench.prompt import build_prompt
    from mathbench.store import kind_of, load_common

    item = _item(args.id)
    if args.json:
        print(json.dumps(item, ensure_ascii=False, indent=1))
        return 0
    print(f"{item['id']}  ({kind_of(item)}, difficulty {item.get('difficulty')}, {item.get('field')})")
    print(f"title: {item.get('title')}")
    print(f"board: {item.get('board')}  version: {item.get('version')}  grading: {item.get('grading')}")
    print(f"grade_text: {item.get('grade_text')}")
    print(f"url: {item.get('url')}")
    if args.prompt:
        print()
        print("--- composed prompt ---")
        print(build_prompt(item, load_common(), args.prompt_order))
    else:
        print()
        for part in item.get("statement", []):
            print(f"## {part['label']}")
            print(part["text"])
            print()
    return 0


def cmd_run(args: argparse.Namespace) -> int:
    if args.channel == "tra":
        from mathbench.tra import run

        return run(args, RUNS)
    if args.agent or args.environment_id or args.vault_id or args.providers or args.response_path:
        raise SystemExit("TRA options require --channel tra")

    from mathbench import agent as agent_mod
    from mathbench import api, runner
    from mathbench.prompt import build_prompt
    from mathbench.store import kind_of, load_common

    items = _items_from_args(args)
    if not items:
        print("no items matched the filters", file=sys.stderr)
        return 1
    common = load_common()
    run_id = args.run_id or f"{time.strftime('%Y%m%d-%H%M%S')}-{args.channel}"
    run_dir = RUNS / run_id
    run_dir.mkdir(parents=True, exist_ok=True)

    has_lean = any(kind_of(item) == "lean" for item in items)
    manifest = {
        "run_id": run_id,
        "created_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "harness_version": __version__,
        "channel": args.channel,
        "model": args.model if args.channel == "api" else "mcode-agent",
        "system": args.system,
        "prompt_order": args.prompt_order,
        "conditions": {
            "attempts_per_item": 1,
            "network": (
                "disabled (python sandbox blocks sockets; no web tool is offered)"
                if not args.allow_network_search
                else "disabled for the model except lean_search remote sources (opt-in)"
            ),
            "tools": ["python"] + (["lean_check", "lean_search"] if has_lean else []),
            "max_turns": args.max_turns,
            "max_seconds_per_item": args.max_seconds,
            "python_timeout": args.python_timeout,
            "max_tokens": args.max_tokens,
            "thinking_budget": args.thinking_budget,
            "short_proof_required": any(kind_of(item) == "short" for item in items),
        },
        "item_ids": [item["id"] for item in items],
    }
    (run_dir / "manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=1), encoding="utf-8"
    )

    if args.dry_run:
        for item in items:
            print("=" * 72)
            print(f"{item['id']}  ({kind_of(item)})")
            print("=" * 72)
            print(build_prompt(item, common, args.prompt_order))
            print()
        return 0

    if args.channel == "agent":
        packed = agent_mod.pack(run_dir, items, common, prompt_order=args.prompt_order)
        print(f"run {run_id}: packed {len(packed)} task(s) into {run_dir / 'tasks'}")
        for entry in packed:
            print(f"  {entry['item_id']}: {entry['task']}")
        print("\nSolve each task file, write the final response to the response path, then:")
        print(f"  python mb.py agent-submit --run {run_id} --item <id>")
        return 0

    client = api.Client(
        args.model,
        config_path=args.config,
        base_url=args.base_url,
        protocol=args.protocol,
        max_tokens=args.max_tokens,
        thinking_budget=args.thinking_budget,
        extra_body=json.loads(args.extra_body) if args.extra_body else None,
        auth_style=args.auth_style,
    )
    manifest["model"] = client.model_ref
    manifest["conditions"]["auth_style"] = client.auth_style
    (run_dir / "manifest.json").write_text(
        json.dumps(manifest, ensure_ascii=False, indent=1), encoding="utf-8"
    )
    options = runner.RunOptions(
        system=args.system,
        prompt_order=args.prompt_order,
        max_turns=args.max_turns,
        max_seconds=args.max_seconds,
        python_timeout=args.python_timeout,
        allow_network_search=args.allow_network_search,
    )
    todo = items
    if args.resume:
        todo = [
            item for item in items if not (run_dir / "items" / f"{item['id']}.json").exists()
        ]
        print(f"resume: {len(items) - len(todo)} already done, {len(todo)} to run")
    print(f"run {run_id}: {len(todo)} item(s) via {client.model_ref} ({client.protocol})", flush=True)

    def work(item: dict) -> dict:
        return runner.run_item_api(client, item, common, run_dir=run_dir, options=options)

    records: list[dict] = []
    if args.parallel > 1:
        with ThreadPoolExecutor(max_workers=args.parallel) as pool:
            for record in pool.map(work, todo):
                records.append(record)
                _print_record(record)
    else:
        for item in todo:
            record = work(item)
            records.append(record)
            _print_record(record)
    print(f"\ndone: {len(records)} item(s). grade with: python mb.py grade --run {run_id}")
    return 0


def cmd_agent_pack(args: argparse.Namespace) -> int:
    from mathbench import agent as agent_mod
    from mathbench.report import load_run
    from mathbench.store import index_by_id, load_common, load_items

    run_dir = RUNS / args.run
    manifest, _ = load_run(run_dir)
    items = index_by_id(load_items())
    ids = args.ids or manifest.get("item_ids", [])
    selected = [items[i] for i in ids if i in items]
    packed = agent_mod.pack(
        run_dir,
        selected,
        load_common(),
        prompt_order=manifest.get("prompt_order"),
        stage=args.stage,
    )
    print(f"packed {len(packed)} '{args.stage}' task(s) into {run_dir / 'tasks'}")
    for entry in packed:
        print(f"  {entry['item_id']}: {entry['task']}")
    return 0


def cmd_agent_submit(args: argparse.Namespace) -> int:
    from mathbench import agent as agent_mod

    run_dir = RUNS / args.run
    item = _item(args.item)
    record = agent_mod.submit(
        run_dir,
        item,
        response_file=Path(args.file) if args.file else None,
        model=args.model,
    )
    print(f"{record['item_id']}: submitted ({len(record['final_text'])} chars)")
    print(f"answer extracted: {'yes' if record.get('answer') else 'no'}")
    return 0


def cmd_agent_status(args: argparse.Namespace) -> int:
    from mathbench import agent as agent_mod

    state = agent_mod.status(RUNS / args.run)
    stages = ", ".join(f"{name}={count}" for name, count in sorted(state["stages"].items()))
    print(f"packed {state['packed']} task file(s) ({stages or '-'}), submitted {state['submitted']}")
    for item_id in state["pending"]:
        print(f"  pending: {item_id}")
    return 0


def cmd_tool_python(args: argparse.Namespace) -> int:
    from mathbench import tools

    out = tools.run_python(_read_text(args), workdir=_workdir(args), timeout=args.timeout)
    print(out["text"])
    return 0 if out["ok"] else 1


def cmd_tool_lean_check(args: argparse.Namespace) -> int:
    from mathbench import leanenv

    item = _item(args.item)
    out = leanenv.lean_check(item, _read_text(args), workdir=_workdir(args), timeout=args.timeout)
    print(out["text"])
    return 0 if out["ok"] else 1


def cmd_tool_lean_search(args: argparse.Namespace) -> int:
    from mathbench import leanenv

    out = leanenv.lean_search(_item(args.item), args.query, args.src)
    print(out["text"])
    return 0 if out["ok"] else 1


def cmd_grade(args: argparse.Namespace) -> int:
    from mathbench import api
    from mathbench.grade import grade_item
    from mathbench.proof_review import load_review, review_fingerprint, review_prompt, review_proof, review_proof_api
    from mathbench.report import load_run
    from mathbench.store import index_by_id, load_items

    run_dir = RUNS / args.run
    _, records = load_run(run_dir)
    items = index_by_id(load_items())
    review_client = None
    codex_reviewer = {"backend": "codex"}
    reviewer = codex_reviewer
    review_model = args.review_model or os.environ.get("MB_REVIEW_MODEL")
    review_config = args.review_config or os.environ.get("MB_REVIEW_CONFIG")
    if review_model != "codex" and (review_model or review_config):
        if review_config and not Path(review_config).is_file():
            raise SystemExit(f"proof review config not found: {review_config}")
        try:
            review_client = api.Client(review_model, config_path=review_config, env_prefix="MB_REVIEW_")
        except api.ApiError as exc:
            raise SystemExit(f"could not configure the proof reviewer: {exc}") from exc
        reviewer = {
            "backend": "api",
            "model": review_client.model_ref,
            "endpoint_fingerprint": review_fingerprint(f"{review_client.protocol}\n{review_client.base_url}"),
        }
    results_path = run_dir / "results.json"
    review_format_failures = getattr(args, "review_format_failures", False)
    known = {record["item_id"] for record in records}
    results: dict = {}
    if results_path.exists():
        previous = json.loads(results_path.read_text(encoding="utf-8"))
        # keep the results of the run's other items; --ids re-grades only those ids
        results = {key: value for key, value in previous.items() if key in known}
    todo = []
    for record in records:
        item_id = record["item_id"]
        if item_id not in items or (args.ids and item_id not in args.ids):
            continue
        prompt = None
        fingerprint = None
        imported_review = None
        selected_reviewer = None
        if record.get("proof_required"):
            prompt = review_prompt(items[item_id], record.get("final_text") or "")
            fingerprint = review_fingerprint(prompt)
            if review_client is None:
                imported_review = load_review(run_dir, item_id, fingerprint)
            selected_reviewer = {"backend": "imported"} if imported_review else reviewer
        previous = results.get(item_id)
        cached = {}
        if previous is not None and previous.get("proof_fingerprint") == fingerprint:
            previous_reviewer = previous.get("proof_reviewer", codex_reviewer if fingerprint else None)
            if previous_reviewer == selected_reviewer:
                cached = previous
        format_review_changed = (record.get("proof_required") and cached.get("format_valid") is False
                                 and cached.get("review_format_failures", False) != review_format_failures)
        if args.resume and cached and not format_review_changed:
            if cached.get("proof_status") != "review-unavailable" and (
                imported_review is None or imported_review == cached.get("proof_review")
            ):
                continue
        todo.append((record, prompt, fingerprint, selected_reviewer, imported_review or cached.get("proof_review")))
    print(f"grading {len(todo)} item(s) in {run_dir.name}", flush=True)
    for number, (record, prompt, fingerprint, selected_reviewer, review) in enumerate(todo, 1):
        item = items[record["item_id"]]
        workdir = run_dir / "work" / record["item_id"]
        workdir.mkdir(parents=True, exist_ok=True)
        result = grade_item(
            item, record.get("final_text") or "", workdir=workdir,
            require_proof=bool(record.get("proof_required")),
        )
        if prompt is not None:
            result["proof_fingerprint"] = fingerprint
            result["proof_reviewer"] = selected_reviewer
            if review_format_failures and result.get("format_valid") is False:
                result["review_format_failures"] = True
        regular_review = (result.get("proof_status") == "unreviewed"
                          and result["verdict"] in ("format-ok", "verifier-required"))
        format_failure_review = (review_format_failures and result.get("format_valid") is False
                                 and record.get("status") == "ok" and bool((record.get("final_text") or "").strip()))
        if prompt is not None and (regular_review or format_failure_review):
            if not review or review["status"] == "review-unavailable":
                label = selected_reviewer.get("model", "Codex")
                print(f"  [{number}/{len(todo)}] {record['item_id']}: starting proof review via {label}", flush=True)
                review = review_proof_api(prompt, review_client) if review_client else review_proof(prompt, workdir)
            result["proof_review"] = review
            result["proof_status"] = review["status"]
            result["notes"].extend(review["findings"])
            if regular_review:
                verdicts = {"gap": "proof-gap", "undetermined": "proof-undetermined", "review-unavailable": "review-unavailable"}
                result["verdict"] = verdicts.get(review["status"], result["verdict"])
        result["graded_at"] = time.strftime("%Y-%m-%dT%H:%M:%S%z")
        results[record["item_id"]] = result
        note = "; ".join(result.get("notes") or [])
        proof = result.get("proof_status")
        print(
            f"  [{number}/{len(todo)}] {record['item_id']}: {result['verdict']}"
            + (f" (proof: {proof})" if proof else "")
            + (f" - {note[:140]}" if note else ""),
            flush=True,
        )
        results_path.write_text(json.dumps(results, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"wrote {results_path}")
    return 0


def cmd_proof_review(args: argparse.Namespace) -> int:
    from mathbench.proof_review import review_fingerprint, review_path, review_prompt, validate_review
    from mathbench.store import kind_of

    run_dir = RUNS / args.run
    item = _item(args.item)
    if kind_of(item) != "short":
        raise SystemExit("proof-review expects a short-answer item")
    record_path = run_dir / "items" / f"{item['id']}.json"
    if not record_path.is_file():
        raise SystemExit(f"no submitted response at {record_path}")
    record = json.loads(record_path.read_text(encoding="utf-8"))
    response = record.get("final_text") or ""
    if not response.strip():
        raise SystemExit("the submitted response is empty")
    prompt = review_prompt(item, response)
    fingerprint = review_fingerprint(prompt)
    if args.file is None:
        print(json.dumps({"proof_fingerprint": fingerprint, "prompt": prompt}, ensure_ascii=False, indent=1))
        return 0

    try:
        text = sys.stdin.read() if args.file == "-" else Path(args.file).read_text(encoding="utf-8-sig")
        payload = json.loads(text)
        review = validate_review(payload)
        if payload.get("proof_fingerprint") != fingerprint:
            raise ValueError("review fingerprint does not match this submission")
    except (OSError, ValueError) as exc:
        raise SystemExit(f"could not import proof review: {exc}") from exc
    path = review_path(run_dir, item["id"])
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"proof_fingerprint": fingerprint, **review}, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"{item['id']}: proof review {review['status']} saved to {path}")
    return 0


def cmd_revise(args: argparse.Namespace) -> int:
    import math

    from mathbench import api, revision
    from mathbench.report import build_report, render_markdown

    if args.max_revisions < 1:
        raise SystemExit("--max-revisions must be positive")
    if args.max_seconds is not None and (not math.isfinite(args.max_seconds) or args.max_seconds <= 0):
        raise SystemExit("--max-seconds must be finite and positive")
    output = RUNS / args.run_id
    if output.resolve().parent != RUNS.resolve():
        raise SystemExit("--run-id must name a new directory directly under runs")
    item = _item(args.item)

    def grade_run(run_id, item_id):
        cmd_grade(argparse.Namespace(run=run_id, ids=[item_id], resume=False,
                                     review_model=args.review_model, review_config=args.review_config,
                                     review_format_failures=args.review_format_failures))
        path = RUNS / run_id
        (path / "report.md").write_text(render_markdown(build_report(path)), encoding="utf-8")
        return json.loads((path / "results.json").read_text(encoding="utf-8"))[item_id]

    try:
        attempts = revision.history(RUNS, args.run, item["id"])
        original = attempts[0]
        conditions = original.manifest.get("conditions", {})
        hint = Path(args.second_revision_hint).read_text(encoding="utf-8-sig").strip() if args.second_revision_hint else None
        if args.second_revision_hint and not hint:
            raise ValueError("the second-revision hint file is empty")
        client = api.Client(original.record["model"], config_path=args.config, base_url=args.base_url,
                            protocol=args.protocol, auth_style=args.auth_style or conditions.get("auth_style"),
                            max_tokens=conditions.get("max_tokens"), thinking_budget=conditions.get("thinking_budget"))
        summary = revision.iterate(RUNS, output, item, client, attempts, max_revisions=args.max_revisions,
                                   max_seconds=args.max_seconds, grade_run=grade_run, second_revision_hint=hint)
    except (api.ApiError, OSError, ValueError, KeyError) as exc:
        raise SystemExit(f"could not revise proof: {exc}") from exc
    print(f"{item['id']}: {summary['status']} after {len(summary['iterations'])} revision(s)", flush=True)
    return 0


def cmd_report(args: argparse.Namespace) -> int:
    from mathbench.report import build_report, render_markdown

    run_dir = RUNS / args.run
    report = build_report(run_dir)
    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=1))
        return 0
    text = render_markdown(report)
    (run_dir / "report.md").write_text(text, encoding="utf-8")
    print(text)
    return 0


def cmd_doctor(args: argparse.Namespace) -> int:
    from mathbench import api, leanenv
    from mathbench.store import load_common, load_items

    ok = True
    print(f"python: {sys.version.split()[0]}  ({sys.executable})")
    for module in ("sympy", "numpy", "yaml"):
        try:
            imported = __import__(module)
            print(f"  {module}: {getattr(imported, '__version__', 'ok')}")
        except Exception as exc:  # noqa: BLE001
            print(f"  {module}: MISSING ({exc})")
            ok = False
    try:
        items = load_items()
        common = load_common()
        lean_count = sum(1 for i in items if i.get("type") == "formal_proof")
        print(f"data: {len(items)} items ({lean_count} Lean), {len(common)} instruction variants")
    except SystemExit as exc:
        print(f"data: {exc}")
        ok = False
    try:
        client = api.Client(
            args.model,
            config_path=args.config,
            base_url=args.base_url,
            protocol=args.protocol,
            auth_style=args.auth_style,
        )
        print(
            f"api: {client.model_ref} via {client.protocol} at {client.base_url} "
            f"(context {client.context_window}, max_tokens {client.max_tokens}, "
            f"auth {client.auth_style})"
        )
        if len(client.api_key) < 20:
            print(
                "  warning: the API key looks like a placeholder; set MB_API_KEY or configure a "
                "real key, otherwise requests will fail with 401"
            )
    except Exception as exc:  # noqa: BLE001
        print(f"api: {exc}")
        ok = False
    available, message = leanenv.available()
    print(f"lean: {message}")
    if not available:
        ok = False
    else:
        toolchain = (leanenv.MATHLIB_DIR / "lean-toolchain").read_text(encoding="utf-8").strip()
        print(f"  toolchain: {toolchain}")
        if args.lean_smoke:
            scratch = RUNS / "_scratch" / "doctor"
            scratch.mkdir(parents=True, exist_ok=True)
            path = scratch / "doctor.lean"
            path.write_text(
                "import Mathlib\n\ntheorem mb_doctor : 1 + 1 = 2 := by decide\n\n#print axioms mb_doctor\n",
                encoding="utf-8",
            )
            result = leanenv.run_lean_file(path, timeout=600)
            print(
                f"  smoke: exit {result['exit_code']} in {result['seconds']}s, "
                f"axioms {result['axioms'].get('mb_doctor')}"
            )
            if result["exit_code"] != 0:
                ok = False
    return 0 if ok else 1


def cmd_probe_api(args: argparse.Namespace) -> int:
    from mathbench.probe import run_probe

    return run_probe(
        args.model,
        config_path=args.config,
        base_url=args.base_url,
        protocol=args.protocol,
        auth_style=args.auth_style,
    )


def cmd_verify_key(args: argparse.Namespace) -> int:
    from mathbench.keycheck import verify_run

    return verify_run(RUNS / args.run, Path(args.revealed))


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="mb", description="MathBench local harness")
    parser.add_argument("--version", action="version", version=__version__)
    sub = parser.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("sync", help="download/refresh the item bank from mathbench.ai")
    p.add_argument("--limit", type=int)
    p.add_argument("--ids", nargs="*")
    p.add_argument("--workers", type=int, default=4)
    p.set_defaults(func=cmd_sync)

    p = sub.add_parser("list", help="list items with filters")
    _add_filter_args(p)
    p.add_argument("--json", action="store_true")
    p.set_defaults(func=cmd_list)

    p = sub.add_parser("show", help="show one item (add --prompt for the composed prompt)")
    p.add_argument("id")
    p.add_argument("--prompt", action="store_true")
    p.add_argument("--prompt-order", choices=["instruction-first", "problem-first"])
    p.add_argument("--json", action="store_true")
    p.set_defaults(func=cmd_show)

    p = sub.add_parser("run", help="run via API or TRA, or pack tasks for an agent")
    _add_filter_args(p)
    p.add_argument("--channel", choices=["api", "agent", "tra"], default="api")
    p.add_argument("--model", help="provider/model from config.yaml (default: defaultModel)")
    p.add_argument("--run-id")
    p.add_argument("--config")
    p.add_argument("--base-url", help="override the provider base URL (or set MB_BASE_URL)")
    p.add_argument("--protocol", choices=["anthropic", "chat-completions"], help="override the wire protocol (or set MB_PROTOCOL)")
    p.add_argument("--system")
    p.add_argument("--prompt-order", choices=["instruction-first", "problem-first"])
    p.add_argument("--max-turns", type=int, default=300, help="safety cap; official rule is unlimited")
    p.add_argument("--max-seconds", type=float, default=6 * 3600)
    p.add_argument("--python-timeout", type=int, default=300)
    p.add_argument("--max-tokens", type=int)
    p.add_argument("--thinking-budget", type=int)
    p.add_argument(
        "--allow-network-search",
        action="store_true",
        help="let the model use lean_search with src=leansearch|loogle (the official rule forbids network access)",
    )
    p.add_argument("--extra-body", help="extra JSON merged into each request body")
    p.add_argument(
        "--auth-style",
        choices=["x-api-key", "bearer", "both"],
        help="header that carries the key (or set MB_AUTH_STYLE); probe-api tries all three",
    )
    p.add_argument("--parallel", type=int, default=1)
    p.add_argument("--resume", action="store_true")
    p.add_argument("--dry-run", action="store_true")
    tra = p.add_argument_group("TRA cloud runs")
    tra.add_argument("--agent", type=Path, help="TRA Agent Markdown file to publish")
    tra.add_argument("--environment-id", help="ready TRA environment revision")
    tra.add_argument("--vault-id", action="append", help="TRA Vault ID (repeatable)")
    tra.add_argument("--providers", help="TRA provider selection JSON with credential IDs")
    tra.add_argument("--response-path", help="absolute sandbox path to a Markdown or Lean submission")
    p.set_defaults(func=cmd_run)

    p = sub.add_parser("agent-pack", help="(re)write task files for the agent channel")
    p.add_argument("--run", required=True)
    p.add_argument("--ids", nargs="*")
    p.add_argument(
        "--stage",
        choices=["official", "solve", "experiment", "formalize"],
        default="official",
        help="official = single-agent flow; solve/experiment/formalize = split flow (Lean items)",
    )
    p.set_defaults(func=cmd_agent_pack)

    p = sub.add_parser("agent-submit", help="record an agent's final response for an item")
    p.add_argument("--run", required=True)
    p.add_argument("--item", required=True)
    p.add_argument("--file")
    p.add_argument("--model", default="mcode-agent")
    p.set_defaults(func=cmd_agent_submit)

    p = sub.add_parser("agent-status", help="show packed/submitted state of an agent run")
    p.add_argument("--run", required=True)
    p.set_defaults(func=cmd_agent_status)

    tool = sub.add_parser("tool", help="tools exposed to the model / agent")
    tool_sub = tool.add_subparsers(dest="tool", required=True)

    p = tool_sub.add_parser("python", help="run Python offline (sympy/numpy, no network)")
    p.add_argument("--run")
    p.add_argument("--item")
    p.add_argument("--code")
    p.add_argument("--file")
    p.add_argument("--timeout", type=int, default=300)
    p.set_defaults(func=cmd_tool_python)

    p = tool_sub.add_parser("lean-check", help="compile Lean text in an item's context")
    p.add_argument("--run")
    p.add_argument("--item", required=True)
    p.add_argument("--text")
    p.add_argument("--file")
    p.add_argument("--timeout", type=int, default=300)
    p.set_defaults(func=cmd_tool_lean_check)

    p = tool_sub.add_parser("lean-search", help="search declarations (local/leansearch/loogle)")
    p.add_argument("--run")
    p.add_argument("--item", required=True)
    p.add_argument("--query", required=True)
    p.add_argument("--src", default="local", choices=["local", "leansearch", "loogle"])
    p.set_defaults(func=cmd_tool_lean_search)

    p = sub.add_parser("grade", help="grade a run (short: format and independent proof review; Lean: compile)")
    p.add_argument("--run", required=True)
    p.add_argument("--ids", nargs="*")
    p.add_argument("--resume", action="store_true")
    p.add_argument("--review-model", help="proof reviewer as provider/model, or 'codex' for the CLI reviewer")
    p.add_argument("--review-config", help="provider config for the proof review API")
    p.add_argument("--review-format-failures", action="store_true", help="audit the mathematics of nonempty format-rejected submissions")
    p.set_defaults(func=cmd_grade)

    p = sub.add_parser("proof-review", help="export a blind review task or import a subagent's verdict")
    p.add_argument("--run", required=True)
    p.add_argument("--item", required=True)
    p.add_argument("--file", help="review JSON to import, or - for stdin")
    p.set_defaults(func=cmd_proof_review)

    p = sub.add_parser("revise", help="feed proof gaps back into the same API dialogue and grade each revision")
    p.add_argument("--run", required=True, help="source run containing the reviewed proof")
    p.add_argument("--item", required=True)
    p.add_argument("--run-id", required=True, help="new directory for the revision sequence")
    p.add_argument("--max-revisions", type=int, default=3)
    p.add_argument("--max-seconds", type=float, help="cumulative solver cap including prior dialogue turns")
    p.add_argument("--second-revision-hint", metavar="FILE", help="add this UTF-8 hint to the second revision of the dialogue")
    p.add_argument("--config", help="solver provider configuration")
    p.add_argument("--base-url", help="solver API endpoint override")
    p.add_argument("--protocol", choices=["anthropic", "chat-completions"])
    p.add_argument("--auth-style", choices=["x-api-key", "bearer", "both"])
    p.add_argument("--review-model", help="independent proof reviewer as provider/model, or 'codex'")
    p.add_argument("--review-config", help="provider configuration for the proof reviewer")
    p.add_argument("--review-format-failures", action="store_true", help="audit the mathematics of nonempty format-rejected revisions")
    p.set_defaults(func=cmd_revise)

    p = sub.add_parser("report", help="render a run report")
    p.add_argument("--run", required=True)
    p.add_argument("--json", action="store_true")
    p.set_defaults(func=cmd_report)

    p = sub.add_parser("doctor", help="check the environment")
    p.add_argument("--model")
    p.add_argument("--config")
    p.add_argument("--base-url")
    p.add_argument("--protocol", choices=["anthropic", "chat-completions"])
    p.add_argument("--auth-style", choices=["x-api-key", "bearer", "both"])
    p.add_argument("--lean-smoke", action="store_true")
    p.set_defaults(func=cmd_doctor)

    p = sub.add_parser("probe-api", help="probe which request options the provider accepts")
    p.add_argument("--model")
    p.add_argument("--config")
    p.add_argument("--base-url")
    p.add_argument("--protocol", choices=["anthropic", "chat-completions"])
    p.add_argument(
        "--auth-style",
        choices=["x-api-key", "bearer", "both"],
        help="start with this header style; by default all three are tried",
    )
    p.set_defaults(func=cmd_probe_api)

    p = sub.add_parser("verify-key", help="verify answers against revealed keys + commitments")
    p.add_argument("--run", required=True)
    p.add_argument("--revealed", required=True, help='JSON: {"<item id>": {"salt": "<hex>", "key": "<answer>"}}')
    p.set_defaults(func=cmd_verify_key)

    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
