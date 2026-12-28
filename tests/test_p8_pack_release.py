"""P8: scripts/pack_release.py packs the saved answers a cache_only run reads.

The mock reader only fills a temporary cache here; no number from it is a result.
"""

from __future__ import annotations

import json
import zipfile
from datetime import date
from pathlib import Path

from core import config
from core.pipeline import read_bill
from core.readers import CACHE_MODEL
from core.readers.cache import CachedReader
from core.readers.mock import MockReader
from evaluation.loaders import samples
from scripts import pack_release

TODAY = date(2026, 12, 31)


def _fill(cache_dir: Path) -> None:
    reader = CachedReader(MockReader(), cache_dir, CACHE_MODEL)
    for bill in samples.load():
        read_bill(bill.image(), reader, settings=config.load_settings(), today=TODAY)


def _pack(cache_dir: Path, out: Path) -> int:
    return pack_release.main([str(out), "--sets", "samples", "--mode", "quick",
                              "--cache-dir", str(cache_dir)])


def test_pack_holds_every_used_answer_and_a_manifest(tmp_path):
    cache = tmp_path / "cache"
    _fill(cache)
    saved = {p.stem for p in cache.rglob("*.json")}
    out = tmp_path / "rel" / "answers.zip"
    assert _pack(cache, out) == 0
    with zipfile.ZipFile(out) as zf:
        names = zf.namelist()
        manifest = json.loads(zf.read("manifest.json"))
        first = next(n for n in names if n.startswith("cache/"))
        key = Path(first).stem
        assert zf.read(first) == (cache / key[:2] / f"{key}.json").read_bytes()
    packed = {Path(n).stem for n in names if n.startswith("cache/")}
    assert packed and packed <= saved
    assert manifest["answers"] == len(packed)
    assert manifest["missing_calls"] == 0
    assert manifest["bills"] == {"samples": 5}
    assert not out.with_suffix(".zip.tmp").exists()


def test_pack_is_byte_reproducible(tmp_path):
    cache = tmp_path / "cache"
    _fill(cache)
    _pack(cache, tmp_path / "a.zip")
    _pack(cache, tmp_path / "b.zip")
    assert (tmp_path / "a.zip").read_bytes() == (tmp_path / "b.zip").read_bytes()


def test_empty_cache_counts_missing_calls(tmp_path):
    out = tmp_path / "answers.zip"
    assert _pack(tmp_path / "empty", out) == 0
    with zipfile.ZipFile(out) as zf:
        manifest = json.loads(zf.read("manifest.json"))
        assert zf.namelist() == ["manifest.json"]
    assert manifest["answers"] == 0
    assert manifest["missing_calls"] >= 5
