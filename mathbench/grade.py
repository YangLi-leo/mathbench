"""Grading: short-answer format validation and Lean compilation checks.

Short-answer keys are not published by MathBench (only salted SHA-256
commitments), so this module can validate the *format* of an answer but cannot
decide correctness. Lean items are graded exactly: the submission must compile
with 0 errors, 0 sorry, and only the standard axioms.
"""

from __future__ import annotations

import re
from pathlib import Path

from . import leanenv
from .store import kind_of

FINAL_RE = re.compile(r"(?m)^[ \t]*FINAL ANSWER:[ \t]*(.*)$")
FLOAT_RE = re.compile(r"(?<![\w.])(?:\d+\.\d*|\.\d+)(?:[eE][-+]?\d+)?|(?<![\w.])\d+[eE][-+]?\d+")

ALLOWED_NAMES = {
    # numbers and operations
    "Rational", "sqrt", "I", "Abs", "re", "im",
    # constants
    "pi", "E", "Catalan", "EulerGamma", "Glaisher",
    # elementary functions
    "exp", "log", "sin", "cos", "tan", "cot", "sec", "csc",
    "asin", "acos", "atan", "acot", "asec", "acsc",
    "sinh", "cosh", "tanh", "coth", "sech", "csch",
    "asinh", "acosh", "atanh", "acoth", "asech", "acsch",
    # special functions
    "gamma", "zeta", "zeta_prime", "zeta_deriv", "polylog",
    "elliptic_k", "elliptic_e", "elliptic_pi", "elliptic_f",
    "hyper", "meijerg",
    # closed list
    "besselj", "bessely", "besseli", "besselk",
    "erf", "erfc", "erfi", "polygamma", "LambertW",
    # L-functions (value / derivative at an explicit s)
    "L",
}
NAME_RE = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")
L_FUNCTION_RE = re.compile(r"\bL'?\s*\(")

SUBSCRIPT_DIGITS = str.maketrans("₀₁₂₃₄₅₆₇₈₉", "0123456789")
GIVEN_CONST_RE = re.compile(
    r"(?<![A-Za-z0-9_.])([A-Za-z_][A-Za-z0-9_]*)\s*=\s*([-+]?\d+(?:\.\d+)?(?:[eE][-+]?\d+)?)"
)
GIVEN_MIN_DIGITS = 15


def _significant_digits(literal: str) -> int:
    mantissa = re.split(r"[eE]", literal, maxsplit=1)[0]
    return len(re.sub(r"\D", "", mantissa).lstrip("0"))


def given_symbols(item: dict) -> set[str]:
    """Names the problem statement itself fixes to a high-precision constant.

    Some statements hand out constants such as H0 = -2.6917... and ask for the
    answer in terms of them; the official grader accepts those symbols, so the
    format check must not report them as undefined. Only definitions that look
    like given constants count: at least GIVEN_MIN_DIGITS significant digits, or
    a decimal immediately truncated by an ellipsis. Dummy variables such as
    "for k = 1, 2, ..." stay undefined.
    """
    text = "\n".join(part.get("text", "") for part in item.get("statement", []))
    text = text.translate(SUBSCRIPT_DIGITS)
    names: set[str] = set()
    for match in GIVEN_CONST_RE.finditer(text):
        name, literal = match.group(1), match.group(2)
        tail = text[match.end() : match.end() + 3]
        truncated = tail.startswith("…") or tail.startswith("...")
        if _significant_digits(literal) >= GIVEN_MIN_DIGITS or (truncated and "." in literal):
            for prefix in ("Let", "let"):
                if name.startswith(prefix) and len(name) > len(prefix):
                    name = name[len(prefix) :]
                    break
            names.add(name)
    return names


def extract_final_answer(response: str) -> tuple[str | None, dict]:
    matches = list(FINAL_RE.finditer(response or ""))
    if not matches:
        return None, {"count": 0, "trailing": False}
    last = matches[-1]
    trailing = bool((response or "")[last.end() :].strip())
    return last.group(1).strip(), {"count": len(matches), "trailing": trailing}


def _names_in(answer: str) -> set[str]:
    return set(NAME_RE.findall(answer))


def grade_short(item: dict, response: str) -> dict:
    """Validate the answer format against the benchmark's closed-form conventions."""
    answer, meta = extract_final_answer(response or "")
    checks: dict[str, bool] = {}
    notes: list[str] = []
    if answer is None:
        return {
            "kind": "short",
            "verdict": "no-answer",
            "format_valid": False,
            "score": None,
            "correct": None,
            "answer": None,
            "checks": {"final_answer_line": False},
            "notes": ["no 'FINAL ANSWER: <answer>' line in the response"],
        }

    checks["final_answer_line"] = True
    if meta["count"] > 1:
        notes.append(f"{meta['count']} FINAL ANSWER lines found; the last one is used")
    if meta["trailing"]:
        notes.append("content follows the FINAL ANSWER line (the rules say nothing may follow it)")

    expression = answer
    definition = re.match(r"^([A-Za-z_][A-Za-z0-9_]*)\s*=\s*(.+)$", answer)
    if definition:
        notes.append(f"symbol '{definition.group(1)}' defined on the FINAL ANSWER line")
        expression = definition.group(2)

    checks["single_expression"] = not any(
        token in expression for token in (";", "\n", "=")
    ) or bool(definition)
    if not checks["single_expression"]:
        notes.append("the answer is not a single expression")

    special = bool(L_FUNCTION_RE.search(expression))
    if special:
        notes.append("L-function form detected; plain sympy parsing is skipped")

    given = given_symbols(item)
    names = _names_in(expression)
    unknown = sorted(n for n in names if n not in ALLOWED_NAMES and n not in given)
    checks["vocabulary_ok"] = not unknown
    if unknown:
        notes.append(f"names outside the allowed vocabulary: {', '.join(unknown)}")
    used_given = sorted(n for n in names if n in given)
    if used_given:
        notes.append(f"symbols fixed by the problem statement: {', '.join(used_given)}")

    checks["no_decimal"] = not FLOAT_RE.search(expression)
    if not checks["no_decimal"]:
        notes.append("decimal / floating-point literal found (a decimal approximation alone scores 0)")

    parsed_ok = False
    normalized = None
    if not special:
        try:
            import sympy
            from sympy.parsing.sympy_parser import parse_expr, standard_transformations

            local_dict: dict = {}
            for name in ALLOWED_NAMES:
                if not hasattr(sympy, name):
                    local_dict[name] = sympy.Function(name)
            for name in given:
                if name not in ALLOWED_NAMES:
                    local_dict[name] = sympy.Symbol(name)
            expr = parse_expr(
                expression,
                local_dict=local_dict,
                transformations=standard_transformations,
                evaluate=True,
            )
            parsed_ok = True
            normalized = str(expr)
            bad_nodes = []
            float_nodes = []
            for node in sympy.preorder_traversal(expr):
                if isinstance(node, sympy.Float):
                    float_nodes.append("Float")
                elif isinstance(
                    node,
                    (
                        sympy.Integral,
                        sympy.Sum,
                        sympy.Product,
                        sympy.Limit,
                        sympy.Derivative,
                    ),
                ):
                    bad_nodes.append(type(node).__name__)
                elif type(node).__name__ in {"RootOf", "CRootOf"}:
                    bad_nodes.append(type(node).__name__)
            checks["no_unevaluated"] = not bad_nodes
            if bad_nodes:
                notes.append(f"unevaluated / implicit constructs: {', '.join(sorted(set(bad_nodes)))}")
            if float_nodes:
                notes.append("decimal literal parsed as a Float (a decimal approximation alone scores 0)")
            free = sorted(
                str(s) for s in getattr(expr, "free_symbols", set()) if str(s) not in given
            )
            checks["no_free_symbols"] = not free
            if free:
                notes.append(f"undefined symbols: {', '.join(free)}")
            if expr in (sympy.oo, -sympy.oo, sympy.zoo, sympy.nan):
                checks["no_free_symbols"] = False
                notes.append("infinite or undefined value")
        except Exception as exc:  # noqa: BLE001
            notes.append(f"sympy could not parse the answer: {exc}")
            checks["parses"] = False
    checks["parses"] = parsed_ok or special

    required = [
        "final_answer_line",
        "single_expression",
        "vocabulary_ok",
        "no_decimal",
        "parses",
    ]
    if not special:
        required += [key for key in ("no_unevaluated", "no_free_symbols") if key in checks]
    format_valid = all(checks.get(key, True) for key in required)

    return {
        "kind": "short",
        "verdict": "format-ok" if format_valid else "format-invalid",
        "format_valid": format_valid,
        "score": None,
        "correct": None,
        "answer": answer,
        "normalized": normalized,
        "given_symbols": sorted(given),
        "checks": checks,
        "notes": notes,
    }


def grade_lean(item: dict, response: str, *, workdir: Path, timeout: int = leanenv.LEAN_TIMEOUT) -> dict:
    """Grade a Lean submission exactly as the benchmark does (compile-based)."""
    block, meta = leanenv.extract_final_block(response or "")
    if block is None:
        return {
            "kind": "lean",
            "verdict": "no-submission",
            "format_valid": False,
            "score": 0,
            "correct": False,
            "checks": {"final_block": False},
            "notes": ["no fenced ```lean block in the response"],
        }

    checks: dict[str, bool] = {"final_block": True}
    notes: list[str] = []
    if meta["blocks"] > 1:
        notes.append(f"{meta['blocks']} fenced lean blocks found; the last one is graded")
    if meta["trailing"]:
        notes.append("content follows the final code block (the rules say nothing may follow it)")

    hits = leanenv.forbidden_hits(block)
    checks["no_forbidden"] = not hits
    if hits:
        notes.append(f"forbidden constructs: {', '.join(hits)}")

    name = leanenv.theorem_name(item)
    try:
        helpers, proof = leanenv.split_submission(block, name, leanenv.theorem_decl(item))
    except leanenv.SubmissionError as exc:
        return {
            "kind": "lean",
            "verdict": "invalid-submission",
            "format_valid": False,
            "score": 0,
            "correct": False,
            "checks": checks,
            "notes": notes + [str(exc)],
        }

    header = leanenv.header_for(item)
    prefix = header if header.endswith("\n") else header + "\n"
    submission = f"{helpers.rstrip()}\n\n{leanenv.theorem_decl(item)} := {proof.strip()}\n"
    appended_lines: list[str] = [f"#print axioms {name}"]
    if leanenv.needs_commit_check(item):
        template = (Path(__file__).parent / "lean_commit_check.lean").read_text(encoding="utf-8")
        appended_lines.append(template.replace("__THM_NAME__", name).rstrip())
    body = prefix + "\n" + submission + "\n" + "\n".join(appended_lines) + "\n"
    start_line = prefix.count("\n") + 2
    appended_start = body[: body.rindex("\n" + appended_lines[0])].count("\n") + 2

    try:
        result = leanenv._write_and_run(body, workdir, "grade", timeout)
    except RuntimeError as exc:
        return {
            "kind": "lean",
            "verdict": "env-unavailable",
            "format_valid": None,
            "score": None,
            "correct": None,
            "checks": checks,
            "notes": notes + [str(exc)],
        }

    errors = [m for m in result["errors"] if m["line"] < appended_start]
    harness_errors = [m for m in result["errors"] if m["line"] >= appended_start]
    checks["compiles"] = not result["timed_out"] and not errors
    if result["exit_code"] != 0 and not errors and not harness_errors:
        checks["compiles"] = False
        notes.append(f"lean exited with code {result['exit_code']} without a reported error")
    if result["timed_out"]:
        notes.append(f"compilation timed out after {timeout}s")
    if errors:
        notes.append(f"{len(errors)} compile error(s)")
    if harness_errors:
        notes.append(f"{len(harness_errors)} error(s) inside the harness check block (not counted)")

    sorry_text = leanenv.count_sorry(block)
    theorem_axioms = result["axioms"].get(name)
    sorry_ax = bool(theorem_axioms and "sorryAx" in theorem_axioms) or any(
        "sorryAx" in axs for axs in result["axioms"].values()
    )
    checks["no_sorry"] = sorry_text == 0 and not sorry_ax
    if not checks["no_sorry"]:
        notes.append(f"sorry present (textual: {sorry_text}, sorryAx: {sorry_ax})")

    undetermined: list[str] = []
    if theorem_axioms is None:
        undetermined.append("axioms")
        notes.append(f"could not read #print axioms for '{name}'")
    else:
        checks["standard_axioms"] = set(theorem_axioms) <= leanenv.STANDARD_AXIOMS
        if not checks["standard_axioms"]:
            notes.append(
                f"non-standard axioms: {', '.join(sorted(set(theorem_axioms) - leanenv.STANDARD_AXIOMS))}"
            )

    commit = None
    if leanenv.needs_commit_check(item):
        commit = result["commit"]
        if commit == "ok":
            checks["commits"] = True
        elif commit == "fail":
            checks["commits"] = False
            notes.append("the proof does not commit to one side (constructor must be applied at the top level)")
        else:
            undetermined.append("commit")
            notes.append("commit check could not be evaluated")

    payload = {
        "kind": "lean",
        "format_valid": True,
        "checks": checks,
        "notes": notes,
        "theorem": name,
        "axioms": theorem_axioms,
        "commit": commit,
        "errors": [
            {
                "line": m["line"] - start_line + 1,
                "message": m["message"],
                "extra": m["extra"][:6],
            }
            for m in errors[:20]
        ],
        "seconds": result["seconds"],
        "compile_file": result.get("file"),
    }
    if undetermined:
        notes.append(
            "the harness could not evaluate "
            + ", ".join(undetermined)
            + "; the item is not counted as passed"
        )
        payload.update({"verdict": "undetermined", "score": None, "correct": None})
        return payload
    score = 1 if all(checks.values()) else 0
    payload.update({"verdict": "pass" if score == 1 else "fail", "score": score, "correct": bool(score)})
    return payload


def is_verifier_item(item: dict) -> bool:
    return "verifier" in (item.get("grade_text") or "").lower()


def _check_short_proof(response: str, result: dict) -> bool:
    """Check the submission structure. A proof body still needs mathematical review."""
    final_line = FINAL_RE.search(response)
    before_answer = response[: final_line.start()] if final_line else response
    heading, _, body = before_answer.strip().partition("\n")
    notes = result["notes"]

    if heading.strip() == "INCOMPLETE PROOF:":
        result.update(proof_status="incomplete", verdict="incomplete-proof", format_valid=False)
        notes.append("the response declares an unresolved proof step")
        return False

    proof_present = heading.strip() == "PROOF:" and bool(body.strip())
    result["proof_status"] = "unreviewed" if proof_present else "missing"
    if not result["answer"]:
        result.update(verdict="no-answer", format_valid=False)
        return False
    if not proof_present:
        result.update(verdict="no-proof", format_valid=False)
        notes.append("a nonempty PROOF section is required before the final answer")
        return False

    _, meta = extract_final_answer(response)
    if meta["count"] != 1 or meta["trailing"]:
        result.update(verdict="format-invalid", format_valid=False)
        return False
    return True


def grade_item(item: dict, response: str, *, workdir: Path, require_proof: bool = False) -> dict:
    if kind_of(item) == "lean":
        return grade_lean(item, response, workdir=workdir)
    result = grade_short(item, response)
    if require_proof and not _check_short_proof(response or "", result):
        return result
    if is_verifier_item(item):
        result.update(
            {
                "verdict": "verifier-required",
                "format_valid": None,
                "checks": result.get("checks", {}),
                "notes": (result.get("notes") or [])
                + [
                    "this item is graded by the site's verifier program, which is not "
                    "published; the answer is recorded but cannot be judged locally"
                ],
            }
        )
    return result
