"""InvoiceBenchmark (jngb-labs/InvoiceBenchmark, MIT), BRD 12.

datasets/invoicebench/output/ holds manifest.csv, ground_truth/<id>.json and png/<id>.png.
About 80 bills print a wrong subtotal or total (`consistency` is not "correct"), so it
tests whether BILL_MATHS_WRONG is raised. Compare with the printed numbers
(`rendered_...`), because Patram must read what is printed (BRD 12.3). Only rows without a
discount are used in the final test; the loader gives `has_discount` so the count can be
reported.
"""

from __future__ import annotations

import csv
import json
from collections.abc import Iterator
from pathlib import Path

from evaluation.loaders.base import DATA_DIR, EvalBill, as_text, from_file, need

NAME = "invoicebench"
FIELDS = {"vendor": "supplier.name",  # no date: BRD 12.3 leaves it blank for this set
          "rendered_subtotal": "totals.taxable_value", "vat_amount": "totals.tax_total",
          "rendered_total": "totals.grand_total"}
META_KEYS = ("consistency", "has_discount", "number_format", "layout", "vat_variant",
             "edge_case", "currency", "is_credit_note")


YES, NO = {"yes", "true", "1", "y"}, {"no", "false", "0", "n", ""}


def has_discount(row: dict[str, str]) -> bool:
    text = str(row.get("has_discount", "")).strip().lower()
    if text in YES:
        return True
    if text in NO:
        return False
    raise ValueError(f"{row.get('id')}: has_discount {text!r} is neither yes nor no")


def load(split: str | None = None, root: Path = DATA_DIR, limit: int | None = None,
         with_discount: bool = False) -> Iterator[EvalBill]:
    out = need(root / NAME / "output", NAME)
    manifest = need(out / "manifest.csv", NAME)
    count = 0
    with manifest.open(encoding="utf-8", newline="") as handle:
        for row in csv.DictReader(handle):
            if not with_discount and has_discount(row):
                continue
            answer = json.loads((out / "ground_truth" / f"{row['id']}.json")
                                .read_text(encoding="utf-8"))
            truth = {(ours, None): as_text(answer.get(theirs))
                     for theirs, ours in FIELDS.items() if theirs in answer}
            meta = {k: row.get(k) for k in META_KEYS if k in row}
            meta["maths_wrong"] = row.get("consistency", "correct") != "correct"
            yield EvalBill(dataset=NAME, bill_id=row["id"], split="test",
                           load_image=from_file(out / "png" / f"{row['id']}.png"),
                           truth=truth, meta=meta)
            count += 1
            if limit is not None and count >= limit:
                return
