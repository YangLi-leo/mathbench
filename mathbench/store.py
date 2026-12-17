from __future__ import annotations

import json
import random
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
ITEMS_PATH = DATA / "items.json"
COMMON_PATH = DATA / "common_instructions.json"
BASELINE_PATH = DATA / "baseline.json"
COMMITMENTS_PATH = DATA / "commitments.json"


def load_items() -> list[dict]:
    if not ITEMS_PATH.exists():
        raise SystemExit("data/items.json not found - run: python mb.py sync")
    return json.loads(ITEMS_PATH.read_text(encoding="utf-8"))


def load_common() -> list[dict]:
    if not COMMON_PATH.exists():
        raise SystemExit("data/common_instructions.json not found - run: python mb.py sync")
    return json.loads(COMMON_PATH.read_text(encoding="utf-8"))


def load_baseline() -> dict:
    if not BASELINE_PATH.exists():
        return {}
    return json.loads(BASELINE_PATH.read_text(encoding="utf-8"))


def index_by_id(items: list[dict]) -> dict[str, dict]:
    return {item["id"]: item for item in items}


def kind_of(item: dict) -> str:
    """'lean' for formal-proof items, 'short' for short-answer items."""
    return "lean" if item.get("type") == "formal_proof" else "short"


def filter_items(
    items: list[dict],
    *,
    kind: str | None = None,
    field: str | None = None,
    min_difficulty: float | None = None,
    max_difficulty: float | None = None,
    board: str | None = None,
    source: str | None = None,
    ids: list[str] | None = None,
    limit: int | None = None,
    sample: int | None = None,
    seed: int | None = None,
) -> list[dict]:
    out = list(items)
    if ids:
        wanted = {i.strip() for i in ids if i.strip()}
        order = {iid: n for n, iid in enumerate(ids)}
        out = [it for it in out if it["id"] in wanted]
        out.sort(key=lambda it: order.get(it["id"], 0))
    if kind:
        out = [it for it in out if kind_of(it) == kind]
    if field:
        needle = field.lower()
        out = [it for it in out if needle in (it.get("field") or "").lower()]
    if board:
        needle = board.lower()
        out = [it for it in out if needle in (it.get("board") or "").lower()]
    if source:
        needle = source.lower()
        out = [it for it in out if needle in (it.get("source") or "").lower()]
    if min_difficulty is not None:
        out = [it for it in out if (it.get("difficulty") or 0) >= min_difficulty]
    if max_difficulty is not None:
        out = [it for it in out if (it.get("difficulty") or 0) <= max_difficulty]
    if sample:
        rng = random.Random(seed)
        out = rng.sample(out, min(sample, len(out)))
    if limit:
        out = out[:limit]
    return out
