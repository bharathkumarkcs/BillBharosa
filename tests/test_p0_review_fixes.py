"""P0: cases found by the P0 code review."""

from pathlib import Path

import pytest

from core import config
from core.clean import indian_money
from core.readers.mock import render
from core.schema import Extraction, flatten_extraction


@pytest.mark.parametrize("block", ["supplier", "buyer", "totals"])
def test_null_block_means_empty_block_not_a_lost_read(block):
    parsed = Extraction.model_validate({"invoice_number": "733", block: None})

    assert parsed.invoice_number == "733"


@pytest.mark.parametrize("items", [None, "none", [None, {"quantity": "3"}, "x"]])
def test_null_or_bad_line_items_keep_only_real_rows(items):
    parsed = Extraction.model_validate({"line_items": items})

    assert all(item.quantity == "3" for item in parsed.line_items)
    assert len(parsed.line_items) == (1 if isinstance(items, list) else 0)


@pytest.mark.parametrize(
    ("raw", "text"),
    [(220337, "220337"), (0.1, "0.1"), (1e-07, "0.0000001"), (True, "Yes"),
     (False, "No"), ([1, 2], None), ({"a": 1}, None), ("2,20,337.00", "2,20,337.00")],
)
def test_every_read_value_becomes_text(raw, text):
    parsed = Extraction.model_validate({"invoice_number": raw, "totals": {"grand_total": raw}})

    assert parsed.invoice_number == text
    assert parsed.totals.grand_total == text
    for flat in flatten_extraction(parsed):
        assert flat.raw is None or isinstance(flat.raw, str)


@pytest.mark.parametrize(
    ("value", "shown"),
    [("220337.00", "2,20,337.00"), ("1,234.50", "1,234.50"), ("12.999", "13.00"),
     ("-0.20", "-0.20"), ("999", "999.00"), ("10000000", "1,00,00,000.00"),
     (None, ""), ("", ""), ("abc", "abc"), ("nan", "nan")],
)
def test_indian_money_handles_edge_inputs(value, shown):
    assert indian_money(value) == shown


def test_state_codes_cannot_be_changed_by_a_caller():
    codes = config.load_state_codes()

    with pytest.raises(TypeError):
        codes["99"] = "x"  # type: ignore[index]


def test_same_config_folder_written_two_ways_gives_one_cached_settings():
    assert config.load_settings() is config.load_settings(config.CONFIG_DIR / ".." / "config")


def test_missing_config_folder_raises_config_error_naming_the_file(tmp_path: Path):
    with pytest.raises(config.ConfigError, match="settings.yaml"):
        config.load_settings(tmp_path)


def test_bad_band_order_is_refused(tmp_path: Path):
    text = (config.CONFIG_DIR / "settings.yaml").read_text(encoding="utf-8")
    (tmp_path / "settings.yaml").write_text(
        text.replace("[0.0, 0.45]", "[0.45, 0.0]"), encoding="utf-8"
    )

    with pytest.raises(config.ConfigError, match="band"):
        config.load_settings(tmp_path)


def test_bad_app_port_is_refused(monkeypatch):
    monkeypatch.setenv("APP_PORT", "eighty")

    with pytest.raises(config.ConfigError, match="APP_PORT"):
        config.load_env()


def test_today_comes_from_settings_when_set():
    settings = config.load_settings().model_copy(update={"today": config.TEST_TODAY})

    assert settings.today_or() == config.TEST_TODAY


def test_render_accepts_a_plain_read_name_string():
    assert render("read1", {"invoice_number": "733"}) == '{"invoice_number": "733"}'
