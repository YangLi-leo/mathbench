from __future__ import annotations

import json
import re
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from . import net
from .parse import math_text
from .parse import find_element, stmt_parts, text_of, unescape, why_hard_text

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
ITEMS = DATA / "items.json"
COMMON = DATA / "common_instructions.json"
COMMITMENTS = DATA / "commitments.json"
BASELINE = DATA / "baseline.json"
META = DATA / "sync_meta.json"

LICENSE_NOTE = (
    "Items and results are from https://mathbench.ai (MathBench), licensed CC BY 4.0. "
    "Attribution: MathBench (mathbench.ai)."
)


def parse_index(page: str) -> dict[str, dict]:
    rows: dict[str, dict] = {}
    for match in re.finditer(r"<tr\b([^>]*)>(.*?)</tr>", page, re.S):
        attrs, body = match.group(1), match.group(2)
        link = re.search(r'href="/en/items/([^"#?]+)"', body)
        if not link:
            continue
        row: dict = {}
        for key in ("track", "src", "ver", "idx", "d"):
            attr = re.search(rf'data-{key}="([^"]*)"', attrs)
            row[key] = attr.group(1) if attr else None
        version = re.search(r'<span class="esv">\s*v?([0-9][0-9.]*)\s*</span>', body)
        row["version"] = version.group(1) if version else None
        rows[link.group(1)] = row
    return rows


def parse_common_instructions(page: str) -> list[dict]:
    details = re.search(r'<details class="stmt-common">', page)
    if not details:
        return []
    end = page.index("</details>", details.start())
    block = find_element(page[details.start() : end], r'<div class="stmt" lang="en"')
    return stmt_parts(block) if block else []


def parse_item(page: str, item_id: str) -> dict:
    rec: dict = {"id": item_id, "url": f"{net.BASE}/en/items/{item_id}"}

    title = re.search(r"<h1[^>]*>(.*?)</h1>", page, re.S)
    rec["title"] = math_text(title.group(1)) if title else None

    chip = re.search(
        r'<span class="chip (t\d+)"[^>]*title="([^"]*)"[^>]*>(.*?)</span>', page, re.S
    )
    if chip:
        rec["track_chip"] = chip.group(1)
        rec["type_hint"] = unescape(chip.group(2))
        rec["type_label"] = text_of(chip.group(3))

    field = re.search(r'<span class="chip fld"[^>]*title="([^"]*)"', page)
    if field:
        rec["field"] = unescape(field.group(1))

    msc = re.search(
        r'<span class="mcode">(.*?)</span>\s*<span class="mname">(.*?)</span>', page, re.S
    )
    if msc:
        rec["msc"] = text_of(msc.group(1))
        rec["msc_name"] = text_of(msc.group(2))

    diff = re.search(r'<span class="chip dchip[^"]*"[^>]*>(.*?)</span>', page, re.S)
    if diff:
        num = re.search(r"Difficulty\s*([0-9]+(?:\.[0-9]+)?)", text_of(diff.group(1)))
        rec["difficulty"] = float(num.group(1)) if num else None

    pid = re.search(r'Problem ID\s*<span class="mono">([^<]+)</span>(.*?)</p>', page, re.S)
    if pid:
        rec["id_on_page"] = pid.group(1).strip()
        tail = text_of(pid.group(2)).lstrip("\u00b7").strip()
        rec["grading"] = tail or None

    abilities = find_element(page, r'<div class="chips axchips"')
    main: list[str] = []
    secondary: list[str] = []
    if abilities:
        head, sep, tail = abilities.partition('<span class="axg"')
        pattern = r'<span class="chip axc[^"]*"[^>]*title="([^"]*)"'
        main = [unescape(t) for t in re.findall(pattern, head)]
        if sep:
            secondary = [unescape(t) for t in re.findall(pattern, tail)]
    rec["abilities"] = {"main": main, "secondary": secondary}

    block = find_element(page, r'<div class="stmt" lang="en"')
    rec["statement"] = stmt_parts(block) if block else []

    why = find_element(page, r'<div class="card" id="why"')
    rec["why_hard"] = why_hard_text(why) if why else None

    commitment = re.search(r'<code class="mono ans-cmh"[^>]*>([0-9a-f]{64})</code>', page)
    rec["commitment"] = commitment.group(1) if commitment else None

    if 'data-off="lean"' in page:
        rec["check_supported"] = False
    elif 'class="ack-form"' in page:
        rec["check_supported"] = True
    else:
        rec["check_supported"] = None
    return rec


def fetch_item(item_id: str) -> dict:
    page = net.get(f"{net.BASE}/en/items/{item_id}")
    return parse_item(page, item_id)


def build_baseline() -> dict:
    """Per-item metadata plus per-model scores from the site's cells.json."""
    cells = None
    used = None
    for url in (f"{net.BASE}/en/cells.json", f"{net.BASE}/zh/cells.json"):
        try:
            cells = net.get_json(url)
            used = url
            break
        except Exception:  # noqa: BLE001 - try the next mirror
            continue
    if cells is None:
        return {}
    items: dict[str, dict] = {}
    for cell in cells.values():
        item_id = cell.get("item_id")
        if not item_id:
            continue
        entry = items.setdefault(
            item_id,
            {
                "track": cell.get("track"),
                "track_label": cell.get("track_label"),
                "difficulty": cell.get("difficulty"),
                "dtier": cell.get("dtier"),
                "grade_text": cell.get("grade_text"),
                "arms": {},
            },
        )
        entry["arms"][cell.get("arm")] = {
            "score": cell.get("score"),
            "status": cell.get("status"),
            "klass": cell.get("klass"),
            "cost": cell.get("cost"),
            "out": cell.get("out"),
            "turns": cell.get("turns"),
        }
    return {"source": used, "items": items}


def sync(*, limit: int | None = None, ids: list[str] | None = None, workers: int = 4) -> dict:
    DATA.mkdir(parents=True, exist_ok=True)
    started = time.time()

    print("[sync] index + common instructions ...", flush=True)
    main_page = net.get(f"{net.BASE}/en/")
    index = parse_index(main_page)
    common = parse_common_instructions(main_page)

    print("[sync] answer commitments ...", flush=True)
    commitments = net.get_json(f"{net.BASE}/answer-commitments.json")
    commit_by_id = {it["id"]: it for it in commitments.get("items", [])}

    print("[sync] baseline cells ...", flush=True)
    baseline = build_baseline()

    target = ids or list(index.keys())
    if limit:
        target = target[:limit]
    print(f"[sync] fetching {len(target)} item pages with {workers} workers ...", flush=True)

    records: list[dict] = []
    failures: list[dict] = []
    done = 0

    def work(item_id: str):
        try:
            return item_id, fetch_item(item_id), None
        except Exception as exc:  # noqa: BLE001 - collected below
            return item_id, None, str(exc)

    with ThreadPoolExecutor(max_workers=workers) as pool:
        for item_id, rec, err in pool.map(work, target):
            done += 1
            if done % 50 == 0 or done == len(target):
                print(f"[sync]   {done}/{len(target)}", flush=True)
            if err or rec is None:
                failures.append({"id": item_id, "error": err})
                continue
            row = index.get(item_id, {})
            commit = commit_by_id.get(item_id, {})
            base = baseline.get("items", {}).get(item_id, {})
            rec.update(
                {
                    "version": row.get("version"),
                    "source": row.get("src"),
                    "difficulty_rank": int(row["idx"]) if row.get("idx") else None,
                    "board": commit.get("board"),
                    "type": commit.get("type"),
                    "track": base.get("track") or row.get("track"),
                    "track_label": base.get("track_label"),
                    "grade_text": base.get("grade_text"),
                    "dtier": base.get("dtier"),
                }
            )
            if rec.get("difficulty") is None:
                rec["difficulty"] = base.get("difficulty")
            records.append(rec)

    records.sort(key=lambda r: r["id"])
    ITEMS.write_text(json.dumps(records, ensure_ascii=False, indent=1), encoding="utf-8")
    COMMON.write_text(json.dumps(common, ensure_ascii=False, indent=1), encoding="utf-8")
    COMMITMENTS.write_text(json.dumps(commitments, ensure_ascii=False, indent=1), encoding="utf-8")
    if baseline:
        BASELINE.write_text(json.dumps(baseline, ensure_ascii=False), encoding="utf-8")

    meta = {
        "synced_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "source": net.BASE,
        "license": LICENSE_NOTE,
        "index_rows": len(index),
        "items_synced": len(records),
        "failures": failures,
        "common_instruction_variants": [p.get("label") for p in common],
        "seconds": round(time.time() - started, 1),
    }
    META.write_text(json.dumps(meta, ensure_ascii=False, indent=1), encoding="utf-8")
    print(
        f"[sync] wrote {len(records)} items to {ITEMS} "
        f"({len(failures)} failures, {meta['seconds']}s)",
        flush=True,
    )
    return meta
