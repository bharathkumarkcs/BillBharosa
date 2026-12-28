"""All test sets by name (BRD 12). `python -m evaluation.loaders <set>` prints 3 bills."""

from __future__ import annotations

import json
from pathlib import Path

from collections.abc import Callable, Iterator
from functools import partial

from evaluation.loaders import cord, gst, invoicebench, samples, sroie, stress, wrongdocs
from evaluation.loaders.base import DatasetMissing, EvalBill, describe

Loader = Callable[..., Iterator[EvalBill]]

LOADERS: dict[str, Loader] = {
    "gst": partial(gst.load, "gst"),
    "attack": partial(gst.load, "attack"),
    "regional": partial(gst.load, "regional"),
    "invoicebench": invoicebench.load,
    "sroie": sroie.load,
    "cord": cord.load,
    "stress": stress.load,
    "wrongdocs": wrongdocs.load,
    "samples": samples.load,  # not a BRD 12 set: the 5 sample bills, no download needed
}

# Final-test split of each set (BRD 12.2); None means the set has one part only.
TEST_SPLIT: dict[str, str | None] = {
    "gst": "test", "attack": None, "regional": None, "invoicebench": None,
    "sroie": "test", "cord": "test", "stress": None, "wrongdocs": None,
    "samples": None,
}
BRD_SETS = ("gst", "attack", "regional", "invoicebench", "sroie", "cord", "stress", "wrongdocs")
TUNE_SPLIT: dict[str, str | None] = {"gst": "val", "sroie": "train", "cord": "validation"}
# Prospective split (DECISIONS D-098): bills no Patram call and no rule choice ever used,
# picked by scripts/make_fresh_split.py into config/fresh_split.json before any read.
FRESH_SPLIT: dict[str, str | None] = {"gst": "train", "sroie": "train", "cord": "validation"}
FRESH_FILE = Path(__file__).resolve().parents[2] / "config" / "fresh_split.json"


def fresh_ids(path: Path = FRESH_FILE) -> dict[str, frozenset[str]]:
    """Set name -> the bill ids of the prospective split (empty if the file is missing)."""
    if not path.exists():
        return {}
    data = json.loads(path.read_text(encoding="utf-8"))
    return {name: frozenset(ids) for name, ids in data["bills"].items()}


def load(name: str, **kwargs) -> Iterator[EvalBill]:
    if name not in LOADERS:
        raise KeyError(f"unknown set {name!r}; sets: {', '.join(LOADERS)}")
    return LOADERS[name](**kwargs)


__all__ = ["BRD_SETS", "FRESH_SPLIT", "LOADERS", "TEST_SPLIT", "TUNE_SPLIT", "DatasetMissing", "fresh_ids", "EvalBill", "describe",
           "load"]
