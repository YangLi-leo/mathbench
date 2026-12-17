"""Verify recorded answers once MathBench reveals answer keys and salts.

The site publishes `SHA-256(salt || key)` commitments today and promises to reveal
the key and salt when a problem retires or a season ends. This module recomputes
the commitment and compares a recorded answer with the revealed key.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

from .report import load_run
from .store import index_by_id, load_items


def commitment_of(salt_hex: str, key: str) -> str:
    return hashlib.sha256(bytes.fromhex(salt_hex) + key.encode("utf-8")).hexdigest()


def equivalent(answer: str, key: str) -> tuple[bool | None, str]:
    try:
        import sympy
        from sympy.parsing.sympy_parser import parse_expr, standard_transformations

        left = parse_expr(answer, transformations=standard_transformations)
        right = parse_expr(key, transformations=standard_transformations)
        difference = sympy.simplify(left - right)
        if difference == 0:
            return True, "symbolically equal"
        try:
            if abs(complex(difference.evalf(30))) < 1e-20:
                return True, "numerically equal"
        except Exception:  # noqa: BLE001
            pass
        return False, f"difference: {difference}"
    except Exception as exc:  # noqa: BLE001
        return None, f"could not compare: {exc}"


def verify_run(run_dir: Path, revealed_path: Path) -> int:
    revealed = json.loads(revealed_path.read_text(encoding="utf-8"))
    _, records = load_run(run_dir)
    items = index_by_id(load_items())
    out: dict[str, dict] = {}
    for record in records:
        item_id = record["item_id"]
        entry = revealed.get(item_id)
        if not entry:
            continue
        item = items.get(item_id, {})
        salt, key = entry.get("salt", ""), entry.get("key", "")
        digest = commitment_of(salt, key) if salt and key else None
        result = {
            "commitment_matches": digest == item.get("commitment") if digest else None,
            "commitment": item.get("commitment"),
            "computed": digest,
        }
        answer = record.get("answer")
        if answer:
            same, note = equivalent(answer, key)
            result["answer_matches_key"] = same
            result["note"] = note
            result["answer"] = answer
            result["key"] = key
        out[item_id] = result
        print(
            f"{item_id}: commitment_ok={result['commitment_matches']} "
            f"answer_ok={result.get('answer_matches_key')} {result.get('note', '')}"
        )
    path = run_dir / "key_check.json"
    path.write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"wrote {path}")
    return 0
