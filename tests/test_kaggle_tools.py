"""Kaggle notebook builder and the loader that brings its answers back (BRD 10.4)."""

from __future__ import annotations

import json
import zipfile

import pytest

from scripts import load_kaggle_out as lk
from scripts import make_kaggle_notebook as mk


@pytest.fixture(scope="module")
def payload():
    return mk.build_payload()


def test_notebook_fits_kaggle_limit_and_has_45_jobs(payload):
    text = json.dumps(mk.build_notebook(payload), indent=1)
    assert len(text.encode("utf-8")) < mk.MAX_NOTEBOOK_BYTES
    assert len(payload["jobs"]) == 45  # 5 bills x (read 1, read 2, header, 3 items, 3 totals)
    assert {j["read"] for j in payload["jobs"]} == {"read1", "read2", "zoom_header",
                                                    "zoom_items", "zoom_totals"}
    assert all("retry_key" in j for j in payload["jobs"] if j["read"] != "read2")
    assert mk._payload_bytes(payload).decode() not in text  # images live in the dataset


def test_zoom_jobs_use_the_pipeline_bands_and_keys(payload):
    from core import config
    from core.bands import bands
    from core.intake import check_file
    from core.prompts import load_prompt
    from core.readers import CACHE_MODEL
    from core.readers.cache import cache_key
    from core.schema import ReadName

    settings = config.load_settings()
    png = check_file((lk.SAMPLES / "bill_02.png").read_bytes(), settings).first_page.png
    parts = bands(png, settings)
    want = {cache_key(b, load_prompt(ReadName.ZOOM_TOTALS), 800, CACHE_MODEL) for b in parts}
    got = {j["key"] for j in payload["jobs"]
           if j["bill"] == "bill_02" and j["read"] == "zoom_totals"}
    assert got == want


def test_notebook_never_prints_the_token():
    nb = json.dumps(mk.build_notebook({"jobs": [], "images": {}, "cache_model": "x"}))
    assert "print(hf_token" not in nb and "print(token" not in nb
    assert 'get_secret("HF_TOKEN")' in mk.LOAD


def _zip(tmp_path, payload, answers: dict[str, str], extra: dict[str, bytes] | None = None):
    path = tmp_path / "patram_out.zip"
    records = []
    with zipfile.ZipFile(path, "w") as z:
        for job in payload["jobs"]:
            text = answers.get(f"{job['bill']}/{job['read']}", "")
            entry = {"text": text, "tokens": [[text, 0.99]], "seconds": 1.0,
                     "model_name": payload["cache_model"]}
            z.writestr(f"cache/{job['key'][:2]}/{job['key']}.json", json.dumps(entry))
            records.append({"bill": job["bill"], "read": job["read"], "key": job["key"],
                            "ok": True, "seconds": 1.0})
        z.writestr("manifest.json", json.dumps({"env": {}, "records": records, "ok": 45,
                                                "failed": 0}))
        for name, data in (extra or {}).items():
            z.writestr(name, data)
    return path


def test_perfect_read1_is_all_right_and_wrong_header_is_found(tmp_path, payload, monkeypatch):
    truth = (lk.SAMPLES / "bill_01.json").read_text(encoding="utf-8")
    header = json.dumps({"supplier_name": "Shree Solutions", "supplier_gstin":
                         "19KZYCG1000W1Z1", "invoice_number": "738", "invoice_date":
                         "05/04/2025", "buyer_name": None, "buyer_gstin": None,
                         "place_of_supply": None})
    path = _zip(tmp_path, payload, {"bill_01/read1": truth, "bill_01/zoom_header": header})
    cache = tmp_path / "cache"
    manifest = lk.load_zip(path, cache, tmp_path / "out")
    assert manifest["copied_cache_entries"] == 45
    monkeypatch.setattr(lk, "run_pipeline", lambda bill: "skipped")
    rep = lk.report(manifest, cache)
    checks = rep["bills"]["bill_01"]["checks"]
    read1 = [c for c in checks if c["read"] == "read1"]
    assert read1 and all(c["right"] for c in read1)
    wrong = {c["field"] for c in checks if c["read"] == "zoom_header" and not c["right"]}
    assert "invoice_number" in wrong and "invoice_date" not in wrong
    assert "Wrong or missing values" in lk.to_markdown(rep)


def test_zip_with_unexpected_file_is_refused(tmp_path, payload):
    path = _zip(tmp_path, payload, {}, extra={"../evil.py": b"x"})
    with pytest.raises(lk.BadZip):
        lk.load_zip(path, tmp_path / "cache", tmp_path / "out")


def test_manifest_path_values_are_checked_and_nothing_is_written(tmp_path, payload):
    path = _zip(tmp_path, payload, {})
    bad = tmp_path / "bad.zip"
    with zipfile.ZipFile(path) as src, zipfile.ZipFile(bad, "w") as dst:
        for item in src.infolist():
            data = src.read(item)
            if item.filename == "manifest.json":
                m = json.loads(data)
                m["records"][0]["bill"] = "../../secret"
                data = json.dumps(m).encode()
            dst.writestr(item, data)
    cache = tmp_path / "cache"
    with pytest.raises(lk.BadZip):
        lk.load_zip(bad, cache, tmp_path / "out")
    assert not cache.exists()


def test_non_object_cache_entry_and_newline_name_are_refused(tmp_path, payload):
    key = "a" * 64
    for extra in ({f"cache/aa/{key}.json": b"[]"}, {"manifest.json\n": b"{}"}):
        path = _zip(tmp_path, payload, {}, extra=extra)
        with pytest.raises(lk.BadZip):
            lk.load_zip(path, tmp_path / "cache", tmp_path / "out")
