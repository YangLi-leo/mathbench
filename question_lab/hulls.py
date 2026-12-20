"""Run a private numerical pilot for a shape-variation strategy."""

from argparse import ArgumentParser
from math import cos, pi, sin, sqrt
from random import Random
from statistics import mean, stdev

from evidence import write_set

REGIONS = {
    "disk": "以原点为中心的单位圆盘",
    "square": "正方形 [−1,1]²",
    "triangle": "以单位圆为外接圆、一个顶点为 (1,0) 的正三角形",
    "hexagon": "以单位圆为外接圆、一个顶点为 (1,0) 的正六边形",
}


def sample(rng, region):
    if region == "square":
        return rng.uniform(-1, 1), rng.uniform(-1, 1)
    if region == "disk":
        r, t = sqrt(rng.random()), 2 * pi * rng.random()
        return r * cos(t), r * sin(t)
    k = {"triangle": 3, "hexagon": 6}[region]
    j = rng.randrange(k)
    a, b = 2 * pi * j / k, 2 * pi * (j + 1) / k
    u, v = rng.random(), rng.random()
    if u + v > 1:
        u, v = 1 - u, 1 - v
    return u * cos(a) + v * cos(b), u * sin(a) + v * sin(b)


def hull(points):
    def turn(a, b, c):
        return (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])

    def side(seq):
        stack = []
        for x in seq:
            while len(stack) > 1 and turn(stack[-2], stack[-1], x) <= 0:
                stack.pop()
            stack.append(x)
        return stack[:-1]

    pts = sorted(set(points))
    if len(pts) < 3:
        raise ValueError("点数不足")
    return side(pts) + side(reversed(pts))


def observe(poly, power):
    twice_area = response = 0.0
    for (x, y), (a, b) in zip(poly, poly[1:] + poly[:1], strict=False):
        twice_area += x * b - y * a
        u, v = (x - a) ** 2, (y - b) ** 2
        # Second derivative of the edge length raised to power q.
        response += power * (u + v) ** (power / 2) * (2 + (power - 2) * ((u - v) / (u + v)) ** 2)
    return abs(twice_area) / 2, response


def pilot(region, n, q, seed, trials):
    rng = Random(seed)
    # Independent sample pairs: E[(X-X')(Y-Y')/2] = Cov(X,Y).
    values = []
    for _ in range(trials):
        (a, b), (c, d) = [observe(hull(sample(rng, region) for _ in range(n)), q) for _ in range(2)]
        values.append((a - c) * (b - d) / 2)
    return dict(
        seed=seed,
        independent_pairs=trials,
        estimate=mean(values),
        estimated_standard_error=stdev(values) / sqrt(trials),
    )


def make(region, n, q, seed=41, trials=500):
    if region not in REGIONS or n < 3 or q not in (1, 2, 3) or trials < 2:
        raise ValueError("检查区域、点数、幂次和样本对数")
    key = f"HV-{region}-{n}-q{q}"
    return dict(
        id=key,
        family="convex-hull-affine-response",
        status="research_unresolved",
        region=region,
        n=n,
        power=q,
        pilot=pilot(region, n, q, seed, trials),
        review=[
            "面积不变。先检查区域对称性与微分换序。",
            "用同一凸包的边对长度幂求二阶导，再与面积求协方差。",
            "估计量和标准误仅用于筛题，不得据此判定符号。",
        ],
    )


if __name__ == "__main__":
    p = ArgumentParser(description=__doc__)
    p.add_argument("--regions", nargs="+", choices=list(REGIONS), default=list(REGIONS))
    p.add_argument("--points", nargs="+", type=int, default=[6])
    p.add_argument("--powers", nargs="+", type=int, choices=[1, 2, 3], default=[1])
    p.add_argument("--seed", type=int, default=41)
    p.add_argument("--pairs", type=int, default=500)
    p.add_argument("--out", required=True)
    a = p.parse_args()
    try:
        write_set(
            a.out,
            (
                make(region, n, q, a.seed, a.pairs)
                for region in dict.fromkeys(a.regions)
                for n in dict.fromkeys(a.points)
                for q in dict.fromkeys(a.powers)
            ),
        )
    except (ValueError, FileExistsError) as e:
        p.error(str(e))
