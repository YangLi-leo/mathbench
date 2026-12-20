"""Import a labelled statement from a local TeX file or a pinned catalog entry."""

import hashlib
import json
import re
import urllib.parse
import urllib.request
from pathlib import Path

from .adapters import NoRedirect
from .core import catalog, check, nonempty, save

LIMIT = 8 * 1024 * 1024
KINDS = "theorem|lemma|proposition|corollary"
ENV = re.compile(
    r"\\begin\{(?P<kind>" + KINDS + r")\}\s*(?:\[[^\]]*\]\s*)?"
    r"\\label\{(?P<label>[^{}]+)\}(?P<body>.*?)\\end\{(?P=kind)\}",
    re.S,
)
BLOCKED = re.compile(
    r"\\(?:begin|end)\{(?:proof|abstract|"
    + KINDS
    + r")\}|\\(?:input|include|cite|label|ref|href|url)\b|https?://"
)


def digest(record):
    data = json.dumps(record, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(data.encode()).hexdigest()


def clean(text):
    # Only a small TeX subset. Preserve physical lines for provenance.
    return re.sub(r"(?<!\\)%[^\n]*", "", text)


def extract(raw, source, label, ranges=()):
    check(len(raw) <= LIMIT, "Source exceeds 8 MiB")
    text = clean(raw.decode("utf-8-sig").replace("\r\n", "\n"))
    matches = [m for m in ENV.finditer(text) if m["label"] == label]
    check(
        len(matches) == 1 and text.count("\\label{" + label + "}") == 1,
        "Expected one labelled theorem, lemma, proposition or corollary",
    )
    match = matches[0]
    start = text.count("\n", 0, match.start()) + 1
    stop = text.count("\n", 0, match.end()) + 1
    lines = text.split("\n")
    context = []
    previous = 0
    for span in ranges:
        check(re.fullmatch("[0-9]+-[0-9]+", span), "Use inclusive line ranges, e.g. 4-8")
        first, last = map(int, span.split("-"))
        check(
            previous < first <= last < start and last - first < 60,
            "Select short ordered definition ranges before the theorem",
        )
        context.append("\n".join(lines[first - 1 : last]).strip())
        previous = last
    body = match["body"].strip()
    record = dict(
        kind=match["kind"],
        statement=body,
        definitions=context,
        source=source,
        label=label,
        lines=[start, stop],
        definition_lines=list(ranges),
        file_sha256=hashlib.sha256(raw).hexdigest(),
    )
    record["sha256"] = digest(record)
    validate_record(record)
    return record


def validate_record(record):
    keys = {
        "kind",
        "statement",
        "definitions",
        "source",
        "label",
        "lines",
        "definition_lines",
        "file_sha256",
        "sha256",
    }
    check(
        isinstance(record, dict) and set(record) == keys,
        "Provide an extracted statement record, not a source summary",
    )
    payload = record.copy()
    fingerprint = payload.pop("sha256")
    check(digest(payload) == fingerprint, "Statement record changed. Re-import the original.")
    check(
        all(nonempty(record[k]) for k in ("kind", "source", "label", "statement", "file_sha256"))
        and re.fullmatch(KINDS, record["kind"])
        and re.fullmatch("[0-9a-f]{64}", record["file_sha256"]),
        "Missing statement or provenance",
    )
    check(
        isinstance(record["definitions"], list)
        and isinstance(record["definition_lines"], list)
        and len(record["definitions"]) == len(record["definition_lines"])
        and all(map(nonempty, record["definitions"]))
        and isinstance(record["lines"], list)
        and len(record["lines"]) == 2
        and all(type(n) is int for n in record["lines"])
        and 1 <= record["lines"][0] <= record["lines"][1],
        "Invalid definitions or lines",
    )
    for text in [record["statement"], *record["definitions"]]:
        check(
            not BLOCKED.search(text),
            "Remove proof, citation or unresolved reference from the selected text",
        )


def github_url(card, path):
    rev = card.get("commit", "")
    prefix = f"https://github.com/openai/math/blob/{rev}/"
    check(
        re.fullmatch("[0-9a-f]{40}", rev) and card["url"].startswith(prefix),
        "Require a pinned openai/math record",
    )
    base = urllib.parse.unquote(card["url"][len(prefix) :]).split("/")
    parts = [*base[:-1], *path.split("/")]
    check(
        len(base) >= 3
        and base[0] == "preprints"
        and path.endswith(".tex")
        and all(p not in {".", ".."} and re.fullmatch(r"[A-Za-z0-9_.() +-]+", p) for p in parts),
        "Unsafe TeX path",
    )
    return f"https://raw.githubusercontent.com/openai/math/{rev}/" + urllib.parse.quote(
        "/".join(parts)
    )


def import_tex(args):
    if args.tex:
        check(not (args.catalog or args.path), "Use --tex alone for a local source")
        source = args.tex.name
        with args.tex.open("rb") as f:
            raw = f.read(LIMIT + 1)
    else:
        check(args.catalog and args.path, "Use --catalog and --path with --id")
        card = catalog(args.catalog)[args.id]
        source = github_url(card, args.path)
        with urllib.request.build_opener(NoRedirect()).open(source, timeout=45) as f:
            raw = f.read(LIMIT + 1)
    record = extract(raw, source, args.label, args.context)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    save(args.out, record)
    print(args.out, record["lines"], record["sha256"])


def add_parser(sub):
    p = sub.add_parser(
        "import-tex", help="Extract a labelled theorem from a local or pinned TeX source"
    )
    group = p.add_mutually_exclusive_group(required=True)
    group.add_argument("--tex", type=Path)
    group.add_argument("--id")
    p.add_argument("--catalog", type=Path, action="append", default=[])
    p.add_argument("--path", help="TeX path relative to the manuscript PDF directory")
    p.add_argument("--label", required=True)
    p.add_argument(
        "--context",
        action="append",
        default=[],
        help="Definition line range before statement, e.g. 4-8",
    )
    p.add_argument("--out", required=True, type=Path)
