"""Mine small counterexamples, counting unlabelled graphs exactly."""

from argparse import ArgumentParser
from itertools import combinations, permutations

from evidence import write_set

# Connected unlabelled simple graphs on 1,...,6 vertices (A001349).
TOTALS = (0, 1, 1, 2, 6, 21, 112)
NAMES = {
    "a": "最大独立集的顶点数",
    "d": "直径（按边数计）",
    "r": "半径（按边数计）",
    "g": "最小支配集的顶点数（集外每个顶点均有邻点属于该集）",
    "p": "最长诱导路径的顶点数",
    "h": "最大度",
    "l": "最小度",
}
FORMS = {
    "a": "a",
    "d": "d",
    "p": "p",
    "h": "h",
    "2r": "2r",
    "2g": "2g",
    "a+l": "a+l",
    "r+g": "r+g",
    "h+l": "h+l",
    "d+1": "d+1",
    "a+1": "a+1",
    "h+1": "h+1",
}
CLASSES = {
    "all": "",
    "tree": "且无环",
    "triangle_free": "且不含三角形",
    "min2": "且最小度至少为 2",
    "subcubic": "且最大度至多为 3",
}


def levels(limit):
    if not 2 <= limit <= 6:
        raise ValueError("枚举范围为 2 到 6 阶")
    prev = [()]
    for n in range(2, limit + 1):
        # Every connected graph has a vertex whose deletion preserves connectivity.
        edges = list(combinations(range(n), 2))
        bit = {e: 1 << j for j, e in enumerate(edges)}
        relabel = [
            {e: bit[tuple(sorted((q[e[0]], q[e[1]])))] for e in edges}
            for q in permutations(range(n))
        ]
        seen = set()
        current = []
        for base in prev:
            for mask in range(1, 1 << (n - 1)):
                E = base + tuple((i, n - 1) for i in range(n - 1) if mask >> i & 1)
                if sum(bit[e] for e in E) in seen:
                    continue
                seen.update(sum(m[e] for e in E) for m in relabel)
                current.append(E)
        if len(current) != TOTALS[n]:
            raise ArithmeticError("同构类数核验失败")
        yield n, current
        prev = current


def features(n, E):
    V = set(range(n))
    adj = [set() for _ in V]
    for i, j in E:
        adj[i].add(j)
        adj[j].add(i)

    def ecc(i):
        reach = {i}
        for t in range(n):
            if reach == V:
                return t
            reach |= set().union(*(adj[v] for v in reach))
        raise ValueError("非连通图")

    def path(v, used):
        return max(
            [len(used)] + [path(u, used | {u}) for u in adj[v] - used if adj[u] & used == {v}]
        )

    a = 0
    g = n
    for mask in range(1, 1 << n):
        S = {j for j in V if mask >> j & 1}
        if all(not (adj[j] & S) for j in S):
            a = max(a, len(S))
        if all(adj[j] & S for j in V - S):
            g = min(g, len(S))
    p = max(path(j, {j}) for j in V)
    ex = list(map(ecc, V))
    d, r = max(ex), min(ex)
    h, min_degree = max(map(len, adj)), min(map(len, adj))
    classes = ["all"]
    if len(E) == n - 1:
        classes.append("tree")
    if all(not (adj[i] & adj[j]) for i, j in E):
        classes.append("triangle_free")
    if min_degree >= 2:
        classes.append("min2")
    if h <= 3:
        classes.append("subcubic")
    return classes, dict(
        a=a,
        d=d,
        p=p,
        h=h,
        **{
            "2r": 2 * r,
            "2g": 2 * g,
            "a+l": a + min_degree,
            "r+g": r + g,
            "h+l": h + min_degree,
            "d+1": d + 1,
            "a+1": a + 1,
            "h+1": h + 1,
        },
    )


def mine(limit=6, minimum=5):
    pool = {k: [] for k in CLASSES}
    for n, graphs in levels(limit):
        for E in graphs:
            classes, vals = features(n, E)
            for k in classes:
                pool[k].append((n, E, vals))
    known = set()
    for left, right in permutations(FORMS, 2):
        if set(left) & set(right):
            continue
        for k, records in pool.items():
            failures = [(n, E, v) for n, E, v in records if v[left] > v[right]]
            if not failures:
                continue
            m = failures[0][0]
            witnesses = [(E, v) for n, E, v in failures if n == m]
            if m < minimum or sum(n < m for n, _, _ in records) < 3:
                continue
            # Suppress questions with precisely the same minimal examples.
            sig = (m, tuple(E for E, v in witnesses))
            if sig in known:
                continue
            known.add(sig)
            key = f"GC-{k}-{left}-LE-{right}".replace("+", "plus")
            yield dict(
                id=key,
                family="graph-invariant-" + left + "-" + right,
                status="enumerated",
                graph_class=k,
                answer=[m, len(witnesses)],
                checked_by_order={j: sum(n == j for n, _, _ in records) for j in range(2, m + 1)},
                vertex_labels=list(range(m)),
                witnesses=[dict(edges=E, lhs=v[left], rhs=v[right]) for E, v in witnesses],
            )


if __name__ == "__main__":
    p = ArgumentParser(description=__doc__)
    p.add_argument("--limit", type=int, choices=range(4, 7), default=6)
    p.add_argument("--minimum", type=int, choices=range(4, 7), default=5)
    p.add_argument("--count", type=int, default=5)
    p.add_argument("--out", required=True)
    a = p.parse_args()
    if a.count < 1 or a.minimum > a.limit:
        p.error("要求 count 为正且 minimum ≤ limit")
    candidates = sorted(mine(a.limit, a.minimum), key=lambda t: (-t["answer"][0], t["id"]))
    try:
        write_set(a.out, candidates[: a.count])
    except (ValueError, FileExistsError) as e:
        p.error(str(e))
