"""`cache_only`: replays saved Patram answers, so anyone can repeat the test numbers
without a GPU (BRD 10.2). A missing answer is an error, never a guess."""

from __future__ import annotations

from pathlib import Path

from core.readers.cache import CachedReader


def make_cache_only(cache_dir: Path, model: str) -> CachedReader:
    return CachedReader(inner=None, cache_dir=cache_dir, model=model)
