"""Small, data-only verifiers. No submitted source code is executed."""

import json
import re
from decimal import Decimal, DecimalException, localcontext
from fractions import Fraction
from itertools import combinations

from .core import check, nonempty


def fields(obj, names):
    check(isinstance(obj, dict) and set(obj) == set(names.split()), "Expected " + names)


def size(n, low=1, high=128):
    check(type(n) is int and low <= n <= high, f"Expected integer in [{low},{high}]")
    return n


def array(xs, n=None, limit=256):
    check(isinstance(xs, list) and 0 < len(xs) <= limit, "Invalid array length")
    check(n is None or len(xs) == n, "Shape mismatch")
    return xs


def rational(x):
    check(
        type(x) in (int, str)
        and len(str(x)) <= 100
        and re.fullmatch(r"-?[0-9]+(?:/[1-9][0-9]*|\.[0-9]+)?", str(x)),
        "Expected rational",
    )
    return Fraction(x)


def vector(xs, n=None):
    return [rational(v) for v in array(xs, n)]


def dot(a, b):
    return sum(x * y for x, y in zip(a, b, strict=True))


def expression(tree, depth=0):
    check(depth < 20, "Expression too deep")
    if type(tree) is int:
        return Decimal(size(tree, -1000, 1000))
    op, *args = array(tree, limit=3)
    unary = {"sqrt": Decimal.sqrt, "ln": Decimal.ln, "exp": Decimal.exp}
    binary = {
        "+": Decimal.__add__,
        "-": Decimal.__sub__,
        "*": Decimal.__mul__,
        "/": Decimal.__truediv__,
    }
    if isinstance(op, str) and op in unary and len(args) == 1:
        value = unary[op](expression(args[0], depth + 1))
    else:
        check(isinstance(op, str) and op in binary and len(args) == 2, "Invalid operation")
        value = binary[op](*(expression(a, depth + 1) for a in args))
    check(value.is_finite() and abs(value.adjusted()) <= 1000, "Out of range")
    return value


def match(a, b, digits):
    return abs(a - b) <= Decimal(10) ** (-digits) * max(Decimal(1), abs(b))


def number(value, digits):
    check(
        isinstance(value, str)
        and re.fullmatch(r"-?\d{1,50}\.\d{1,150}", value)
        and len(value.split(".")[1]) >= digits + 4,
        "Need decimal with guard digits",
    )
    return Decimal(value)


def incidence(rows, width=None):
    rows = array(rows)
    width = width or len(array(rows[0]))
    for row in rows:
        for entry in array(row, width):
            size(entry, 0, 1)
    return rows


def polynomial(terms, variables):
    result = {}
    for term in array(terms, limit=48):
        coeff, exponents = array(term, 2)
        key = tuple(size(x, 0, 256) for x in array(exponents, variables))
        check(key not in result, "Duplicate power")
        result[key] = rational(coeff)
    return result


def validate(params):
    check(isinstance(params, dict), "Expected verifier parameters")
    kind = params.get("kind")
    if kind == "packing":
        fields(params, "kind count dimension")
        size(params["count"], 2, 128)
        size(params["dimension"], 1, 12)
    elif kind == "cover":
        fields(params, "kind universe sets")
        n = size(params["universe"])
        for row in array(params["sets"]):
            for j in array(row):
                size(j, 0, n - 1)
    elif kind == "latin":
        fields(params, "kind order count")
        n = size(params["order"], 2, 40)
        size(params["count"], 1, n - 1)
    elif kind == "lp":
        fields(params, "kind A b c")
        c = vector(params["c"])
        b = vector(params["b"])
        for row in array(params["A"], len(b)):
            vector(row, len(c))
    elif kind == "homology":
        fields(params, "kind lower upper")
        lo = incidence(params["lower"])
        hi = incidence(params["upper"])
        check(len(hi) == len(lo[0]), "Wrong boundary dimensions")
        check(
            all(dot(x, y) % 2 == 0 for x in lo for y in zip(*hi, strict=True)),
            "Boundary squared nonzero",
        )
    elif kind == "nullstellensatz":
        fields(params, "kind variables generators")
        for terms in array(params["generators"], limit=16):
            polynomial(terms, size(params["variables"], 1, 12))
    elif kind == "sos":
        fields(params, "kind coefficients")
        vector(params["coefficients"])
    elif kind == "expression":
        fields(params, "kind digits")
        size(params["digits"], 10, 60)
    elif kind == "rational":
        fields(params, "kind")
    elif kind in ("external", "proof"):
        fields(params, "kind protocol")
        check(nonempty(params["protocol"]), "Missing handoff protocol")
    else:
        raise ValueError("Unknown verifier")
    return kind


def assess(contract, answer):
    p = contract["params"]
    k = validate(p)
    if k in ("external", "proof"):
        check(nonempty(answer), "Provide a proof or evidence artifact")
        return dict(status="PENDING_REVIEW", route=k, protocol=p["protocol"])
    if k == "expression":
        with localcontext() as ctx:
            ctx.prec = 140
            ctx.Emin, ctx.Emax = -1000, 1000
            digits = p["digits"]
            check(len(json.dumps(answer)) <= 4096, "Expression too long")
            try:
                value = expression(answer)
                ok = all(
                    match(value, number(r["value"], digits), digits)
                    for r in array(contract["references"], 2)
                )
            except DecimalException as exc:
                raise ValueError("Undefined expression") from exc
        return dict(status="NUMERIC_MATCH" if ok else "FAILED", digits=digits)
    if k == "rational":
        ok = all(rational(answer) == rational(r["value"]) for r in array(contract["references"], 2))
        return dict(status="REFERENCE_MATCH" if ok else "FAILED")
    if k in ("packing", "cover"):
        if k == "packing":
            points = [vector(v, p["dimension"]) for v in array(answer, p["count"])]
            check(all(0 <= x <= 1 for v in points for x in v), "Outside unit cube")
            score = min(
                sum((x - y) ** 2 for x, y in zip(a, b, strict=True))
                for a, b in combinations(points, 2)
            )
            better = score > rational(contract["baseline"])
        else:
            indices = [size(j, 0, len(p["sets"]) - 1) for j in array(answer)]
            check(len(set(indices)) == len(indices), "Duplicate indices")
            covered = {v for j in indices for v in p["sets"][j]}
            check(len(covered) == p["universe"], "Incomplete cover")
            score = len(indices)
            better = score < rational(contract["baseline"])
        return dict(status="IMPROVED" if better else "NO_IMPROVEMENT", metric=str(score))
    if k == "latin":
        n = p["order"]
        squares = array(answer, p["count"])
        for square in squares:
            for row in array(square, n):
                for j in array(row, n):
                    size(j, 0, n - 1)
            check(
                all(len(set(v)) == n for v in [*square, *zip(*square, strict=True)]),
                "Latin constraint",
            )
        for a, b in combinations(squares, 2):
            check(
                len({(a[i][j], b[i][j]) for i in range(n) for j in range(n)}) == n * n,
                "Not orthogonal",
            )
        return dict(status="CONSTRUCTION_VALID")
    if k == "lp":
        fields(answer, "x y")
        b, c = vector(p["b"]), vector(p["c"])
        A = [vector(row) for row in p["A"]]
        x, y = vector(answer["x"], len(c)), vector(answer["y"], len(b))
        check(
            min(x + y) >= 0 and all(dot(row, x) <= v for row, v in zip(A, b, strict=True)),
            "Infeasible primal",
        )
        check(
            all(dot(row, y) >= v for row, v in zip(zip(*A, strict=True), c, strict=True)),
            "Infeasible dual",
        )
        check(dot(c, x) == dot(b, y), "Duality gap")
        return dict(status="CERTIFICATE_VALID", optimum=str(dot(c, x)))
    if k == "homology":
        fields(answer, "z phi")
        lo, hi = p["lower"], p["upper"]
        z, phi = incidence([answer["z"], answer["phi"]], len(hi))
        check(
            all(dot(v, z) % 2 == 0 for v in lo)
            and all(dot(v, phi) % 2 == 0 for v in zip(*hi, strict=True))
            and dot(z, phi) % 2 == 1,
            "Invalid cycle, cocycle or pairing",
        )
    if k == "nullstellensatz":
        total = {}
        n = p["variables"]
        generators = p["generators"]
        for f, g in zip(generators, array(answer, len(generators)), strict=True):
            left, right = polynomial(f, n), polynomial(g, n)
            for a, x in left.items():
                for b, y in right.items():
                    key = tuple(i + j for i, j in zip(a, b, strict=True))
                    total[key] = total.get(key, 0) + x * y
        check({a: x for a, x in total.items() if x} == {(0,) * n: 1}, "Expected sum f_i*g_i = 1")
    if k == "sos":
        coeff = vector(p["coefficients"])
        out = [Fraction(0)] * len(coeff)
        for poly in array(answer, limit=32):
            v = vector(poly)
            check(2 * len(v) - 1 <= len(out), "Degree too high")
            for i, a in enumerate(v):
                for j, b in enumerate(v):
                    out[i + j] += a * b
        check(out == coeff, "Polynomial identity failed")
    return dict(status="CERTIFICATE_VALID")
