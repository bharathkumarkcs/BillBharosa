"""Prospective split, sharpness, page table and freeze (DECISIONS D-098, D-099)."""

from __future__ import annotations

import io
import json

import numpy as np
from PIL import Image, ImageFilter

from core.intake import sharpness
from evaluation import tables
from evaluation.loaders import fresh_ids
from scripts import freeze


def _png(blur: float) -> bytes:
    img = Image.new("L", (200, 120), 255)
    arr = np.array(img)
    arr[::8, :] = 0  # sharp black lines like printed text
    img = Image.fromarray(arr)
    if blur:
        img = img.filter(ImageFilter.GaussianBlur(blur))
    out = io.BytesIO()
    img.save(out, format="PNG")
    return out.getvalue()


def test_sharpness_is_lower_on_a_blurred_page():
    assert sharpness(_png(0)) > sharpness(_png(2.5)) > 0


def test_sharpness_of_bad_bytes_is_none():
    assert sharpness(b"not an image") is None


def test_fresh_ids_reads_the_split_file(tmp_path):
    path = tmp_path / "fresh.json"
    path.write_text(json.dumps({"bills": {"gst": ["a", "b"], "sroie": ["x"]}}), "utf-8")
    assert fresh_ids(path) == {"gst": frozenset({"a", "b"}), "sroie": frozenset({"x"})}


def test_fresh_ids_without_a_file_is_empty(tmp_path):
    assert fresh_ids(tmp_path / "missing.json") == {}


def test_wilson_range_holds_the_share():
    low, high = tables.wilson(1, 100)
    assert low < 0.01 < high
    assert tables.wilson(0, 0) is None
    assert tables.wilson(0, 50)[0] == 0.0


def test_freeze_lines_cover_rules_and_prompts():
    names = {line.split("  ", 1)[1] for line in freeze.lines()}
    assert "core/decide.py" in names
    assert "config/thresholds.yaml" in names
    assert any(n.startswith("core/prompts/") for n in names)
    assert not any("__pycache__" in n for n in names)


# ---------- D-099: blurred pages and split Indian-script letters ----------

from core import config  # noqa: E402
from core.answers import TokenProb, parse_json_answer, refs_and_probs, value_probs  # noqa: E402
from core.decide import blur_pass_mark  # noqa: E402
from core.schema import ReadName  # noqa: E402
from evaluation import versions  # noqa: E402


def test_blurred_page_needs_more_points():
    s = config.load_settings().model_copy(update={"blur_below": 60, "blur_extra_points": 10})
    assert blur_pass_mark(80, 12.0, s) == 90
    assert blur_pass_mark(80, 400.0, s) == 80
    assert blur_pass_mark(80, None, s) == 80


def test_frozen_v3_has_no_blur_or_split_rule():
    s = versions.frozen_v3(config.load_settings())
    assert s.blur_below is None and not s.split_letter_probs and not s.indic_names_strict
    assert blur_pass_mark(80, 1.0, s) == 80


def test_v4_uses_the_intake_blur_limit():
    from core.intake import BLUR_LIMIT
    s = versions.v4_settings(config.load_settings())
    assert s.blur_below == BLUR_LIMIT and s.blur_extra_points == 10 and s.split_letter_probs


def _split_answer():
    text = '{"supplier": {"name": "कृष्णा"}, "invoice_number": "A1"}'
    pieces = ['{"supplier": {"name": "', "कृ", "\ufffd", "\ufffd", "णा", '"}, "invoice_number": "',
              "A1", '"}']
    # The two U+FFFD pieces stand for the letter "ष" split over two tokens.
    return text, [TokenProb(p, 0.9 if p != "\ufffd" else 0.4) for p in pieces]


def test_split_letters_keep_strict_probs_empty_but_fill_split_probs():
    text, tokens = _split_answer()
    parsed = parse_json_answer(text, tokens, ReadName.READ1)
    assert parsed.value_probs == {}  # V0-V3: as frozen
    assert parsed.split_probs["supplier.name"] == 0.4
    assert parsed.split_probs["invoice_number"] == 0.9
    assert refs_and_probs(parsed, ReadName.READ1) == {}
    assert refs_and_probs(parsed, ReadName.READ1, split_letters=True)[("supplier.name", None)] \
        == 0.4


def test_tokens_that_really_differ_give_no_probs():
    text = '{"invoice_number": "A1"}'
    tokens = [TokenProb('{"invoice_number": "', 0.9), TokenProb("B2", 0.9),
              TokenProb('"}', 0.9)]
    parsed = parse_json_answer(text, tokens, ReadName.READ1)
    assert parsed.value_probs == {} and parsed.split_probs == {}


def _edge_answer(name_pieces: list[str], low: int) -> tuple[str, list[TokenProb]]:
    pieces = ['{"supplier": {"name": "', *name_pieces, '"}}']
    probs = [0.95] * len(pieces)
    probs[1 + low] = 0.1
    return "".join(pieces).replace("\ufffd\ufffd\ufffd", "ष").replace("\ufffd\ufffd", "ष"), \
        [TokenProb(p, q) for p, q in zip(pieces, probs)]


def test_split_letter_at_the_start_keeps_its_low_prob():
    for pieces in (["\ufffd", "\ufffd", "x"], ["\ufffd", "\ufffd", "\ufffd", "x"]):
        text, tokens = _edge_answer(pieces, low=0)
        assert value_probs(text, 0, tokens, split_letters=True)["supplier.name"] == 0.1


def test_split_letter_at_the_end_keeps_its_low_prob():
    text, tokens = _edge_answer(["x", "\ufffd", "\ufffd", "\ufffd"], low=3)
    assert value_probs(text, 0, tokens, split_letters=True)["supplier.name"] == 0.1
