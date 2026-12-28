"""F2 tools: the missing-call list (evaluate.py --list-missing) and load_kaggle_out --no-compare.

The mock reader only fills a temporary cache here; no number from it is a result.
"""

from __future__ import annotations

import json
import zipfile
from datetime import date
from pathlib import Path

import pytest

import evaluate
from core import config
from core.pipeline import read_bill
from core.readers import CACHE_MODEL
from core.readers.cache import CachedReader
from core.readers.cache_only import make_cache_only
from core.readers.mock import MockReader
from evaluation import missing
from evaluation.loaders import samples
from scripts import load_kaggle_out as lk

TODAY = date(2026, 12, 31)
SETTINGS = config.load_settings()


def _bill(n: int = 1):
    return next(b for i, b in enumerate(samples.load(), start=1) if i == n)


def _recorder(cache_dir: Path, bill) -> missing.MissingRecorder:
    rec = missing.MissingRecorder(make_cache_only(cache_dir, CACHE_MODEL), CACHE_MODEL)
    rec.bill = bill
    return rec


def test_empty_cache_lists_read1_read2_and_header_once(tmp_path):
    bill = _bill()
    rec = _recorder(tmp_path, bill)
    result = read_bill(bill.image(), rec, settings=SETTINGS, today=TODAY)
    assert result.decision is not None  # the bill goes on with empty answers
    assert rec.summary() == {"read1": 1, "read2": 1, "zoom_header": 1}
    assert {c.bill_id for c in rec.calls} == {bill.bill_id}
    assert all(len(c.key) == 64 and len(c.image_sha256) == 64 for c in rec.calls)


def _fill(cache_dir: Path, bill) -> None:
    read_bill(bill.image(), CachedReader(MockReader(), cache_dir, CACHE_MODEL),
              settings=SETTINGS, today=TODAY)


def _listed(cache_dir: Path, bill) -> missing.MissingRecorder:
    rec = _recorder(cache_dir, bill)
    read_bill(bill.image(), rec, settings=SETTINGS, today=TODAY)
    return rec


def test_full_cache_lists_nothing_and_a_lost_read2_is_listed(tmp_path):
    bill = _bill(2)
    _fill(tmp_path, bill)
    assert _listed(tmp_path, bill).calls == []
    read2_key = next(c.key for c in _listed(tmp_path / "empty", bill).calls
                     if c.read == "read2")
    (tmp_path / read2_key[:2] / f"{read2_key}.json").unlink()
    calls = _listed(tmp_path, bill).calls
    assert [c.key for c in calls] == [read2_key]
    assert calls[0].retry_key is None  # read 2 is text: no JSON retry


def test_no_zoom_items_or_totals_while_a_first_read_is_missing(tmp_path):
    bill = _bill(3)
    _fill(tmp_path, bill)
    header = next(c.key for c in _listed(tmp_path / "empty", bill).calls
                  if c.read == "zoom_header")
    for path in tmp_path.rglob("*.json"):
        if path.stem != header:
            continue
        path.unlink()
    reads = {c.read for c in _listed(tmp_path, bill).calls}
    assert reads == {"zoom_header"}


def test_retry_key_replays_and_a_missing_retry_is_listed(tmp_path):
    bill = _bill(4)
    first = next(c for c in _listed(tmp_path / "empty", bill).calls if c.read == "read1")
    _fill(tmp_path, bill)
    good = (tmp_path / first.key[:2] / f"{first.key}.json").read_text(encoding="utf-8")
    bad = json.dumps({"text": "no json here", "tokens": [["no", 0.5]], "seconds": 1.0,
                      "model_name": CACHE_MODEL})
    (tmp_path / first.key[:2] / f"{first.key}.json").write_text(bad, encoding="utf-8")
    calls = _listed(tmp_path, bill).calls  # first answer saved, retry missing
    assert [(c.read, c.key, c.retry_only) for c in calls] == [("read1", first.retry_key, True)]
    retry_path = tmp_path / first.retry_key[:2] / f"{first.retry_key}.json"
    retry_path.parent.mkdir(exist_ok=True)
    retry_path.write_text(good, encoding="utf-8")
    assert _listed(tmp_path, bill).calls == []
    read_bill(bill.image(), make_cache_only(tmp_path, CACHE_MODEL), settings=SETTINGS,
              today=TODAY)  # the real cache_only replay finds every answer


def test_recorder_needs_a_bill(tmp_path):
    rec = missing.MissingRecorder(make_cache_only(tmp_path, CACHE_MODEL), CACHE_MODEL)
    with pytest.raises(RuntimeError):
        read_bill(_bill().image(), rec, settings=SETTINGS, today=TODAY)


def test_list_round_trip(tmp_path):
    bill = _bill()
    rec = _recorder(tmp_path / "cache", bill)
    read_bill(bill.image(), rec, settings=SETTINGS, today=TODAY)
    data = missing.write_list(tmp_path / "m.json", rec, {"sets": ["samples"]})
    assert data["bills"] == 1 and data["counts"]["read1"] == 1
    assert missing.read_list(tmp_path / "m.json") == rec.calls
    bad = json.loads((tmp_path / "m.json").read_text(encoding="utf-8"))
    bad["version"] = 99
    (tmp_path / "bad.json").write_text(json.dumps(bad), encoding="utf-8")
    with pytest.raises(ValueError):
        missing.read_list(tmp_path / "bad.json")


def test_evaluate_list_missing_writes_list_and_no_results(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr("core.readers.CACHE_DIR", tmp_path / "cache")
    out = tmp_path / "missing.json"
    code = evaluate.main(["--mode", "quick", "--backend", "cache_only", "--sets", "samples",
                          "--results-dir", str(tmp_path / "results"),
                          "--list-missing", str(out)])
    assert code == evaluate.EXIT_OK
    data = json.loads(out.read_text(encoding="utf-8"))
    assert data["bills"] == 5 and data["counts"] == {"read1": 5, "read2": 5, "zoom_header": 5}
    assert not (tmp_path / "results").exists()
    assert "15 calls" in capsys.readouterr().out


def test_list_missing_needs_cache_only(tmp_path):
    with pytest.raises(SystemExit):
        evaluate.parse_args(["--backend", "mock", "--list-missing", str(tmp_path / "m.json")])


@pytest.mark.parametrize("name, ok", [("bill_01", True), ("gst__inv-0001.png", True),
                                      ("sroie__X51005200938", True), ("../etc", False),
                                      ("a/b", False), ("", False), (".hidden", False)])
def test_bill_names_in_manifest(name, ok):
    assert bool(lk.BILL_OK.fullmatch(name)) is ok


@pytest.mark.parametrize("name", ["patram_out.zip", "..zip", ".x.zip"])
def test_no_compare_needs_a_unique_part_name(tmp_path, name, monkeypatch):
    monkeypatch.setattr("sys.argv", ["load_kaggle_out.py", str(tmp_path / name), "--no-compare"])
    with pytest.raises(SystemExit):
        lk.main()


def test_no_compare_fills_cache_and_keeps_manifest_apart(tmp_path, monkeypatch):
    key = "ab" + "0" * 62
    path = tmp_path / "part_1.zip"
    with zipfile.ZipFile(path, "w") as z:
        z.writestr(f"cache/ab/{key}.json", json.dumps({"text": "{}", "tokens": [["{}", 0.9]],
                                                       "seconds": 1.0, "model_name": "m"}))
        z.writestr("manifest.json", json.dumps({"env": {}, "ok": 1, "failed": 0, "records": [
            {"bill": "gst__inv-1", "read": "read1", "key": key, "ok": True}]}))
    cache, out = tmp_path / "cache", tmp_path / "out"
    monkeypatch.setattr(lk, "CACHE_DIR", cache)
    monkeypatch.setattr(lk, "OUT_DIR", out)
    monkeypatch.setattr(lk.load_zip, "__defaults__", (cache, out))
    monkeypatch.setattr("sys.argv", ["load_kaggle_out.py", str(path), "--no-compare"])
    lk.main()
    assert (cache / "ab" / f"{key}.json").exists()
    assert (out / "part_1" / "manifest.json").exists()
    assert not (out / "compare.md").exists()
    with pytest.raises(SystemExit):  # the same part twice
        lk.main()


def test_fingerprint_matches_the_same_picture_across_cpu_paths():
    import cv2

    from core.bands import page_for_reading
    page = _bill(1).image()
    try:
        cv2.setUseOptimized(True)
        fast = page_for_reading(page)
        cv2.setUseOptimized(False)
        slow = page_for_reading(page)
    finally:
        cv2.setUseOptimized(True)
    a, b = missing.fingerprint(fast), missing.fingerprint(slow)
    assert a["size"] == b["size"] and len(a["thumb"]) > 1000
    assert missing.same_picture(a, b)


def test_fingerprint_tells_different_bills_and_sizes_apart():
    from core.bands import bands
    one, two = (missing.fingerprint(bands(_bill(n).image())[0]) for n in (1, 2))
    assert not missing.same_picture(one, two)
    assert not missing.same_picture(one, {**one, "size": [1, 1]})
    assert not missing.same_picture(one, {**one, "thumb": ""})


def test_listed_calls_carry_a_fingerprint(tmp_path):
    rec = _listed(tmp_path / "cache", _bill(1))
    assert rec.calls and all(c.size and c.thumb for c in rec.calls)
