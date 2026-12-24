"""Regression tests for the P2 review findings (DECISIONS D-040..D-043)."""

from __future__ import annotations

import io
from pathlib import Path

import numpy as np
from PIL import Image

from core import config
from core.answers import extract_json, parse_json_answer
from core.bands import MAX_BAND_HEIGHT, bands
from core.clean import is_unreadable
from core.intake import check_file
from core.markdown_match import match_read2
from core.pipeline import VTYPES, read_bill
from core.readers import CACHE_MODEL, make_reader
from core.readers.cache import CachedReader
from core.readers.mock import MockReader
from core.schema import ReadName, ReaderAnswer, TokenProb

SAMPLES = Path(__file__).resolve().parents[1] / "samples"
TODAY = config.TEST_TODAY
GRAND = ("totals.grand_total", None)


def _png(img: Image.Image) -> bytes:
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


def _spelled(text: str) -> list[TokenProb]:
    return [TokenProb(token=ch, prob=0.9) for ch in text]


# ------------------------------------------------- untrusted answers never crash

def test_nan_infinity_huge_ints_and_deep_nesting_are_not_json_values():
    for text in ('{"invoice_number": NaN}', '{"a": Infinity}', '{"a": -Infinity}',
                 '{"a": ' + "9" * 5000 + "}", '{"a":' + "[" * 5000 + "]" * 5000 + "}"):
        assert extract_json(text) is None
        assert parse_json_answer(text, _spelled(text), ReadName.READ1) is None


def test_overlong_answer_is_not_parsed():
    assert extract_json('{"a": "' + "x" * 200_000 + '"}') is None


def test_bad_answer_text_gives_the_retry_then_no_values_not_a_crash():
    bad = '{"invoice_number": "7", "totals": {"grand_total": NaN}}'
    reader = MockReader(script={ReadName.READ1: [bad, bad]})
    result = read_bill((SAMPLES / "bill_01.png").read_bytes(), reader, today=TODAY)
    read1 = [r for r in result.reads if r.read_name is ReadName.READ1]
    assert [r.raw_text for r in read1] == [bad, bad]  # first answer is kept too
    assert read1[-1].parsed is None


# ------------------------------------------------- read 2 grand total

def test_pre_tax_total_amount_row_does_not_confirm_a_grand_total():
    page = "Total Amount Before Tax 1000.00\nGrand Total 1180.00"
    assert match_read2(page, {GRAND: "1000.00"}, VTYPES)[GRAND] == "1180.00"


def test_grand_total_row_is_used_before_a_total_amount_row():
    page = "Total Amount 1000.00\nGrand Total 1180.00"
    assert match_read2(page, {GRAND: "1000.00"}, VTYPES)[GRAND] == "1000.00"
    assert match_read2(page, {GRAND: "5.00"}, VTYPES)[GRAND] == "1180.00"


# ------------------------------------------------- intake images

def test_exif_orientation_is_applied():
    img = Image.new("RGB", (400, 200), "white")
    exif = img.getexif()
    exif[0x0112] = 6
    buf = io.BytesIO()
    img.save(buf, format="JPEG", exif=exif.tobytes())
    page = check_file(buf.getvalue()).first_page
    assert (page.width, page.height) == (200, 400)


def test_transparent_png_is_put_on_white_so_black_text_stays():
    img = Image.new("RGBA", (400, 400), (0, 0, 0, 0))
    img.paste((0, 0, 0, 255), (100, 100, 300, 300))
    page = Image.open(io.BytesIO(check_file(_png(img)).first_page.png))
    arr = np.asarray(page)
    assert arr[0, 0].tolist() == [255, 255, 255] and arr[200, 200].tolist() == [0, 0, 0]


def test_16_bit_grey_png_is_scaled_not_clipped():
    ramp = np.tile(np.linspace(0, 65535, 400).astype(np.uint16), (400, 1))
    page = Image.open(io.BytesIO(check_file(_png(Image.fromarray(ramp)))
                                 .first_page.png))
    mean = float(np.asarray(page.convert("L")).mean())
    assert 110 < mean < 145


# ------------------------------------------------- bands

def test_thin_strip_of_ink_does_not_make_a_huge_band():
    strip = np.full((1600, 1, 3), 0, np.uint8)
    for part in bands(_png(Image.fromarray(strip))):
        assert Image.open(io.BytesIO(part)).height <= MAX_BAND_HEIGHT


def test_bands_are_cut_from_the_full_size_page():
    big = Image.new("RGB", (3000, 4000), "white")
    big.paste((0, 0, 0), (0, 0, 3000, 4000))
    seen: list[bytes] = []

    class Spy(MockReader):
        def ask(self, image, prompt, max_tokens):  # noqa: ANN001
            seen.append(image)
            return super().ask(image, prompt, max_tokens)

    read_bill(_png(big), Spy(), today=TODAY)
    assert bands(_png(big))[0] in seen


# ------------------------------------------------- small things

def test_unreadable_words_with_punctuation_still_mean_cannot_read():
    assert is_unreadable("Unclear.") and is_unreadable("Not visible!")
    assert is_unreadable(" (unclear) ") and is_unreadable("[Unreadable]")
    assert not is_unreadable("UNCLEAR STORES")


def test_kaggle_cache_replays_with_cache_only(tmp_path):
    class Local:
        name = "transformers_local"

        def ask(self, image, prompt, max_tokens):  # noqa: ANN001
            return ReaderAnswer(text='{"a": "1"}', tokens=None, seconds=0.1,
                                model_name="bharatgenai/Patram1.5-7B")

        def is_reachable(self):
            return True

    from core.prompts import load_prompt

    prompt = load_prompt(ReadName.READ1)
    CachedReader(Local(), tmp_path, CACHE_MODEL).ask(b"img", prompt, 3000)
    replay = make_reader("cache_only", cache_dir=tmp_path).ask(b"img", prompt, 3000)
    assert replay.text == '{"a": "1"}'
