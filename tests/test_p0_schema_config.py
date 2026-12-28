"""P0: shared data shapes and config files."""

import json
from datetime import date
from decimal import Decimal
from pathlib import Path

import pytest

from core import config
from core.schema import (
    FIELD_BY_NAME,
    FIELDS,
    ITEM_KEYS,
    LABEL_TO_STATUS,
    ZOOM_HEADER_FIELDS,
    BillResult,
    Extraction,
    Label,
    ReasonCode,
    Status,
    flatten_extraction,
)

FIXTURE = Path(__file__).parent / "fixtures" / "result_example.json"
SAMPLES = Path(__file__).resolve().parent.parent / "samples"


def test_brd_11_2_example_round_trips_exactly():
    example = json.loads(FIXTURE.read_text(encoding="utf-8"))

    result = BillResult.model_validate(example)

    assert result.to_api() == example


def test_reason_key_is_left_out_when_there_is_no_reason():
    example = json.loads(FIXTURE.read_text(encoding="utf-8"))

    api = BillResult.model_validate(example).to_api()

    assert "reason" not in api["values"][0]
    assert api["values"][1]["reason"].startswith("The readings do not match")


def test_every_label_maps_to_a_hackathon_status():
    assert set(LABEL_TO_STATUS) == set(Label)
    assert LABEL_TO_STATUS[Label.REVIEW] is Status.SEND_FOR_REVIEW


def test_field_names_are_unique_and_zoom_keys_map_to_known_fields():
    names = [f.name for f in FIELDS]
    assert len(names) == len(set(names))
    assert set(ZOOM_HEADER_FIELDS.values()) <= set(FIELD_BY_NAME)


def test_all_reason_codes_of_brd_8_5_exist():
    expected = {
        "READS_DIFFER", "ONLY_TWO_AGREE", "MATHS_MISMATCH", "GST_NUMBER_WRONG",
        "TAX_TYPE_WRONG", "DATE_NOT_POSSIBLE", "MODEL_UNSURE", "NOT_FOUND",
        "UNREADABLE", "BILL_MATHS_WRONG", "SUSPICIOUS_TEXT",
    }
    assert {r.value for r in ReasonCode} == expected


def test_flatten_gives_every_header_field_and_every_item_cell():
    answer = json.loads((SAMPLES / "bill_01.json").read_text(encoding="utf-8"))

    flat = list(flatten_extraction(Extraction.model_validate(answer)))

    header_fields = [f for f in FIELDS if not f.is_item and f.name != "supply_type"]
    assert len(flat) == len(header_fields) + 3 * len(ITEM_KEYS)
    by_key = {(v.field, v.item_no): v.raw for v in flat}
    assert by_key[("totals.grand_total", None)] == "220337.00"
    assert by_key[("line_items[].taxable_value", 1)] == "130938.00"
    assert by_key[("line_items[].quantity", 2)] == "2"


def test_extraction_ignores_unknown_keys():
    parsed = Extraction.model_validate({"invoice_number": "733", "needs_review": False})

    assert parsed.invoice_number == "733"
    assert not hasattr(parsed, "needs_review")


def test_settings_match_brd_14_2():
    s = config.load_settings()

    assert s.money_tolerance.pass_ == Decimal("0.05")
    assert s.money_tolerance.near == Decimal("1.00")
    assert s.points.three_agree == 50 and s.points.first_two_agree == 45
    assert s.default_min_prob == 0.80
    assert s.bands == ((0.0, 0.45), (0.30, 0.75), (0.55, 1.0))
    assert s.limits.files == 20 and s.limits.pdf_pages == 5
    assert s.patram.timeout_seconds == 120 and s.patram.max_tokens_zoom == 800
    assert s.always_review_above is None and s.own_gstins == () and s.today is None


def test_tests_use_pass_mark_75():
    assert config.load_pass_mark() == 75  # tests/conftest.py TEST_PASS_MARK


def test_real_pass_mark_was_chosen_on_the_tune_split():
    import yaml
    raw = yaml.safe_load((config.CONFIG_DIR / "thresholds.yaml").read_text(encoding="utf-8"))
    assert 0 <= float(raw["pass_mark"]) <= 100
    assert raw["chosen_on"] and raw["code_version"]  # BRD 8.4: date and code version


@pytest.mark.parametrize(
    ("bill_date", "rate", "allowed"),
    [
        (date(2025, 4, 5), "28", True),
        (date(2025, 9, 21), "12", True),
        (date(2025, 9, 22), "28", False),
        (date(2025, 9, 22), "40", True),
        (date(2026, 1, 1), "0.25", True),
        (date(2026, 1, 1), "12", False),
    ],
)
def test_gst_rate_lists_follow_22_september_2025(bill_date, rate, allowed):
    assert (Decimal(rate) in config.allowed_gst_rates(bill_date)) is allowed


def test_state_codes_and_safety_patterns_load():
    codes = config.load_state_codes()
    assert codes["19"] == "West Bengal" and codes["27"] == "Maharashtra"
    assert len(config.load_safety_patterns()) == 11


def test_env_defaults_to_mock_reader(monkeypatch):
    monkeypatch.delenv("READER_BACKEND", raising=False)
    assert config.load_env().reader_backend == "mock"
