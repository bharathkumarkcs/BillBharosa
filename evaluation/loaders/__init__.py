"""All test sets by name (BRD 12). `python -m evaluation.loaders <set>` prints 3 bills."""

from __future__ import annotations

from collections.abc import Callable, Iterator
from functools import partial

from evaluation.loaders import cord, gst, invoicebench, sroie, stress, wrongdocs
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
}

# Final-test split of each set (BRD 12.2); None means the set has one part only.
TEST_SPLIT: dict[str, str | None] = {
    "gst": "test", "attack": None, "regional": None, "invoicebench": None,
    "sroie": "test", "cord": "test", "stress": None, "wrongdocs": None,
}
TUNE_SPLIT: dict[str, str | None] = {"gst": "val", "sroie": "train", "cord": "validation"}


def load(name: str, **kwargs) -> Iterator[EvalBill]:
    if name not in LOADERS:
        raise KeyError(f"unknown set {name!r}; sets: {', '.join(LOADERS)}")
    return LOADERS[name](**kwargs)


__all__ = ["LOADERS", "TEST_SPLIT", "TUNE_SPLIT", "DatasetMissing", "EvalBill", "describe",
           "load"]
