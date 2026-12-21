"""File layout only. No solver, grading or model dependencies."""

import json
import shutil
import tempfile
from pathlib import Path


def write_set(out, pairs):
    pairs = list(pairs)
    if not pairs:
        raise ValueError("没有符合条件的题目")
    public, private = zip(*pairs, strict=False)
    ids = [p["id"] for p in public]
    if len(set(ids)) != len(ids) or any(
        set(p) != {"id", "title", "question"} or p["id"] != r["id"] for p, r in pairs
    ):
        raise ValueError("题号重复、记录错位或题面包含额外字段")
    dst = Path(out).absolute()
    if dst.exists():
        raise FileExistsError(f"输出目录已经存在，请换一个目录：{dst}")
    dst.parent.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp(dir=dst.parent))
    try:
        for folder, name, data in [("public", "questions", public), ("private", "review", private)]:
            file = tmp / folder / (name + ".json")
            file.parent.mkdir()
            file.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf8")
        formats = [
            {
                "id": row["id"],
                "workflow": row["workflow"],
                "params": {k: v for k, v in row["contract"]["params"].items() if k != "protocol"},
            }
            for row in private
            if "contract" in row
        ]
        if formats:
            (tmp / "public" / "formats.json").write_text(
                json.dumps(formats, ensure_ascii=False, indent=2) + "\n", encoding="utf8"
            )
        (tmp / "public" / "questions.md").write_text(
            "\n\n".join(f"## {p['id']}　{p['title']}\n\n{p['question']}" for p in public) + "\n",
            encoding="utf8",
        )
        tmp.rename(dst)
    finally:
        if tmp.exists():
            shutil.rmtree(tmp)
    print(f"{len(ids)} 题 -> {dst}")
