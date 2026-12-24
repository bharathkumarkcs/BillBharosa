"""The 5 public sample bills in samples/ (BRD 14.1), each with its answer JSON.

Not a BRD 12 test set: it lets `evaluate.py --sets samples` run without any download,
for example on the saved Patram answers of the first Kaggle run (D-067).
"""

from __future__ import annotations

import json
from collections.abc import Iterator
from pathlib import Path

from core import config
from evaluation.loaders.base import EvalBill, from_file
from evaluation.loaders.gst import truth_from_label

NAME = "samples"
SAMPLES_DIR = config.ROOT / "samples"


def load(split: str | None = None, root: Path | None = None, limit: int | None = None,
         samples_dir: Path = SAMPLES_DIR) -> Iterator[EvalBill]:
    """`root` (the datasets folder) is not used: the samples live in the repository."""
    folder = samples_dir
    for n, answer_file in enumerate(sorted(folder.glob("bill_*.json"))):
        if limit is not None and n >= limit:
            return
        label = json.loads(answer_file.read_text(encoding="utf-8"))
        yield EvalBill(dataset=NAME, bill_id=answer_file.stem, split="test",
                       load_image=from_file(answer_file.with_suffix(".png")),
                       truth=truth_from_label(label),
                       meta={"document_type": label.get("document_type")})
