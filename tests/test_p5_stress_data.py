"""P5: stress set damages, value finding, the print command and get_data (no download)."""

from __future__ import annotations

import io
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest
from PIL import Image, ImageDraw

from evaluation import make_stress
from evaluation.loaders import __main__ as cli
from evaluation.loaders import stress
from evaluation.loaders.base import UNREADABLE_TRUTH, EvalBill, from_bytes
from scripts import get_data
from tests.test_p5_loaders import write_gst

W, H = 800, 1000
# Where the made-up words sit on the made-up page.
WORDS = [("Invoice", (40, 40, 140, 60)), ("INV-0042", (150, 40, 260, 60)),
         ("Made", (40, 100, 90, 120)), ("Up", (95, 100, 120, 120)),
         ("Traders", (125, 100, 220, 120)), ("Total", (500, 900, 560, 920)),
         ("1,260.00", (570, 900, 680, 920)), ("Date", (500, 40, 550, 60)),
         (":", (552, 40, 556, 60)), ("04/03/2026", (560, 40, 680, 60))]
# The shape the GST loader really gives: floats without ".0", ISO dates.
TRUTH = {("invoice_number", None): "INV-0042", ("supplier.name", None): "Made Up Traders",
         ("totals.grand_total", None): "1260", ("buyer.gstin", None): None,
         ("invoice_date", None): "2026-03-04", ("supplier.address", None): "1 Road"}


def page() -> bytes:
    img = Image.new("RGB", (W, H), "white")
    pen = ImageDraw.Draw(img)
    for text, box in WORDS:
        pen.text(box[:2], text, fill="black")
    out = io.BytesIO()
    img.save(out, format="PNG")
    return out.getvalue()


def bill() -> EvalBill:
    return EvalBill("gst", "synthetic_0001", "test", from_bytes(page()), TRUTH)


def test_find_boxes_joins_words_and_ignores_commas():
    assert make_stress.find_boxes(WORDS, "Made Up Traders") == [(40, 100, 220, 120)]
    assert make_stress.find_boxes(WORDS, "1260.00") == [(570, 900, 680, 920)]
    assert make_stress.find_boxes(WORDS, "1260") == [(570, 900, 680, 920)]


def test_find_boxes_reads_printed_dates_and_skips_punctuation():
    assert make_stress.find_boxes(WORDS, "2026-03-04") == [(560, 40, 680, 60)]
    words = [("No", (0, 0, 10, 10)), (":", (12, 0, 14, 10)), ("INV-0042", (20, 0, 60, 10))]
    assert make_stress.find_boxes(words, "INV-0042") == [(20, 0, 60, 10)]
    assert {"4mar2026", "04032026", "040326"} <= make_stress.printed_forms("2026-03-04")
    assert make_stress.find_boxes(WORDS, "missing") == []
    assert make_stress.find_boxes(WORDS, "") == []


@pytest.mark.parametrize("name", make_stress.SAME_ANSWER)
def test_simple_damages_change_pixels_and_repeat_with_the_seed(name):
    img = Image.open(io.BytesIO(page())).convert("RGB")
    fn = make_stress.SIMPLE[name]
    one = fn(img, make_stress.rng_for(1, "b", name))
    two = fn(img, make_stress.rng_for(1, "b", name))
    assert np.array_equal(np.asarray(one), np.asarray(two))
    if name != "tilt":
        assert one.size == img.size
    assert not np.array_equal(np.asarray(one.resize(img.size)), np.asarray(img))


def test_dark_is_darker():
    img = Image.open(io.BytesIO(page())).convert("RGB")
    out = make_stress.dark(img, make_stress.rng_for(1, "b", "dark"))
    assert np.asarray(out).mean() < 0.62 * np.asarray(img).mean()


def test_stain_covers_one_needed_value():
    img = Image.open(io.BytesIO(page())).convert("RGB")
    got = make_stress.stain(img, dict(TRUTH), WORDS, make_stress.rng_for(1, "b", "stain"))
    assert got is not None and got.note == "stain totals.grand_total"
    assert got.truth[("totals.grand_total", None)] == UNREADABLE_TRUTH
    assert got.truth[("invoice_number", None)] == "INV-0042"
    assert np.asarray(got.image)[910, 620].max() < 80  # the spot is dark


def test_stain_needs_a_value_found_once():
    img = Image.open(io.BytesIO(page())).convert("RGB")
    assert make_stress.stain(img, dict(TRUTH), [], make_stress.rng_for(1, "b", "s")) is None


def test_cut_loses_values_in_the_cut_part():
    img = Image.open(io.BytesIO(page())).convert("RGB")
    for seed in range(20):  # some seeds cut the bottom, some the right
        got = make_stress.cut(img, dict(TRUTH), WORDS, make_stress.rng_for(seed, "b", "cut"))
        assert got.truth[("invoice_number", None)] == "INV-0042"
        assert got.truth[("totals.grand_total", None)] is None  # bottom right: always lost
        assert got.truth[("buyer.gstin", None)] is None
        assert ("supplier.address", None) not in got.truth  # not found: left out of the score
        assert "1 unscored" in got.note
        assert got.image.size[0] < W or got.image.size[1] < H


def test_make_writes_all_eight_damages_with_a_locator(tmp_path):
    counts = make_stress.make([bill()], tmp_path / "stress", seed=7, locate=lambda img: WORDS)
    assert counts == dict.fromkeys(make_stress.DAMAGES, 1)
    loaded = list(stress.load(root=tmp_path))
    assert [b.meta["damage"] for b in loaded] == list(make_stress.DAMAGES)
    stained = next(stress.load(root=tmp_path, damage="stain"))
    assert stained.truth[("totals.grand_total", None)] == UNREADABLE_TRUTH
    assert stained.meta["source_id"] == "synthetic_0001"
    assert stained.image().startswith(b"\x89PNG")


def test_make_without_tesseract_makes_six(tmp_path):
    counts = make_stress.make([bill()], tmp_path / "stress", locate=None)
    assert counts["stain"] == 0 and counts["cut"] == 0
    assert sum(counts.values()) == 6


def test_make_is_repeatable(tmp_path):
    make_stress.make([bill()], tmp_path / "a", seed=3, locate=lambda img: WORDS)
    make_stress.make([bill()], tmp_path / "b", seed=3, locate=lambda img: WORDS)
    for name in ("tilt", "photocopy", "cut"):
        one = (tmp_path / "a" / "images" / f"synthetic_0001_{name}.png").read_bytes()
        assert one == (tmp_path / "b" / "images" / f"synthetic_0001_{name}.png").read_bytes()


def test_main_uses_clean_test_bills_only(tmp_path, monkeypatch, capsys):
    write_gst(tmp_path)  # test split rows 1 and 3; only row 1 is clean
    monkeypatch.setattr(make_stress, "has_tesseract", lambda: False)
    assert make_stress.main(["--root", str(tmp_path), "--bills", "5"]) == 0
    out = capsys.readouterr().out
    assert "blur 1" in out and "SKIPPED" in out
    assert {b.meta["source_id"] for b in stress.load(root=tmp_path)} == {"synthetic_0001"}


def test_stress_missing_says_how_to_make(tmp_path):
    with pytest.raises(FileNotFoundError, match="make_stress"):
        list(stress.load(root=tmp_path))


# ---------- print command ----------

def test_print_command_shows_three_bills(tmp_path, capsys):
    write_gst(tmp_path, rows=8)
    assert cli.main(["gst", "--root", str(tmp_path)]) == 0
    out = capsys.readouterr().out
    assert "== gst: 3 bill(s)" in out and "totals.grand_total" in out
    assert "buyer.gstin" in out and "NOT_ON_BILL" in out


def test_print_command_reports_missing_set(tmp_path, capsys):
    assert cli.main(["cord", "--root", str(tmp_path)]) == 1
    assert "get_data.py" in capsys.readouterr().out


# ---------- get_data ----------

class FakeApi:
    def dataset_info(self, repo, files_metadata):
        assert files_metadata
        files = [("synthetic/metadata.jsonl", 1_000), ("synthetic/images/a.png", 2_500_000),
                 ("README.md", 10), ("output/png/x.png", 400_000), ("output/manifest.csv", 50),
                 ("src/generate.py", 99), ("data/test-00000-of-00001.parquet", 9_000_000),
                 ("data/train-00000-of-00001.parquet", 1_000_000)]
        return SimpleNamespace(sha="abc1234567890", siblings=[
            SimpleNamespace(rfilename=f, size=s) for f, s in files])


def test_get_data_lists_sizes_and_downloads_nothing_without_yes(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(get_data, "download", lambda *a: pytest.fail("downloaded"))
    assert get_data.main(["--sets", "gst", "invoicebench", "--out", str(tmp_path)],
                         api=FakeApi()) == 0
    out = capsys.readouterr().out
    assert "gst" in out and "2 files" in out and "2.5 MB" in out
    assert "invoicebench" in out and "Nothing downloaded" in out


def test_get_data_patterns_skip_the_authors_code():
    sha, files = get_data.plan("invoicebench", FakeApi())
    assert sha == "abc1234567890"
    assert [f for f, _ in files] == ["output/png/x.png", "output/manifest.csv"]
    _, cord_files = get_data.plan("cord", FakeApi())
    assert [f for f, _ in cord_files] == ["data/test-00000-of-00001.parquet"]


def test_get_data_with_yes_downloads_and_records_versions(tmp_path, monkeypatch):
    calls = []
    monkeypatch.setattr(get_data, "download", lambda name, sha, out: calls.append((name, sha)))
    monkeypatch.setattr(get_data, "VERSIONS_FILE", tmp_path / "versions.json")
    get_data.record({"old": {"commit": "x"}})
    assert get_data.main(["--sets", "sroie", "--yes", "--out", str(tmp_path)],
                         api=FakeApi()) == 0
    assert calls == [("sroie", "abc1234567890")]
    import json
    saved = json.loads((tmp_path / "versions.json").read_text(encoding="utf-8"))
    assert saved["sroie"]["commit"] == "abc1234567890" and saved["sroie"]["files"] == 2
    assert "old" in saved


def test_get_data_download_uses_the_pinned_commit(tmp_path, monkeypatch):
    seen = {}
    import huggingface_hub
    monkeypatch.setattr(huggingface_hub, "snapshot_download", lambda **kw: seen.update(kw))
    get_data.download("gst", "abc", Path(tmp_path))
    assert seen["revision"] == "abc" and seen["repo_type"] == "dataset"
    assert seen["local_dir"] == Path(tmp_path) / "gst"
