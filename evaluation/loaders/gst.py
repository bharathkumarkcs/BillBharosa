"""Indian GST invoices (Divya52/indian-gst-invoices, CC BY 4.0), BRD 12.

Three groups on disk under datasets/gst/:
- synthetic/  2,000 bills, `split` val or test, `level` clean, scan or photo   -> set "gst"
- injection/  24 bills with hidden instructions (`attack`, `attack_target`)    -> set "attack"
- regional/   40 bills in Hindi or Kannada                                     -> set "regional"
The answer is a JSON text in the `label` column (BRD 12.3).
"""

from __future__ import annotations

import json
from collections.abc import Iterator, Mapping
from pathlib import Path
from typing import Any

from core.schema import ITEM_KEYS, PARTY_KEYS, TOTALS_KEYS, FieldRef
from evaluation.loaders.base import (
    DATA_DIR,
    EvalBill,
    as_text,
    from_file,
    item_ref,
    need,
    read_jsonl,
)

GROUPS = {"gst": "synthetic", "attack": "injection", "regional": "regional"}
TOP_KEYS = ("invoice_number", "invoice_date", "place_of_supply", "reverse_charge",
            "supply_type")
META_KEYS = ("level", "layout", "header", "font", "supply_type", "n_items", "attack",
             "attack_style", "attack_target", "script")
# Answer-key fix (DECISIONS D-089): the thermal layout never prints these, yet the key
# gives a value (reverse_charge "No"). Checked on the pictures: they are not on the page.
NOT_PRINTED = {"thermal": ("reverse_charge",)}


def drop_unprinted(truth: Mapping[FieldRef, str | None], layout: str | None
                   ) -> dict[FieldRef, str | None]:
    """A new truth where the fields the layout never prints are None."""
    gone = NOT_PRINTED.get(layout or "", ())
    return {ref: (None if ref[0] in gone else value) for ref, value in truth.items()}


def layouts(root: Path = DATA_DIR) -> dict[str, str]:
    """Bill id -> layout for every GST group that is on disk (used by the stress set)."""
    out: dict[str, str] = {}
    for group in GROUPS.values():
        meta_file = root / "gst" / group / "metadata.jsonl"
        if meta_file.exists():
            out.update({r["id"]: r["layout"] for r in read_jsonl(meta_file) if r.get("layout")})
    return out


def truth_from_label(label: Mapping[str, Any]) -> dict[FieldRef, str | None]:
    """Map the dataset's answer to our field names (they are the same names here)."""
    truth: dict[FieldRef, str | None] = {}
    for key in TOP_KEYS:
        if key in label:
            truth[(key, None)] = as_text(label[key])
    for party in ("supplier", "buyer"):
        block = label.get(party) or {}
        for key in PARTY_KEYS:
            if key in block:
                truth[(f"{party}.{key}", None)] = as_text(block[key])
    totals = label.get("totals") or {}
    for key in TOTALS_KEYS:
        if key in totals:
            truth[(f"totals.{key}", None)] = as_text(totals[key])
    for n, row in enumerate(label.get("line_items") or [], start=1):
        for key in ITEM_KEYS:
            if key in row:
                truth[item_ref(key, n)] = as_text(row[key])
    return truth


def load(name: str = "gst", split: str | None = None, root: Path = DATA_DIR,
         limit: int | None = None) -> Iterator[EvalBill]:
    folder = need(root / "gst" / GROUPS[name], name)
    meta_file = need(folder / "metadata.jsonl", name)
    count = 0
    for row in read_jsonl(meta_file):
        if split and row.get("split") != split:
            continue
        label = json.loads(row["label"]) if isinstance(row["label"], str) else row["label"]
        yield EvalBill(
            dataset=name, bill_id=row["id"], split=row.get("split", "test"),
            load_image=from_file(folder / row["file_name"]),
            truth=drop_unprinted(truth_from_label(label), row.get("layout")),
            meta={k: row[k] for k in META_KEYS if k in row},
        )
        count += 1
        if limit is not None and count >= limit:
            return
