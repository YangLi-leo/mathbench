"""CLI for authoring, inspection and resuming jobs."""

import argparse
from pathlib import Path

from . import benchmark, core, research, statements
from .adapters import env_config
from .core import CARDS, PROFILES, SUBJECTS, brief, check, export, read, review_job, save
from .workflow import SHORTCUTS, WORKFLOWS, Run, configure


def agents(args):
    config = read(args.config) if args.config else env_config()
    check(
        isinstance(config, dict)
        and config.keys()
        <= {
            "default",
            "reader",
            "designer",
            "critic",
            "author",
            "reviewer",
            "verifier",
            "calculator",
            "crosschecker",
        },
        "Expected a mapping from roles to agent configurations",
    )
    for settings in config.values():
        check(
            isinstance(settings, dict)
            and settings.get("type")
            in {"chat-completions", "anthropic", "responses", "file", "command"},
            "Invalid adapter",
        )
        check(
            not settings.keys() & {"key", "token", "api_key", "headers"},
            "Use key_env for credentials",
        )
    return config


def load_pack(pack):
    """Add data-only extensions. Definitions cannot override bundled names."""
    check(
        isinstance(pack, dict) and pack.keys() <= {"strategies", "subjects", "workflows"},
        "Invalid pack",
    )
    for group in pack.values():
        check(
            isinstance(group, dict) and all(core.nonempty(key) for key in group),
            "Expected named definitions",
        )
    for key, text in pack.get("strategies", {}).items():
        check(key not in CARDS and core.nonempty(text), "Invalid strategy " + key)
        CARDS[key] = ("custom", text)
    for key, row in pack.get("subjects", {}).items():
        check(
            key not in SUBJECTS
            and isinstance(row, dict)
            and core.nonempty(row.get("name"))
            and core.nonempty(row.get("scope"))
            and isinstance(row.get("recommend"), list)
            and row["recommend"]
            and set(row["recommend"]) <= CARDS.keys(),
            "Invalid subject " + key,
        )
        SUBJECTS[key] = row
    for key, row in pack.get("workflows", {}).items():
        check(
            key not in {"direct", "benchmark"}
            and key not in SHORTCUTS
            and key not in WORKFLOWS
            and isinstance(row, dict)
            and set(row) == {"guidance", "fields"}
            and core.nonempty(row["guidance"])
            and isinstance(row["fields"], list)
            and row["fields"]
            and all(map(core.nonempty, row["fields"])),
            "Invalid workflow " + key,
        )
        WORKFLOWS[key] = row


def cli():
    parser = argparse.ArgumentParser(prog="question-lab", description=__doc__)
    parser.add_argument(
        "--pack",
        type=Path,
        action="append",
        default=[],
        help="Additional subject, strategy or workflow definitions",
    )
    packs = argparse.ArgumentParser(add_help=False)
    packs.add_argument("--pack", type=Path, action="append", default=[])
    for path in packs.parse_known_args()[0].pack:
        load_pack(read(path))
    sub = parser.add_subparsers(dest="action", required=True)
    statements.add_parser(sub)
    assess = sub.add_parser("assess", help="Record evidence for a research submission")
    for flag in ("batch", "submission", "out"):
        assess.add_argument("--" + flag, type=Path, required=True)
    ls = sub.add_parser("list")
    ls.add_argument("--catalog", action="append", type=Path, default=[])
    ls.add_argument(
        "section",
        nargs="?",
        default="subjects",
        choices=["subjects", "strategies", "sources", "profiles", "workflows"],
    )
    ls.add_argument("--subject", choices=sorted(SUBJECTS))
    ls.add_argument("--provider", type=str)
    for action in ("brief", "run", "resume", "audit", "publish"):
        p = sub.add_parser(action)
        p.add_argument("--work", required=True, type=Path)
        if action in ("brief", "run"):
            p.add_argument("--strategies", nargs="+", default=[], choices=sorted(CARDS))
            p.add_argument("--subjects", nargs="+", choices=sorted(SUBJECTS), default=[])
            p.add_argument("--combine", action="store_true")
            p.add_argument("--refs", nargs="+", default=[])
            p.add_argument("--profile", choices=sorted(PROFILES))
            p.add_argument("--level", help="可选的先修知识说明")
            p.add_argument("--difficulty")
            p.add_argument("--focus", default="")
            p.add_argument("--source", type=Path)
            p.add_argument("--catalog", action="append", type=Path, default=[])
            p.add_argument("--language", default="中文")
            p.add_argument("--count", type=int, default=1, help="每个策略的题数")
        if action in {"run", "resume"}:
            p.add_argument("--config", type=Path, help="Trusted local configuration")
        if action == "run":
            p.add_argument(
                "--workflow",
                choices=["direct", "benchmark", *SHORTCUTS, *(WORKFLOWS.keys() - SHORTCUTS.keys())],
                metavar="NAME",
                help="Default: direct. See list workflows.",
                default="direct",
            )
            p.add_argument(
                "--statement",
                action="append",
                type=Path,
                default=[],
                help="Record from import-tex (repeatable)",
            )
            p.add_argument("--mode", choices=sorted(benchmark.MODES))
            p.add_argument("--hide", help="Exact answer span for recover mode")
            p.add_argument(
                "--verifier",
                choices=sorted(research.SPECS),
                help="Opt in to a separate verification plan",
            )
            p.add_argument("--axes", type=Path, help="JSON constraints for object design")
            p.add_argument("--extract", action="store_true")
            p.add_argument("--revisions", type=int, default=1)
        if action == "publish":
            p.add_argument("--author", required=True)
            p.add_argument("--reviewer", required=True)
    a = parser.parse_args()
    if a.action == "assess":
        from .research import assess as evaluate

        evaluate(a.batch, a.submission, a.out)
        return
    if a.action == "import-tex":
        statements.import_tex(a)
        return
    if a.action == "list":
        if a.section == "sources":
            for r in sorted(
                core.catalog(a.catalog).values(), key=lambda x: x["date"], reverse=True
            ):
                if (not a.subject or a.subject in r["subjects"]) and (
                    not a.provider or r["provider"] == a.provider
                ):
                    print(r["id"], r["date"], r["provider"], r["title"], r["url"])
        elif a.section == "strategies":
            for k in SUBJECTS[a.subject]["recommend"] if a.subject else CARDS:
                print(k, CARDS[k][1])
        elif a.section == "workflows":
            print("direct", "按策略直接命题")
            print("benchmark", "依据有正文定位的原结论命制盲测题")
            for k, v in WORKFLOWS.items():
                if k not in SHORTCUTS:
                    print(k, v["guidance"])
        elif a.section == "profiles":
            for k, pair in PROFILES.items():
                print(k, *pair)
        else:
            for k, x in SUBJECTS.items():
                if not a.subject or a.subject == k:
                    print(k, x["name"], x["scope"], "推荐", *x["recommend"])
        return
    w = a.work
    if a.action == "resume":
        Run(w, agents(a)).execute()
        return
    if a.action == "run" and a.workflow == "benchmark":
        check(
            not any(
                [
                    a.strategies,
                    a.subjects,
                    a.combine,
                    a.refs,
                    a.profile,
                    a.level,
                    a.difficulty,
                    a.focus,
                    a.source,
                    a.catalog,
                    a.axes,
                    a.verifier,
                    a.extract,
                ]
            )
            and a.count == 1,
            "Benchmark uses only --statement, --mode, --hide, --language and run controls",
        )
        records = [read(path) for path in a.statement]
        job = benchmark.make_job(records, a.language, a.mode or "prove", a.hide)
        check(a.revisions >= 0, "revisions must be non-negative")
        config = agents(a)
        w.mkdir(parents=True)
        save(w / "plan.json", dict(job=job, revisions=a.revisions, records=records, hidden=a.hide))
        Run(w, config).execute()
        return
    if a.action == "run":
        check(
            not a.statement and a.mode is None and a.hide is None,
            "Use --workflow benchmark for theorem records",
        )
    if a.action in ("brief", "run"):
        check(a.count > 0, "count 必须为正")
        level, difficulty = PROFILES.get(a.profile, ("不限", "有实质推理难度"))
        if a.action == "run" and not a.strategies and a.workflow != "direct":
            a.strategies = [SHORTCUTS.get(a.workflow, "design")]
        job = brief(
            a.strategies,
            a.level or level,
            a.difficulty or difficulty,
            a.source.read_text(encoding="utf-8-sig") if a.source else "",
            a.focus,
            a.subjects,
            a.refs,
            a.combine,
            core.catalog(a.catalog),
        )
        job["language"] = a.language
        job["tasks"] = [dict(t) for _ in range(a.count) for t in job["tasks"]]
        print("本批题数", len(job["tasks"]))
        check(not w.exists(), "工作目录已存在，请另选目录")
        if a.action == "brief":
            w.mkdir(parents=True)
            save(w / "brief.json", job)
            print(w / "brief.json")
        else:
            check(a.revisions >= 0, "revisions must be non-negative")
            configure(job, a.workflow, read(a.axes) if a.axes else None, a.extract, a.verifier)
            config = agents(a)
            w.mkdir(parents=True)
            save(w / "plan.json", dict(job=job, revisions=a.revisions))
            Run(w, config).execute()
        return
    job, rows = read(w / "brief.json"), read(w / "draft.json")
    req = review_job(job, rows)
    if a.action == "audit":
        save(w / "audit.json", req)
        print(w / "audit.json")
    else:
        check(req == read(w / "audit.json"), "命题或策略在审题后改变，请重新审题")
        export(job, rows, read(w / "decisions.json"), w / "batch", a.author, a.reviewer)


def main():
    try:
        cli()
    except (ValueError, OSError, KeyError, IndexError, TypeError, EOFError) as exc:
        raise SystemExit(f"Question Lab: {exc}") from None
