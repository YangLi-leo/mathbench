"""Lean 4 environment: compile submissions against the official MathBench setup.

Toolchain: leanprover/lean4:v4.34.0-rc1, Mathlib 9b397f5 (as stated in the
benchmark's common Lean instruction). The Mathlib checkout under lean/mathlib4
is used as the workspace so that `lake env lean` sees exactly the pinned
dependencies and prebuilt cache.
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import time
import urllib.parse
import urllib.request
from pathlib import Path

from .store import ROOT, kind_of

LEAN_DIR = ROOT / "lean"
MATHLIB_DIR = Path(os.environ.get("MB_MATHLIB_DIR") or LEAN_DIR / "mathlib4").resolve()
ELAN_BIN = Path.home() / ".elan" / "bin"
LEAN_TIMEOUT = 300
STANDARD_AXIOMS = {"propext", "Classical.choice", "Quot.sound"}

FORBIDDEN_WORDS = [
    "sorry",
    "admit",
    "axiom",
    "native_decide",
    "implemented_by",
    "extern",
    "unsafe",
    "notation",
    "macro",
    "macro_rules",
    "syntax",
    "elab",
    "elab_rules",
    "import",
]
ALLOWED_SET_OPTIONS = {"maxHeartbeats", "maxRecDepth", "synthInstance.maxHeartbeats"}

MSG_RE = re.compile(
    r"^(?P<file>.+?):(?P<line>\d+):(?P<col>\d+): (?P<sev>error|warning|info)(?:\([^)]*\))?: (?P<msg>.*)$"
)
DECL_RE = re.compile(
    r"(?m)^[ \t]*(?:@\[[^\]]*\]\s*)?(?:private\s+|protected\s+|noncomputable\s|partial\s)*"
    r"(?P<kw>theorem|lemma)\s+(?P<name>[^\s({:\[]+)"
)
FENCE_RE = re.compile(r"```[ \t]*(?:lean4?)?[ \t]*\r?\n(.*?)```", re.S)


class SubmissionError(ValueError):
    pass


def available() -> tuple[bool, str]:
    if not MATHLIB_DIR.exists():
        return False, "lean/mathlib4 is missing - run: powershell -File scripts/setup_lean.ps1"
    lake = ELAN_BIN / "lake.exe"
    if not lake.exists() and not (ELAN_BIN / "lake").exists():
        return False, f"lake not found in {ELAN_BIN} - run scripts/setup_lean.ps1"
    return True, "ok"


def lean_env() -> dict:
    env = {k: v for k, v in os.environ.items() if not k.upper().startswith("MB_")}
    if ELAN_BIN.exists():
        env["PATH"] = f"{ELAN_BIN}{os.pathsep}{env.get('PATH', '')}"
    return env


# --- item structure ---------------------------------------------------------
def lean_parts(item: dict) -> tuple[list[str], str]:
    """Return (context code blocks, theorem declaration text) of a Lean item."""
    context: list[str] = []
    theorem: str | None = None
    for part in item.get("statement", []):
        label = (part.get("label") or "").lower()
        text = part.get("text") or ""
        if "theorem" in label:
            theorem = text
        elif part.get("kind") == "code":
            context.append(text)
    if theorem is None:
        raise ValueError(f"item {item['id']}: no theorem part found")
    return context, theorem


def header_for(item: dict) -> str:
    context, _ = lean_parts(item)
    return "\n\n".join(["import Mathlib", *context]) + "\n"


def theorem_name(item: dict) -> str:
    _, theorem = lean_parts(item)
    match = re.search(r"\b(?:theorem|lemma)\s+([^\s({:\[]+)", theorem)
    if not match:
        raise ValueError(f"item {item['id']}: cannot parse theorem name")
    return match.group(1)


def theorem_decl(item: dict) -> str:
    _, theorem = lean_parts(item)
    return theorem.strip()


def needs_commit_check(item: dict) -> bool:
    return "ProveOrDisprove" in theorem_decl(item)


# --- text helpers -----------------------------------------------------------
def strip_comments_and_strings(text: str) -> str:
    out: list[str] = []
    i, n = 0, len(text)
    while i < n:
        if text.startswith("--", i):
            j = text.find("\n", i)
            i = n if j == -1 else j
            continue
        if text.startswith("/-", i):
            j = text.find("-/", i + 2)
            i = n if j == -1 else j + 2
            continue
        if text[i] == '"':
            i += 1
            while i < n:
                if text[i] == "\\":
                    i += 2
                    continue
                if text[i] == '"':
                    i += 1
                    break
                i += 1
            out.append(' "" ')
            continue
        out.append(text[i])
        i += 1
    return "".join(out)


def forbidden_hits(text: str) -> list[str]:
    code = strip_comments_and_strings(text)
    hits: set[str] = set()
    for word in FORBIDDEN_WORDS:
        if re.search(rf"(?<![\w.]){re.escape(word)}(?![\w])", code):
            hits.add(word)
    for match in re.finditer(r"(?m)^[ \t]*(namespace|end)\b", code):
        hits.add(f"{match.group(1)} line")
    for match in re.finditer(r"\bset_option\s+([A-Za-z0-9_.]+)", code):
        if match.group(1) not in ALLOWED_SET_OPTIONS:
            hits.add(f"set_option {match.group(1)}")
    return sorted(hits)


def count_sorry(text: str) -> int:
    code = strip_comments_and_strings(text)
    return len(re.findall(r"(?<![\w.])(?:sorry|admit)(?![\w])", code))


def find_top_level_assign(text: str) -> int | None:
    depth = 0
    i, n = 0, len(text)
    while i < n:
        ch = text[i]
        if text.startswith("--", i):
            j = text.find("\n", i)
            i = n if j == -1 else j + 1
            continue
        if text.startswith("/-", i):
            j = text.find("-/", i + 2)
            i = n if j == -1 else j + 2
            continue
        if ch == '"':
            i += 1
            while i < n:
                if text[i] == "\\":
                    i += 2
                    continue
                if text[i] == '"':
                    i += 1
                    break
                i += 1
            continue
        if ch in "([{":
            depth += 1
        elif ch in ")]}":
            depth -= 1
        elif ch == ":" and text.startswith(":=", i) and depth == 0:
            return i
        i += 1
    return None


def _find_statement_end(rest: str, official_tail: str) -> int | None:
    """Locate the official statement inside the submission, ignoring whitespace."""
    tokens = official_tail.split()
    if not tokens:
        return None
    pattern = r"\s+".join(re.escape(token) for token in tokens)
    match = re.search(pattern, rest, re.S)
    return match.end() if match else None


def split_submission(block: str, name: str, official_decl: str | None = None) -> tuple[str, str]:
    """Split a submitted code block into (helper lemmas, proof of the theorem).

    Some official statements contain top-level `let ... := ...`, so the proof
    separator is located after the official statement when it can be found.
    """
    pattern = re.compile(
        rf"(?m)^[ \t]*(?:@\[[^\]]*\]\s*)?(?:private\s+|protected\s+|noncomputable\s|partial\s)*"
        rf"(?:theorem|lemma)\s+{re.escape(name)}(?![\w])"
    )
    matches = list(pattern.finditer(block))
    if not matches:
        raise SubmissionError(f"no declaration of theorem '{name}' in the submitted block")
    match = matches[-1]
    helpers = block[: match.start()]
    rest = block[match.end() :]

    if official_decl:
        tail = re.sub(
            rf"^\s*(?:theorem|lemma)\s+{re.escape(name)}\b", "", official_decl, count=1
        )
        end = _find_statement_end(rest, tail)
        if end is not None:
            separator = rest.find(":=", end)
            if separator == -1:
                raise SubmissionError("no ':=' proof after the theorem statement")
            return helpers, rest[separator + 2 :]
        if ":=" in tail:
            raise SubmissionError(
                "the official statement could not be located in the submission and it "
                "contains ':=' inside, so the proof separator is ambiguous"
            )

    index = find_top_level_assign(rest)
    if index is None:
        raise SubmissionError("the theorem declaration has no ':=' proof")
    return helpers, rest[index + 2 :]


def declared_theorems(text: str) -> list[str]:
    return [m.group("name") for m in DECL_RE.finditer(text)]


def extract_final_block(response: str) -> tuple[str | None, dict]:
    blocks = list(FENCE_RE.finditer(response or ""))
    if not blocks:
        return None, {"blocks": 0, "trailing": False}
    last = blocks[-1]
    trailing = bool((response or "")[last.end() :].strip())
    return last.group(1), {"blocks": len(blocks), "trailing": trailing}


# --- compilation ------------------------------------------------------------
def lake_executable() -> str:
    """Absolute path to lake; Windows does not use the child env PATH for lookup."""
    for name in ("lake.exe", "lake"):
        candidate = ELAN_BIN / name
        if candidate.exists():
            return str(candidate)
    return "lake"


def run_lean_file(path: Path, timeout: int = LEAN_TIMEOUT) -> dict:
    ok, message = available()
    if not ok:
        raise RuntimeError(message)
    started = time.time()
    timed_out = False
    try:
        proc = subprocess.run(
            [lake_executable(), "env", "lean", str(path)],
            cwd=str(MATHLIB_DIR),
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            timeout=timeout,
            env=lean_env(),
        )
        stdout, stderr, exit_code = proc.stdout, proc.stderr, proc.returncode
    except subprocess.TimeoutExpired as exc:
        timed_out = True
        stdout = exc.stdout if isinstance(exc.stdout, str) else (exc.stdout or b"").decode("utf-8", "replace")
        stderr = exc.stderr if isinstance(exc.stderr, str) else (exc.stderr or b"").decode("utf-8", "replace")
        exit_code = -1
    seconds = round(time.time() - started, 2)
    return parse_output(stdout + stderr, exit_code, seconds, timed_out)


def parse_output(text: str, exit_code: int, seconds: float, timed_out: bool) -> dict:
    messages: list[dict] = []
    current: dict | None = None
    for raw in text.splitlines():
        match = MSG_RE.match(raw)
        if match:
            current = {
                "file": match.group("file"),
                "line": int(match.group("line")),
                "col": int(match.group("col")),
                "severity": match.group("sev"),
                "message": match.group("msg"),
                "extra": [],
            }
            messages.append(current)
        elif current is not None and raw.strip():
            current["extra"].append(raw.rstrip())
    axioms: dict[str, list[str]] = {}
    for match in re.finditer(r"'([^']+)' depends on axioms: \[([^\]]*)\]", text):
        axioms[match.group(1)] = [a.strip() for a in match.group(2).split(",") if a.strip()]
    for match in re.finditer(r"'([^']+)' does not depend on any axioms", text):
        axioms[match.group(1)] = []
    commit = None
    match = re.search(r"MB_COMMIT (ok|fail|unknown)", text)
    if match:
        commit = match.group(1)
    return {
        "exit_code": exit_code,
        "timed_out": timed_out,
        "seconds": seconds,
        "messages": messages,
        "errors": [m for m in messages if m["severity"] == "error"],
        "warnings": [m for m in messages if m["severity"] == "warning"],
        "info": [m for m in messages if m["severity"] == "info"],
        "axioms": axioms,
        "commit": commit,
        "raw": text,
    }


def _write_and_run(body: str, workdir: Path, prefix: str, timeout: int) -> dict:
    target_dir = workdir / "lean"
    target_dir.mkdir(parents=True, exist_ok=True)
    path = target_dir / f"{prefix}_{int(time.time() * 1000)}.lean"
    path.write_text(body, encoding="utf-8")
    result = run_lean_file(path, timeout=timeout)
    result["file"] = str(path)
    return result


def _format_messages(messages: list[dict], start_line: int, appended_start: int) -> list[str]:
    lines: list[str] = []
    for message in messages:
        relative = message["line"] - start_line + 1
        if message["line"] >= appended_start:
            where = "harness block"
        elif relative < 1:
            where = "fixed header"
        else:
            where = f"line {relative}"
        lines.append(f"  {where}: {message['message']}")
        for extra in message["extra"][:12]:
            lines.append(f"      {extra.strip()}")
    return lines


def compile_check(item: dict, text: str, *, workdir: Path, timeout: int = LEAN_TIMEOUT) -> dict:
    """The official `lean_check(text)` tool: header + text, with axioms printed."""
    header = header_for(item)
    prefix = header if header.endswith("\n") else header + "\n"
    names = declared_theorems(text)
    tail = "\n".join(f"#print axioms {n}" for n in names)
    body = f"{prefix}\n{text.rstrip()}\n\n{tail}\n"
    start_line = prefix.count("\n") + 2
    appended_start = body[: body.rindex("\n" + tail)].count("\n") + 2
    result = _write_and_run(body, workdir, "check", timeout)

    errors = [m for m in result["errors"] if m["line"] < appended_start]
    appended_errors = [m for m in result["errors"] if m["line"] >= appended_start]
    info_lines = [f"  {m['message']}" for m in result["info"] if m["line"] < appended_start]
    for message in result["info"]:
        if message["line"] < appended_start:
            for extra in message["extra"][:6]:
                info_lines.append(f"      {extra.strip()}")

    sorry_text = count_sorry(text)
    sorry_ax = any("sorryAx" in ax for ax in result["axioms"].values())
    out: list[str] = []
    status = "ok" if result["exit_code"] == 0 and not errors and not result["timed_out"] else "failed"
    out.append(f"compile: {status} (exit {result['exit_code']}, {result['seconds']}s)")
    if result["timed_out"]:
        out.append(f"timed out after {timeout}s")
    if errors:
        out.append(f"errors ({len(errors)}):")
        out.extend(_format_messages(errors, start_line, appended_start))
    if appended_errors:
        out.append(f"note: {len(appended_errors)} error(s) in the harness axiom-printing block (ignored)")
    out.append(f"sorry: {sorry_text}" + (" (sorryAx present in axioms)" if sorry_ax else ""))
    if result["axioms"]:
        out.append("axioms:")
        for name, axs in result["axioms"].items():
            out.append(f"  {name}: [{', '.join(axs)}]")
    if info_lines:
        out.append("info output:")
        out.extend(info_lines[:80])
    result["text"] = "\n".join(out)
    result["ok"] = status == "ok"
    result["start_line"] = start_line
    result["appended_start"] = appended_start
    return result


def lean_check(item: dict, text: str, *, workdir: Path, timeout: int = LEAN_TIMEOUT) -> dict:
    if kind_of(item) != "lean":
        return {"ok": False, "text": "lean_check is only available for Lean items"}
    return compile_check(item, text, workdir=workdir, timeout=timeout)


# --- search -----------------------------------------------------------------
def _search_local(item: dict, query: str, limit: int = 20) -> dict:
    lines: list[str] = []
    haystack = "\n".join(part.get("text", "") for part in item.get("statement", []))
    for number, line in enumerate(haystack.splitlines(), 1):
        if query.lower() in line.lower():
            lines.append(f"  [problem context:{number}] {line.strip()[:200]}")
            if len(lines) >= limit:
                break
    if len(lines) < limit:
        try:
            proc = subprocess.run(
                ["git", "grep", "-n", "-i", "-F", "-m", "2", "-e", query, "--", "Mathlib"],
                cwd=str(MATHLIB_DIR),
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=60,
                env=lean_env(),
            )
            for raw in proc.stdout.splitlines():
                if len(lines) >= limit:
                    break
                lines.append(f"  {raw.strip()[:220]}")
        except Exception as exc:  # noqa: BLE001
            lines.append(f"  (local Mathlib grep failed: {exc})")
    if not lines:
        return {"ok": True, "text": f"no local matches for {query!r}"}
    return {"ok": True, "text": f"local matches for {query!r} (showing {len(lines)}):\n" + "\n".join(lines)}


def _format_remote_hits(data, limit: int) -> str:
    hits = data
    if isinstance(data, dict):
        for key in ("hits", "results", "items"):
            if isinstance(data.get(key), list):
                hits = data[key]
                break
        else:
            return json.dumps(data, ensure_ascii=False)[:2000]
    if not isinstance(hits, list):
        return str(data)[:2000]
    out = []
    for hit in hits[:limit]:
        if isinstance(hit, dict):
            name = hit.get("name") or hit.get("decl") or hit.get("id") or "?"
            kind = hit.get("kind") or ""
            module = hit.get("module") or ""
            type_text = hit.get("type") or hit.get("statement") or ""
            piece = f"  {name}"
            if kind:
                piece += f" [{kind}]"
            if module:
                piece += f" ({module})"
            if type_text:
                piece += f" : {str(type_text)[:160]}"
            out.append(piece)
        else:
            out.append(f"  {str(hit)[:200]}")
    return "\n".join(out) if out else "no hits"


def lean_search(item: dict, query: str, src: str = "local", limit: int = 20) -> dict:
    if not query:
        return {"ok": False, "text": "empty query"}
    if src == "local":
        return _search_local(item, query, limit)
    if src == "leansearch":
        url = "https://leansearch.net/api/search?" + urllib.parse.urlencode({"query": query, "page": 0})
    elif src == "loogle":
        url = "https://loogle.lean-lang.org/json?" + urllib.parse.urlencode({"q": query})
    else:
        return {"ok": False, "text": f"unknown src '{src}' (use local, leansearch or loogle)"}
    try:
        request = urllib.request.Request(url, headers={"User-Agent": "mathbench-local-harness/1.0"})
        with urllib.request.urlopen(request, timeout=45) as resp:
            data = json.loads(resp.read().decode("utf-8", "replace"))
    except Exception as exc:  # noqa: BLE001
        return {"ok": False, "text": f"{src} search failed: {exc}"}
    return {"ok": True, "text": f"{src} results for {query!r}:\n" + _format_remote_hits(data, limit)}
