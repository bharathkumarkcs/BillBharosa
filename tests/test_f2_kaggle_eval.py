"""F2: the Kaggle evaluation notebook builder (scripts/make_kaggle_eval.py). No GPU here."""

from __future__ import annotations

import io
import json
import zipfile

import pytest

from evaluation import missing
from scripts import load_kaggle_out as lk
from scripts import make_kaggle_eval as mke


def _call(read="read1", dataset="gst", bill_id="inv 1/a", retry="b" * 64, retry_only=False):
    return missing.MissingCall(dataset, bill_id, "val", read, "c" * 64, "d" * 64, 800,
                               "a" * 64, retry, retry_only)


@pytest.mark.parametrize("dataset, bill_id", [("gst", "inv 1/a"), ("cord", "test_31"),
                                              ("sroie", "X51005200938"), ("stress", "x_blur")])
def test_safe_bill_names_pass_the_loader_check(dataset, bill_id):
    assert lk.BILL_OK.fullmatch(mke.safe_bill(dataset, bill_id))


def test_loader_kwargs_follow_the_brd_splits():
    assert mke.loader_kwargs({"gst", "sroie", "cord"}, "tune") == {
        "cord": {"split": "validation"}, "gst": {"split": "val"}, "sroie": {"split": "train"}}
    assert mke.loader_kwargs({"gst", "attack", "wrongdocs"}, "test") == {
        "attack": {}, "gst": {"split": "test"}, "wrongdocs": {}}


def test_jobs_keep_keys_pixels_and_retry_only_for_json_reads():
    jobs = mke.jobs_from_calls([_call(), _call("read2", retry=None),
                                _call(retry=None, retry_only=True)])
    assert jobs[2]["retry_only"] is True and "retry_only" not in jobs[0]
    assert jobs[0]["key"] == "a" * 64 and jobs[0]["pixels"] == "d" * 64
    assert jobs[0]["retry_key"] == "b" * 64 and "retry_key" not in jobs[1]
    assert jobs[0]["bill"] == "gst__inv_1_a"
    with pytest.raises(SystemExit):
        mke.jobs_from_calls([_call("read9")])


def test_code_zip_holds_code_and_no_secrets_or_caches():
    names = zipfile.ZipFile(io.BytesIO(mke.code_zip())).namelist()
    assert "core/pipeline.py" in names and "scripts/get_data.py" in names
    assert "config/dataset_versions.json" in names and "datasets/wrongdocs/metadata.jsonl" in names
    assert "core/prompts/read1_p1.txt" in names and "samples/bill_01.png" in names
    assert not [n for n in names if "__pycache__" in n or n.endswith(".env") or
                n.startswith(("cache/", "store/", "datasets/gst"))]


def test_every_notebook_cell_compiles():
    nb = mke.build_notebook(b"payload", b"code")
    for n, cell in enumerate(nb["cells"]):
        if cell["cell_type"] == "code":
            compile("".join(cell["source"]), f"cell{n}", "exec")


def test_empty_list_builds_nothing(tmp_path):
    rec = missing.MissingRecorder.__new__(missing.MissingRecorder)
    rec.model, rec.calls = "patram-1.5-7b", []
    missing.write_list(tmp_path / "m.json", rec, {"split": "test"})
    with pytest.raises(SystemExit):
        mke.build_payload(tmp_path / "m.json", False, 1.0, None)


def test_notebook_has_the_hashes_and_never_prints_the_token():
    script = mke.build_script(b"payload", b"code")
    nb = mke.build_notebook(b"payload", b"code")
    cells = "".join("".join(c["source"]) for c in nb["cells"])
    assert "PAYLOAD_SHA256" not in script and "CODE_SHA256" not in script
    assert "SCRIPT_TEXT" not in cells and "PINS_JSON" not in cells
    assert '"pillow": "13.0.0"' in cells
    assert "UserSecretsClient" not in script  # the new process reads the environment
    launch = [ln for ln in cells.splitlines() if not ln.startswith("SCRIPT = ")]
    for line in script.splitlines() + launch:
        if "hf_token()" in line or "HF_TOKEN" in line:
            assert "print(" not in line
    json.dumps(nb)  # serialisable


def test_build_payload_from_a_list(tmp_path):
    rec = missing.MissingRecorder.__new__(missing.MissingRecorder)
    rec.model, rec.calls = "patram-1.5-7b", [_call(), _call("zoom_header")]
    path = tmp_path / "m.json"
    missing.write_list(path, rec, {"split": "tune", "sets": ["gst"]})
    payload = mke.build_payload(path, speed_test=False, budget_hours=2.0, max_jobs=1)
    assert len(payload["jobs"]) == 1 and payload["budget_hours"] == 2.0
    assert set(payload["prompts"]) == {"read1", "read2", "zoom_header", "zoom_items",
                                       "zoom_totals"}
    assert payload["loader_kwargs"] == {"gst": {"split": "val"}}


def test_parts_split_whole_bills_without_gaps_or_overlap():
    jobs = [{"bill": f"b{i // 3}", "read": r} for i, r in
            zip(range(30), ["read1", "read2", "zoom_header"] * 10)]
    parts = [mke.part_of(jobs, (k, 4)) for k in range(1, 5)]
    assert sum(len(p) for p in parts) == len(jobs)
    bills = [{j["bill"] for j in p} for p in parts]
    assert all(len(p) % 3 == 0 and p for p in parts)
    assert set().union(*bills) == {j["bill"] for j in jobs}
    assert all(not (bills[i] & bills[j]) for i in range(4) for j in range(i + 1, 4))
    assert mke.part_of(jobs, None) == jobs


def test_part_argument_is_checked():
    assert mke.parse_part("2/4") == (2, 4) and mke.parse_part(None) is None
    for bad in ("2", "a/b"):
        with pytest.raises(SystemExit):
            mke.parse_part(bad)
    with pytest.raises(SystemExit):
        mke.part_of([{"bill": "x"}], (5, 4))


def test_download_patterns_fetch_only_the_split_read(tmp_path):
    meta = tmp_path / "gst" / "synthetic"
    meta.mkdir(parents=True)
    rows = [{"file_name": f"images/s{i}.png", "split": s}
            for i, s in enumerate(["val", "test", "train", "test"])]
    (meta / "metadata.jsonl").write_text("\n".join(json.dumps(r) for r in rows) + "\n",
                                         encoding="utf-8")
    tune = mke.download_patterns([{"dataset": "gst"}], {"gst": {"split": "val"}}, tmp_path)
    assert tune["gst"][3:] == ["synthetic/images/s0.png"]
    assert tune["gst"][:3] == ["synthetic/metadata.jsonl", "injection/*", "regional/*"]
    stress = mke.download_patterns([{"dataset": "stress"}], {}, tmp_path)
    assert stress["gst"][3:] == ["synthetic/images/s1.png", "synthetic/images/s3.png"]
    attack = mke.download_patterns([{"dataset": "attack"}], {}, tmp_path)
    assert attack["gst"][3:] == []
    assert mke.download_patterns([{"dataset": "sroie"}], {}, tmp_path) == {}


def test_batch_size_is_carried_in_the_payload_and_used_by_the_notebook(tmp_path):
    rec = missing.MissingRecorder.__new__(missing.MissingRecorder)
    rec.model, rec.calls = "patram-1.5-7b", [_call()]
    path = tmp_path / "m.json"
    missing.write_list(path, rec, {"split": "tune", "sets": ["gst"]})
    assert mke.build_payload(path, False, 1.0, None)["batch_size"] == 1
    assert mke.build_payload(path, False, 1.0, None, batch_size=2)["batch_size"] == 2
    with pytest.raises(SystemExit):
        mke.build_payload(path, False, 1.0, None, batch_size=3)
    assert 'BATCH_SIZE = PAYLOAD.get("batch_size", 1)' in mke.SPEED
