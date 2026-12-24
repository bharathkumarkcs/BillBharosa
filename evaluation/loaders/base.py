"""What every dataset loader gives: bills with an image and the right answers (BRD 12).

A loader never changes the right answers. A value the dataset says is not printed is
`None` in `truth`, and the right label for it is NOT_ON_BILL (BRD 12.3).
"""

from __future__ import annotations

import json
from collections.abc import Callable, Iterator, Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from core import config
from core.schema import FieldRef

DATA_DIR = config.ROOT / "datasets"
UNREADABLE_TRUTH = "UNREADABLE"  # stress set: the value is covered (BRD 12.4 "Stain")


class DatasetMissing(FileNotFoundError):
    """The set is not on disk yet; `python scripts/get_data.py` downloads it."""

    def __init__(self, name: str, path: Path) -> None:
        super().__init__(f"{name} is not downloaded ({path} is missing). "
                         f"Run: python scripts/get_data.py --sets {name}")


@dataclass(frozen=True)
class EvalBill:
    dataset: str
    bill_id: str
    split: str
    load_image: Callable[[], bytes] = field(repr=False, compare=False)
    truth: Mapping[FieldRef, str | None]
    meta: Mapping[str, Any] = field(default_factory=dict)

    def image(self) -> bytes:
        return self.load_image()


def from_file(path: Path) -> Callable[[], bytes]:
    return lambda: Path(path).read_bytes()


def from_bytes(data: bytes) -> Callable[[], bytes]:
    return lambda: data


def need(path: Path, name: str) -> Path:
    if not path.exists():
        raise DatasetMissing(name, path)
    return path


def read_jsonl(path: Path) -> Iterator[dict[str, Any]]:
    with path.open(encoding="utf-8") as handle:
        for line in handle:
            if line.strip():
                yield json.loads(line)


def as_text(value: Any) -> str | None:
    """A right answer as text: numbers without float noise, booleans as Yes/No."""
    if value is None:
        return None
    if isinstance(value, bool):
        return "Yes" if value else "No"
    if isinstance(value, float):
        return format(value, ".10g") if value != int(value) or abs(value) >= 1e15 \
            else str(int(value))
    return str(value).strip()


def item_ref(key: str, item_no: int) -> FieldRef:
    return (f"line_items[].{key}", item_no)


def describe(bill: EvalBill, limit: int = 40) -> str:
    """A short printout of one bill and its mapped answers."""
    lines = [f"{bill.dataset} {bill.bill_id} split={bill.split} "
             + " ".join(f"{k}={v}" for k, v in bill.meta.items() if v not in (None, ""))]
    for (name, item_no), value in list(bill.truth.items())[:limit]:
        where = name if item_no is None else name.replace("[]", f"[{item_no}]")
        lines.append(f"  {where:38} {'NOT_ON_BILL' if value is None else value}")
    if len(bill.truth) > limit:
        lines.append(f"  ... {len(bill.truth) - limit} more values")
    return "\n".join(lines)
