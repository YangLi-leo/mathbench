"""Refresh selected OpenAI mathematics manuscripts from a pinned public GitHub version."""

import argparse
import html
import json
import re
from datetime import date
from pathlib import Path
from urllib.parse import quote
from urllib.request import urlopen

PIN = "d8a83e95f2784780115951f4e26343f0de305676"
DATE = "2026-12-15"
# Editorial routing, not official subject classifications.
ROUTES = {
    "algebraic_geometry": [1, 44, 64, 352],
    "algebraic_topology": [44, 64, 177, *range(308, 322), 335, 348, 381],
    "geometric_topology": [306, 315, 320, 321, 358, 381],
    "category": [168, 199, 208, 210, 312, 317],
    "algebra": [199, 207, 208, 209, 210, 310],
    "functional": [77, 87, 144, 295, 322, 324, 328, 331, 332],
    "convex_geometry": [87, 88, 90, 92, 101, 183, 191, 337, 360],
    "graphs": [
        89,
        106,
        113,
        120,
        126,
        131,
        157,
        161,
        165,
        173,
        174,
        178,
        180,
        181,
        184,
        186,
        188,
        189,
        213,
        214,
    ],
    "combinatorics": [
        113,
        155,
        157,
        160,
        161,
        162,
        164,
        165,
        *range(166, 182),
        *range(183, 192),
        379,
    ],
    "games": [187],
    "euclidean": [155, 166, 167, 172, 183, 191],
    "computing": [106, 120, 126, 379, 380],
    "probability": [131, 153, 175, 186, 188, *range(211, 221), 239],
    "math_physics": [*range(215, 220), 362, 363, 364, 371],
    "linear": [179, 190, 219, 239, 379],
    "dynamics": [144, 153, 339, 345, 347],
    "differential_geometry": [*range(333, 362)],
    "equations": [350, 351, 352, 353, 355, *range(362, 378)],
    "optimization": [126, 360, 373, 374, 380],
}


def clean(text):
    return " ".join(
        html.unescape(re.sub(r"</?(?:i|em|b|sup|sub|span|strong|br)\b[^>]*>", "", text)).split()
    )


def parse(text, commit, stamp):
    root = f"https://github.com/openai/math/blob/{commit}/"
    parts = re.split(r"\*\*(\d{3})\. (.*?)\*\*", text)
    mapping = {}
    count = 0
    for num, title, block in zip(parts[1::3], parts[2::3], parts[3::3], strict=False):
        if num in mapping:
            raise ValueError("duplicate family " + num)
        papers = re.findall(
            r"&emsp;\[(.*?)\]\((preprints/[^\n]+?\.pdf)\)\s*(.*?)\s*</td>", block, re.S
        )
        mapping[num] = (title, block, papers)
        count += len(papers)
    expected = re.search(r"(\d+) manuscripts covering (\d+) result families", text)
    if not expected or (count, len(mapping)) != tuple(map(int, expected.groups())):
        raise ValueError("目录格式或条目总数异常，保持原索引")
    rows = []
    for n in sorted(set().union(*ROUTES.values())):
        num = f"{n:03d}"
        title, block, papers = mapping[num]
        if not papers:
            raise ValueError("missing family " + num)
        lean = re.search(r"\[Lean\]\((lean/docs/[^)]+\.md)\)", block)
        for i, (name, path, abstract) in enumerate(papers, 1):
            if not clean(abstract) or ".." in path.split("/"):
                raise ValueError("incomplete paper " + path)
            row = dict(
                id=f"oa-{num}-{i:02d}",
                provider="OpenAI",
                date=stamp,
                kind="GitHub 手稿摘要，未独立验证",
                repository="openai/math",
                commit=commit,
                family=num,
                family_title=clean(title),
                subjects=[k for k, v in ROUTES.items() if n in v],
                title=clean(name),
                url=root + quote(path, safe="/-._~"),
                catalog=root + "CONTENTS.md",
                summary=clean(abstract),
            )
            if lean:
                row["family_lean_index"] = root + lean[1]
            rows.append(row)
    return rows


def refresh(commit, stamp, dst, local=None):
    if not re.fullmatch("[a-f0-9]{40}", commit):
        raise ValueError("需要完整的 GitHub 提交 SHA")
    date.fromisoformat(stamp)
    url = f"https://raw.githubusercontent.com/openai/math/{commit}/CONTENTS.md"
    if local is None:
        with urlopen(url, timeout=60) as f:
            content = f.read().decode("utf8")
    else:
        content = local.read_text(encoding="utf-8-sig")
    rows = parse(content, commit, stamp)
    dst.parent.mkdir(parents=True, exist_ok=True)
    with dst.open("x", encoding="utf8") as f:
        json.dump(rows, f, ensure_ascii=False, indent=2)
    print(
        commit,
        len(set(x["family"] for x in rows)),
        "families",
        len(rows),
        "papers",
        sum("family_lean_index" in x for x in rows),
        "with family-level Lean links",
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--local", type=Path, help="Path to CONTENTS.md at the selected revision")
    p.add_argument("--commit")
    p.add_argument("--date")
    args = p.parse_args()
    if bool(args.commit) != bool(args.date):
        p.error("变更版本请同时提供 --commit 和 --date")
    refresh(args.commit or PIN, args.date or DATE, args.out, args.local)
