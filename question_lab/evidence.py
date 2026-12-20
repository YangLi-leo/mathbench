"""Optional offline data for an author, never a public question."""

import json
from pathlib import Path


def write_set(out, records):
    data = list(records)
    if not data or any("question" in row for row in data):
        raise ValueError("需要非空实验记录，禁止自动产出题面")
    folder = Path(out)
    folder.mkdir(exist_ok=False, parents=True)
    (folder / "evidence.json").write_text(
        json.dumps(data, indent=2, ensure_ascii=False), encoding="utf8"
    )
    print(f"{len(data)} records -> {folder / 'evidence.json'}")
