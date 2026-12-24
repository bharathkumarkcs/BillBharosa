"""Reading the parquet files of SROIE and CORD one row at a time (little memory)."""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pyarrow.parquet as pq

BATCH = 16


def parquet_rows(folder: Path, split: str, limit: int | None = None
                 ) -> Iterator[dict[str, Any]]:
    """Rows of every `<split>-*.parquet` file in the folder, in file order."""
    files = sorted(folder.rglob(f"{split}-*.parquet"))
    if not files:
        raise FileNotFoundError(f"no {split} parquet files in {folder}")
    count = 0
    for path in files:
        for batch in pq.ParquetFile(path).iter_batches(batch_size=BATCH):
            for row in batch.to_pylist():
                yield row
                count += 1
                if limit is not None and count >= limit:
                    return


def image_bytes(cell: Any) -> bytes:
    """A Hugging Face image cell is {"bytes": ..., "path": ...}."""
    if isinstance(cell, dict) and cell.get("bytes"):
        return cell["bytes"]
    if isinstance(cell, (bytes, bytearray)):
        return bytes(cell)
    raise ValueError("row has no image bytes")
