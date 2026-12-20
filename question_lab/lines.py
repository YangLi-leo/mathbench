"""Lines on general complete intersections in complex projective space."""

from argparse import ArgumentParser
from fractions import Fraction
from itertools import combinations, combinations_with_replacement
from math import prod

from evidence import write_set


def degree(n, degrees, r):
    # [x^n y^(n-1)] (x-y)(x+y)^r product c_top(Sym^d S*)
    coeff = [1]
    roots = [(i, d - i) for d in degrees for i in range(d + 1)]
    for a, b in roots + [(1, 1)] * r + [(1, -1)]:
        new = [0] * (len(coeff) + 1)
        for j, c in enumerate(coeff):
            new[j + 1] += a * c
            new[j] += b * c
        coeff = new
    return coeff[n]


def localized(n, degrees, r):
    weights = range(1, n + 2)
    total = Fraction()
    for a, b in combinations(weights, 2):
        e = prod(i * a + (d - i) * b for d in degrees for i in range(d + 1))
        tangent = prod((a - w) * (b - w) for w in weights if w not in (a, b))
        total += Fraction((a + b) ** r * e, tangent)
    return total


def make(n, degrees):
    degrees = tuple(sorted(degrees))
    r = 2 * (n - 1) - sum(d + 1 for d in degrees)
    if n < 3 or not degrees or min(degrees) < 2 or r < 0:
        raise ValueError("要求 n≥3，各次数≥2，直线族预期维数非负")
    D = degree(n, degrees, r)
    if D <= 0 or D != localized(n, degrees, r):
        raise ArithmeticError("交数未通过双重核验")
    key = f"FL-{n}-" + "-".join(map(str, degrees))
    ans = dict(dimension=r, plucker_degree=D)
    if r:
        k = sum(d * (d + 1) // 2 for d in degrees) - (n + 1) + r - 1
        if k * D % 2:
            raise ArithmeticError("伴随公式未得到整数")
        ans["sectional_arithmetic_genus"] = 1 + k * D // 2
    return dict(
        id=key,
        family="lines-on-complete-intersections",
        status="arithmetic_cross_checked",
        parameters=dict(n=n, degrees=degrees),
        values=ans,
        review=[
            "对万有子丛对偶的各对称幂取直和，证明一般截面的横截性。",
            "最高陈类乘超平面类后积分。数值用系数提取与不动点局部化核对。",
            "正维时再用伴随公式。数值相符不替代证明。",
        ],
    )


def generate(n, codim):
    for ds in combinations_with_replacement(range(2, 2 * n - 2), codim):
        if sum(ds) + codim <= 2 * (n - 1):
            yield make(n, ds)


if __name__ == "__main__":
    p = ArgumentParser(description=__doc__)
    p.add_argument("--n", type=int, default=5, choices=range(3, 13))
    g = p.add_mutually_exclusive_group()
    g.add_argument("--degrees", type=int, nargs="+")
    g.add_argument("--codim", type=int, default=2, choices=range(1, 8))
    p.add_argument("--out", required=True)
    a = p.parse_args()
    try:
        write_set(a.out, [make(a.n, a.degrees)] if a.degrees else generate(a.n, a.codim))
    except (ValueError, FileExistsError) as e:
        p.error(str(e))
