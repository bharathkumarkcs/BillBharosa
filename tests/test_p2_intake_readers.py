"""P2: file checks (S05, Q01), page bands, prompts, readers and the answer cache."""

import io
import json
import math
from pathlib import Path

import httpx
import pytest
from PIL import Image, ImageFilter

from core.bands import bands, page_for_reading, trim_margins
from core.intake import PHOTO_MESSAGE, FileNotAllowed, check_file, photo_quality
from core.prompts import load_prompt, retry_prompt
from core.readers import make_reader
from core.readers.base import Prompt, ReaderBackend, ReaderError, ReaderUnavailable
from core.readers.cache import CachedReader
from core.readers.cache_only import make_cache_only
from core.readers.mock import MockReader
from core.readers.vllm_http import VllmHttpReader, build_request
from core.schema import ReaderAnswer, ReadName, TokenProb

SAMPLES = Path(__file__).resolve().parent.parent / "samples"


def sample(name="bill_01"):
    return (SAMPLES / f"{name}.png").read_bytes()


def encode(img, fmt="PNG", **kw):
    buf = io.BytesIO()
    img.save(buf, format=fmt, **kw)
    return buf.getvalue()


# ---------------------------------------------------------------- S05 and Q01


def test_png_and_jpg_are_accepted_by_content():
    assert check_file(sample()).kind == "png"
    jpg = encode(Image.open(io.BytesIO(sample())).convert("RGB"), "JPEG", quality=90)
    result = check_file(jpg)
    assert result.kind == "jpg" and len(result.pages) == 1 and result.photo_quality is None


def test_program_renamed_to_jpg_is_refused():
    with pytest.raises(FileNotAllowed, match="only JPG, PNG and PDF"):
        check_file(b"MZ\x90\x00\x03\x00\x00\x00 this is a program")


def test_file_over_10_mb_is_refused():
    with pytest.raises(FileNotAllowed, match="larger than 10 MB"):
        check_file(b"\x89PNG\r\n\x1a\n" + b"0" * (10 * 1024 * 1024))


def test_damaged_image_and_pdf_are_refused():
    with pytest.raises(FileNotAllowed, match="damaged"):
        check_file(b"\x89PNG\r\n\x1a\n not really a png")
    with pytest.raises(FileNotAllowed, match="damaged"):
        check_file(b"%PDF-1.4 garbage")


def test_image_over_40_million_pixels_is_refused():
    big = encode(Image.new("1", (7000, 6000), 1))
    with pytest.raises(FileNotAllowed, match="40 million pixels"):
        check_file(big)


def _pdf(pages: int) -> bytes:
    page = Image.open(io.BytesIO(sample())).convert("RGB")
    return encode(page, "PDF", save_all=True, append_images=[page] * (pages - 1))


def test_pdf_pages_become_images_and_more_than_5_pages_is_refused():
    result = check_file(_pdf(2))
    assert result.kind == "pdf" and len(result.pages) == 2
    assert result.pages[0].png.startswith(b"\x89PNG")
    with pytest.raises(FileNotAllowed, match="more than 5 pages"):
        check_file(_pdf(6))


def test_q01_small_dark_or_blurred_photo_gets_a_message_but_no_refusal():
    page = Image.open(io.BytesIO(sample())).convert("RGB")
    small = encode(page.resize((300, 420)))
    dark = encode(page.point(lambda p: p * 0.2))
    blurred = encode(page.filter(ImageFilter.GaussianBlur(6)))
    for png in (small, dark, blurred):
        assert photo_quality(png, 400) == PHOTO_MESSAGE
    assert check_file(small).photo_quality == PHOTO_MESSAGE
    assert photo_quality(sample(), 400) is None


# ---------------------------------------------------------------- bands


def test_page_for_reading_has_longest_side_1600():
    png = page_for_reading(sample())
    with Image.open(io.BytesIO(png)) as img:
        assert max(img.size) == 1600


def test_three_overlapping_bands_of_1600_px_width():
    parts = bands(page_for_reading(sample()))
    assert len(parts) == 3
    heights = []
    for part in parts:
        with Image.open(io.BytesIO(part)) as img:
            assert img.width == 1600
            heights.append(img.height)
    assert heights[0] > 0 and abs(heights[0] - heights[1]) <= 2


def test_trim_margins_cuts_empty_border_and_keeps_blank_page():
    import numpy as np

    img = np.full((400, 400, 3), 255, np.uint8)
    img[150:250, 100:300] = 0
    trimmed = trim_margins(img)
    assert trimmed.shape[0] < 130 and trimmed.shape[1] < 230
    blank = np.full((50, 50, 3), 255, np.uint8)
    assert trim_margins(blank).shape == blank.shape


# ---------------------------------------------------------------- prompts


def test_prompts_are_versioned_files_with_the_brd_rules():
    for read in ReadName:
        prompt = load_prompt(read)
        assert prompt.version == "p1" and prompt.key == f"{read.value}_p1"
        assert "instruction" in prompt.text.lower() or read is ReadName.READ2
    assert '"grand_total"' in load_prompt(ReadName.READ1).text
    assert "[UNREADABLE]" in load_prompt(ReadName.READ2).text
    assert retry_prompt(load_prompt(ReadName.READ1)).text.endswith("Return only valid JSON.")


# ---------------------------------------------------------------- cache


class Counting(ReaderBackend):
    name = "counting"

    def __init__(self):
        self.calls = 0

    def ask(self, image, prompt, max_tokens):
        self.calls += 1
        return ReaderAnswer(f"answer {self.calls}", (TokenProb("answer", 0.5),), 1.0, "patram")


def test_cache_never_calls_patram_twice_for_the_same_hash(tmp_path):
    inner = Counting()
    reader = CachedReader(inner, tmp_path, "patram")
    prompt = load_prompt(ReadName.READ1)

    first = reader.ask(b"img", prompt, 3000)
    again = reader.ask(b"img", prompt, 3000)
    other = reader.ask(b"img", retry_prompt(prompt), 3000)

    assert inner.calls == 2 and first == again and other.text == "answer 2"
    replay = make_cache_only(tmp_path, "patram")
    assert replay.ask(b"img", prompt, 3000) == first
    with pytest.raises(ReaderError, match="cache_only"):
        replay.ask(b"another image", prompt, 3000)


# ---------------------------------------------------------------- vllm_http (no network)


def _vllm(handler):
    client = httpx.Client(transport=httpx.MockTransport(handler))
    return VllmHttpReader("http://localhost:8000/v1", "patram", 120, client=client)


def test_vllm_request_uses_openai_chat_format_with_base64_image():
    body = build_request(sample(), Prompt(ReadName.READ1, "p1", "Read this bill"), 3000, "patram")

    assert body["temperature"] == 0 and body["max_tokens"] == 3000 and body["logprobs"]
    image, text = body["messages"][0]["content"]
    assert image["image_url"]["url"].startswith("data:image/png;base64,")
    assert text == {"type": "text", "text": "Read this bill"}


def test_vllm_answer_and_probabilities_are_parsed():
    def handler(request):
        assert request.url.path == "/v1/chat/completions"
        return httpx.Response(200, json={
            "model": "patram",
            "choices": [{"message": {"content": "{}"},
                         "logprobs": {"content": [{"token": "{", "logprob": 0.0},
                                                  {"token": "}", "logprob": math.log(0.5)}]}}],
        })

    answer = _vllm(handler).ask(sample(), load_prompt(ReadName.READ1), 3000)

    assert answer.text == "{}" and [t.prob for t in answer.tokens] == pytest.approx([1.0, 0.5])


def test_vllm_without_logprobs_gives_no_tokens():
    reader = _vllm(lambda r: httpx.Response(200, json={"choices": [{"message": {"content": "x"}}]}))
    assert reader.ask(b"\xff\xd8\xff", load_prompt(ReadName.READ2), 10).tokens is None


def test_vllm_errors_map_to_reader_errors():
    def down(request):
        raise httpx.ConnectError("refused")

    with pytest.raises(ReaderUnavailable):
        _vllm(down).ask(sample(), load_prompt(ReadName.READ1), 10)
    assert _vllm(down).is_reachable() is False
    with pytest.raises(ReaderError, match="HTTP 500"):
        _vllm(lambda r: httpx.Response(500)).ask(sample(), load_prompt(ReadName.READ1), 10)
    with pytest.raises(ReaderError, match="unknown format"):
        _vllm(lambda r: httpx.Response(200, json={"x": 1})).ask(
            sample(), load_prompt(ReadName.READ1), 10)
    assert _vllm(lambda r: httpx.Response(200, json={"data": []})).is_reachable() is True


# ---------------------------------------------------------------- factory


def test_make_reader_builds_each_backend_without_network(tmp_path, monkeypatch):
    assert isinstance(make_reader("mock"), MockReader)
    assert make_reader("cache_only", cache_dir=tmp_path).name == "cache_only"
    assert make_reader("vllm_http", cache_dir=tmp_path).name == "vllm_http"
    monkeypatch.setenv("READER_BACKEND", "mock")
    assert isinstance(make_reader(), MockReader)
    with pytest.raises(ValueError, match="unknown READER_BACKEND"):
        make_reader("gpt")


def test_transformers_local_refuses_without_torch_on_this_laptop():
    with pytest.raises(ReaderError, match="GPU notebook"):
        make_reader("transformers_local")


def test_cached_reader_passes_health_check_through(tmp_path):
    reader = CachedReader(MockReader(unavailable=True), tmp_path, "patram")
    assert reader.is_reachable() is False
    assert json.loads(MockReader().ask(sample(), load_prompt(ReadName.READ1), 10).text)
