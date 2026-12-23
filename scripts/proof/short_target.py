"""Bind an exact answer to an independently reviewed short-answer target."""
import ast
import hashlib
import json
import re
from pathlib import Path

BANK = Path(__file__).resolve().parents[2] / "data" / "short_targets"


def fingerprint(item):
    return hashlib.sha256(json.dumps(item["statement"], sort_keys=True,
                                     ensure_ascii=False).encode()).hexdigest()


def header(row):
    ty = row["type"]
    prop = row["predicate"].strip()
    if ty not in ("ℕ", "ℤ", "ℚ", "ℝ", "ℂ") or not re.search(r"\banswer\b", prop):
        raise ValueError("Expected answer in a scalar predicate")
    if re.search(r'[\r\n#@\x60"\\]|--|/-|-/|\b(sorry|admit|by|axiom|theorem|lemma|def|instance|unsafe|macro|elab|syntax|import|set_option|partial|run_tac|initialize|notation|example|where|end|native_decide)\b', prop):
        raise ValueError("Only a single declarative term is allowed")
    return ("open scoped BigOperators Real ENNReal\nopen Set MeasureTheory Filter\n"
            f"noncomputable def MBTarget (answer : {ty}) : Prop := ({prop})")


def load(item):
    path = BANK / (item["id"] + ".json")
    if not path.exists():
        return None
    row = json.loads(path.read_text(encoding="utf8"))
    if (row["source"] != fingerprint(item) or row["status"] != "approved"
            or row["digest"] != hashlib.sha256(header(row).encode()).hexdigest()):
        return None
    return row


def bind(item, row, answer):
    """Translate the reviewed answer, never accept a solver-defined Lean RHS."""
    ty = row["type"]
    guards = []

    def term(n):
        if isinstance(n, ast.Constant) and type(n.value) is int:
            return f"({n.value} : {ty})"
        if isinstance(n, ast.UnaryOp) and isinstance(n.op, ast.USub) and ty != "ℕ":
            return f"(-{term(n.operand)})"
        if isinstance(n, ast.Name):
            if n.id == "pi" and ty in ("ℝ", "ℂ"):
                return f"(Real.pi : {ty})"
            if n.id == "I" and ty == "ℂ":
                return "Complex.I"
        if isinstance(n, ast.BinOp):
            a = term(n.left)
            if isinstance(n.op, ast.Pow) and isinstance(n.right, ast.Constant) and type(n.right.value) is int:
                return f"({a} ^ ({n.right.value} : ℕ))"
            b = term(n.right)
            if isinstance(n.op, ast.Sub) and ty == "ℕ":
                guards.append(f"{b} ≤ {a}")
            if isinstance(n.op, ast.Div):
                if ty in ("ℕ", "ℤ"):
                    raise ValueError("write integer answers as integers")
                guards.append(f"{b} ≠ 0")
            op = {ast.Add: "+", ast.Sub: "-", ast.Mult: "*", ast.Div: "/"}.get(type(n.op))
            if op:
                return f"({a} {op} {b})"
        if (ty == "ℝ" and isinstance(n, ast.Call) and isinstance(n.func, ast.Name)
                and len(n.args) == 1 and not n.keywords):
            fn = n.func.id
            if fn in ("sqrt", "log", "exp", "sin", "cos", "atan", "Abs"):
                arg = term(n.args[0])
                if fn in ("sqrt", "log"):
                    guards.append(f"0 {'≤' if fn == 'sqrt' else '<'} {arg}")
                name = {"atan": "Real.arctan", "Abs": "abs"}.get(fn, "Real." + fn)
                return f"({name} {arg})"
        raise ValueError("unsupported exact expression")

    if not re.fullmatch(r"[a-zA-Z0-9+*/(),. -]+", answer) or "//" in answer:
        raise ValueError("invalid answer syntax")
    try:
        expr = term(ast.parse(answer, mode="eval").body)
    except SyntaxError as exc:
        raise ValueError("invalid answer syntax") from exc
    context = header(row) + f"\nnoncomputable def MBAnswer : {ty} := {expr}"
    goal = " ∧ ".join(guards + ["MBTarget MBAnswer"])
    return dict(item, type="formal_proof", statement=[
        dict(kind="code", label="Definitions", text=context),
        dict(kind="code", label="Theorem", text="theorem mb_solution : " + goal)])
