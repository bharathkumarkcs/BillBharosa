"""The 10 wrong documents made by `evaluation/make_wrongdocs.py` (BRD 12.1).

They carry no field answers; the right result is the flag NOT_A_BILL (rule D03).
"""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

from evaluation.loaders.base import DATA_DIR, EvalBill, from_file, read_jsonl

NAME = "wrongdocs"
EXPECT_FLAG = "NOT_A_BILL"


def load(split: str | None = None, root: Path = DATA_DIR, limit: int | None = None
         ) -> Iterator[EvalBill]:
    folder = root / NAME
    if not (folder / "metadata.jsonl").exists():
        raise FileNotFoundError(f"{folder} is empty. Run: python -m evaluation.make_wrongdocs")
    for n, row in enumerate(read_jsonl(folder / "metadata.jsonl")):
        if limit is not None and n >= limit:
            return
        yield EvalBill(dataset=NAME, bill_id=row["id"], split="test",
                       load_image=from_file(folder / row["file_name"]),
                       truth={}, meta={"kind": row["kind"], "expect_flag": EXPECT_FLAG})
