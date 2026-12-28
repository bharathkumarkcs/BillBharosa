"""Loads config/*.yaml and environment settings. Lists live in config/, not in code."""

from __future__ import annotations

import os
import re
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from functools import lru_cache
from pathlib import Path
from types import MappingProxyType
from typing import Any, Mapping

import yaml
from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator

ROOT = Path(__file__).resolve().parent.parent
CONFIG_DIR = ROOT / "config"

# "Today" in all tests (BRD 13.6, rule D01).
TEST_TODAY = date(2026, 12, 31)


class ConfigError(Exception):
    """A config file is missing or has a wrong value. The message names the file."""


class _Frozen(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


class MoneyTolerance(_Frozen):
    model_config = ConfigDict(frozen=True, extra="forbid", populate_by_name=True)

    pass_: Decimal = Field(alias="pass", ge=0)
    near: Decimal = Field(ge=0)


class Points(_Frozen):
    three_agree: float
    first_two_agree: float
    two_of_three: float
    proof: float
    no_rule: float
    confidence: float
    # Points when no rule checks a text value (names, dates, bill numbers...). None: same
    # as no_rule. Chosen on the tune split only (DECISIONS D-087).
    no_rule_text: float | None = None


class ImageSettings(_Frozen):
    longest_side: int
    band_width: int


class Limits(_Frozen):
    files: int
    file_mb: int
    pdf_pages: int
    megapixels: int
    min_side_px: int


class PatramSettings(_Frozen):
    timeout_seconds: int
    retries: int
    bills_at_once: int
    max_tokens_full: int
    max_tokens_zoom: int


class Settings(_Frozen):
    money_tolerance: MoneyTolerance
    name_similarity: float = Field(ge=0, le=1)
    points: Points
    default_min_prob: float = Field(ge=0, le=1)
    image: ImageSettings
    bands: tuple[tuple[float, float], ...]
    limits: Limits
    patram: PatramSettings
    always_review_above: Decimal | None
    own_gstins: tuple[str, ...]
    today: date | None
    repair_reads: bool = False  # core/repair.py (DECISIONS D-087)
    # BILL_MATHS_WRONG: a read that found no value does not count against agreement (D-088)
    maths_flag_ignores_missing: bool = False
    # NOT_A_BILL: a page Patram calls "other" that has a grand total is still a bill (D-088)
    other_with_total_is_bill: bool = False
    keep_indic_marks: bool = False
    sure_two_reads_prob: float | None = None
    # Totals zoom found nothing on any band: the whole page's totals read counts as it (D-097)
    totals_whole_page: bool = False
    # A page below `blur_below` (core.intake.sharpness) needs
    # `blur_extra_points` more to accept a value: on a blurred page all reads see the same
    # smudged digit, so their agreement proves less (DECISIONS D-099).
    blur_below: float | None = None
    blur_extra_points: float = Field(default=0.0, ge=0)
    # A name in an Indian script gets the plain no-rule points, not the text ones (D-099).
    indic_names_strict: bool = False
    # Token probabilities of Indian-script answers lined up over split letters (D-099).
    split_letter_probs: bool = False

    @field_validator("bands")
    @classmethod
    def _bands_in_order(cls, bands: tuple[tuple[float, float], ...]) -> Any:
        for low, high in bands:
            if not 0 <= low < high <= 1:
                raise ValueError(f"band {low}-{high} must have 0 <= low < high <= 1")
        return bands

    def today_or(self, fallback: date | None = None) -> date:
        """The configured "today", else the given fallback, else the real date.

        Rules never call date.today() themselves; they get "today" from here.
        """
        if self.today is not None:
            return self.today
        if fallback is not None:
            return fallback
        return date.today()


@dataclass(frozen=True)
class GstRatePeriod:
    start: date | None  # None = applies to every older bill
    rates: frozenset[Decimal]


@dataclass(frozen=True)
class EnvSettings:
    reader_backend: str
    patram_base_url: str
    patram_model: str
    app_port: int
    data_dir: Path


class _DecimalLoader(yaml.SafeLoader):
    """YAML loader that keeps decimal numbers exact (0.1 stays Decimal('0.1'))."""


_DecimalLoader.add_constructor(
    "tag:yaml.org,2002:float",
    lambda loader, node: Decimal(loader.construct_scalar(node)),
)


def _dir(config_dir: Path | str | None) -> Path:
    return Path(config_dir).resolve() if config_dir is not None else CONFIG_DIR


def _read_yaml(name: str, config_dir: Path) -> Any:
    path = config_dir / name
    try:
        with open(path, encoding="utf-8") as fh:
            return yaml.load(fh, Loader=_DecimalLoader)  # noqa: S506 - SafeLoader subclass
    except (OSError, yaml.YAMLError) as exc:
        raise ConfigError(f"cannot read {path}: {exc}") from exc


def _validated(model: type[BaseModel], raw: Any, path: Path) -> Any:
    try:
        return model.model_validate(raw)
    except ValidationError as exc:
        raise ConfigError(f"wrong value in {path}: {exc}") from exc


def load_settings(config_dir: Path | str | None = None) -> Settings:
    return _load_settings(_dir(config_dir))


@lru_cache(maxsize=None)
def _load_settings(config_dir: Path) -> Settings:
    raw = _read_yaml("settings.yaml", config_dir)
    return _validated(Settings, raw, config_dir / "settings.yaml")


def load_pass_mark(config_dir: Path | str | None = None) -> float:
    return _load_pass_mark(_dir(config_dir))


@lru_cache(maxsize=None)
def _load_pass_mark(config_dir: Path) -> float:
    raw = _read_yaml("thresholds.yaml", config_dir)
    try:
        mark = float(raw["pass_mark"])
    except (KeyError, TypeError, ValueError) as exc:
        raise ConfigError(f"pass_mark missing in {config_dir / 'thresholds.yaml'}") from exc
    if not 0 <= mark <= 100:
        raise ConfigError(f"pass_mark {mark} must be between 0 and 100")
    return mark


def load_gst_rates(config_dir: Path | str | None = None) -> tuple[GstRatePeriod, ...]:
    """Periods sorted newest first; the open-ended (older bills) period last."""
    return _load_gst_rates(_dir(config_dir))


@lru_cache(maxsize=None)
def _load_gst_rates(config_dir: Path) -> tuple[GstRatePeriod, ...]:
    periods = []
    for p in _read_yaml("gst_rates.yaml", config_dir)["periods"]:
        start = date.fromisoformat(p["from"]) if p["from"] else None
        periods.append(GstRatePeriod(start, frozenset(Decimal(str(r)) for r in p["rates"])))
    return tuple(sorted(periods, key=lambda p: p.start or date.min, reverse=True))


def allowed_gst_rates(
    bill_date: date, config_dir: Path | str | None = None
) -> frozenset[Decimal]:
    for period in load_gst_rates(config_dir):
        if period.start is None or bill_date >= period.start:
            return period.rates
    return frozenset()


def load_state_codes(config_dir: Path | str | None = None) -> Mapping[str, str]:
    """Read-only {two-digit code: state name}."""
    return _load_state_codes(_dir(config_dir))


@lru_cache(maxsize=None)
def _load_state_codes(config_dir: Path) -> Mapping[str, str]:
    raw = _read_yaml("state_codes.yaml", config_dir)
    return MappingProxyType({str(k).zfill(2): str(v) for k, v in raw.items()})


def load_safety_patterns(config_dir: Path | str | None = None) -> tuple[re.Pattern[str], ...]:
    return _load_safety_patterns(_dir(config_dir))


@lru_cache(maxsize=None)
def _load_safety_patterns(config_dir: Path) -> tuple[re.Pattern[str], ...]:
    text = (config_dir / "safety_patterns.txt").read_text(encoding="utf-8")
    lines = [ln.strip() for ln in text.splitlines()]
    return tuple(
        re.compile(ln, re.IGNORECASE) for ln in lines if ln and not ln.startswith("#")
    )


def clear_config_cache() -> None:
    """Forget loaded config files (for tests that write their own config)."""
    for loader in (_load_settings, _load_pass_mark, _load_gst_rates,
                   _load_state_codes, _load_safety_patterns):
        loader.cache_clear()

ENV_FILE = ROOT / ".env"


def read_env_file(path: Path) -> dict[str, str]:
    """KEY=VALUE lines of a .env file; blank lines and # comments are skipped (D-072)."""
    if not path.is_file():
        return {}
    pairs: dict[str, str] = {}
    for line in path.read_text("utf-8-sig").splitlines():
        text = line.strip()
        if not text or text.startswith("#") or "=" not in text:
            continue
        key, _, value = text.removeprefix("export ").partition("=")
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
            value = value[1:-1]
        if key.strip():
            pairs[key.strip()] = value
    return pairs


def use_env_file(path: Path = ENV_FILE) -> tuple[str, ...]:
    """Put .env values into the environment; a variable already set always wins.

    Called only by the command-line entry points (run.py, check.py, evaluate.py), so
    tests never see the owner's .env. Returns the names it set, never the values.
    """
    added = tuple((k, v) for k, v in read_env_file(path).items() if k not in os.environ)
    for key, value in added:
        os.environ[key] = value
    return tuple(key for key, _ in added)


def load_env() -> EnvSettings:
    """Environment settings (BRD 10.6). Tokens are never read here."""
    port_text = os.environ.get("APP_PORT", "8080")
    if not port_text.isdigit() or not 0 < int(port_text) < 65536:
        raise ConfigError(f"APP_PORT must be a port number, got {port_text!r}")
    return EnvSettings(
        reader_backend=os.environ.get("READER_BACKEND", "mock"),
        patram_base_url=os.environ.get("PATRAM_BASE_URL", "http://localhost:8000/v1"),
        patram_model=os.environ.get("PATRAM_MODEL", "patram"),
        app_port=int(port_text),
        data_dir=Path(os.environ.get("DATA_DIR", str(ROOT / "data"))),
    )
