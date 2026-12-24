"""CORD v2 (naver-clova-ix/cord-v2, CC BY 4.0): real receipt photos with item rows.

datasets/cord/**/{validation,test}-*.parquet with columns image, ground_truth (JSON
text, `gt_parse`). Items are `menu` rows with nm, cnt, price (BRD 12.3). Amounts use
"." or "," for thousands and have no decimals ("60.000" means 60000), so they are
compared with `number_format = "cord"` (DECISIONS D-062).
"""

from __future__ import annotations

import json
from collections.abc import Iterator
from pathlib import Path
from typing import Any

from core.schema import FieldRef
from evaluation.loaders.base import DATA_DIR, EvalBill, as_text, from_bytes, item_ref, need
from evaluation.loaders.parquet import image_bytes, parquet_rows

NAME = "cord"
ITEM_FIELDS = {"nm": "description", "cnt": "quantity", "price": "total"}
TOTAL_FIELDS = {("sub_total", "subtotal_price"): "totals.taxable_value",
                ("sub_total", "tax_price"): "totals.tax_total",
                ("total", "total_price"): "totals.grand_total"}


def _text(value: Any) -> str | None:
    if isinstance(value, list):  # CORD sometimes gives a list for one cell
        value = value[0] if value else None
    return as_text(value)


def truth_from_parse(parse: dict[str, Any]) -> dict[FieldRef, str | None]:
    truth: dict[FieldRef, str | None] = {}
    for (block, key), ours in TOTAL_FIELDS.items():
        part = parse.get(block)
        if isinstance(part, dict) and key in part:
            truth[(ours, None)] = _text(part[key])
    menu = parse.get("menu") or []
    for n, row in enumerate([menu] if isinstance(menu, dict) else menu, start=1):
        for theirs, ours in ITEM_FIELDS.items():
            if isinstance(row, dict) and theirs in row:
                truth[item_ref(ours, n)] = _text(row[theirs])
    return truth


def load(split: str = "test", root: Path = DATA_DIR, limit: int | None = None
         ) -> Iterator[EvalBill]:
    folder = need(root / NAME, NAME)
    for n, row in enumerate(parquet_rows(folder, split, limit)):
        answer = json.loads(row["ground_truth"])
        meta = answer.get("meta") or {}
        yield EvalBill(dataset=NAME, bill_id=f"{split}_{meta.get('image_id', n)}",
                       split=split, load_image=from_bytes(image_bytes(row["image"])),
                       truth=truth_from_parse(answer.get("gt_parse") or {}),
                       meta={"number_format": "cord"})
