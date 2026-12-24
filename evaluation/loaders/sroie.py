"""SROIE (jsdnrs/ICDAR2019-SROIE, CC BY 4.0 on this copy): real scanned receipts.

datasets/sroie/**/{train,test}-*.parquet with columns image, key, entities
{company, date, address, total}. The page gives 361 test rows in one place and 347 in
another; we use the rows that load and report that count (BRD 12.1).
"""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

from evaluation.loaders.base import DATA_DIR, EvalBill, as_text, from_bytes, need
from evaluation.loaders.parquet import image_bytes, parquet_rows

NAME = "sroie"
FIELDS = {"company": "supplier.name", "date": "invoice_date", "total": "totals.grand_total"}


def load(split: str = "test", root: Path = DATA_DIR, limit: int | None = None
         ) -> Iterator[EvalBill]:
    folder = need(root / NAME, NAME)
    for n, row in enumerate(parquet_rows(folder, split, limit)):
        entities = row.get("entities") or {}
        truth = {(ours, None): as_text(entities.get(theirs))
                 for theirs, ours in FIELDS.items() if theirs in entities}
        yield EvalBill(dataset=NAME, bill_id=str(row.get("key") or f"{split}_{n}"),
                       split=split, load_image=from_bytes(image_bytes(row["image"])),
                       truth=truth, meta={"number_format": "english"})
