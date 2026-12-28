"""The own stress set made by `evaluation/make_stress.py` (BRD 12.4)."""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

from evaluation.loaders.base import DATA_DIR, EvalBill, from_file, read_jsonl
from evaluation.loaders.gst import drop_unprinted, layouts

NAME = "stress"


def load(split: str | None = None, root: Path = DATA_DIR, limit: int | None = None,
         damage: str | None = None) -> Iterator[EvalBill]:
    folder = root / NAME
    meta_file = folder / "metadata.jsonl"
    if not meta_file.exists():
        raise FileNotFoundError(f"{meta_file} is missing. Run: python -m evaluation.make_stress")
    layout_of = layouts(root)
    count = 0
    for row in read_jsonl(meta_file):
        if damage and row["damage"] != damage:
            continue
        truth = drop_unprinted({(name, item_no): value for name, item_no, value in row["truth"]},
                               layout_of.get(row["source_id"]))
        yield EvalBill(dataset=NAME, bill_id=row["id"], split="test",
                       load_image=from_file(folder / row["file_name"]), truth=truth,
                       meta={"damage": row["damage"], "source_id": row["source_id"],
                             "note": row.get("note", "")})
        count += 1
        if limit is not None and count >= limit:
            return
