"""Cleans and compares values (BRD 6.5, 6.6).

Every value is turned into one canonical text before it is compared or stored:
money "220337.00", numbers "3" or "6384.57", dates "2025-04-05", GST numbers in
capitals. None means "not on the page"; UNREADABLE means "printed but not clear".
"""

from __future__ import annotations

import re
import unicodedata
from contextvars import ContextVar
from datetime import date
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation

from rapidfuzz import fuzz

from core.schema import UNREADABLE_WORDS, ValueType

CENT = Decimal("0.01")
UNREADABLE = "UNREADABLE"
MISSING_WORDS = frozenset({"", "null", "none", "n/a"})

_MONEY_NOISE = re.compile(r"₹|\bRs\.?|\bINR\b|/-|\s", re.IGNORECASE)
_NUMBER_RE = re.compile(r"-?[0-9][0-9,]*(?:\.[0-9]+)?")
_PLAIN_NUMBER = re.compile(r"-?[0-9]+(?:\.[0-9]+)?")
# Digit groups allowed with commas: Indian 2,20,337 or western 220,337.
_GROUPED = re.compile(r"[0-9]{1,3}(?:,[0-9]{2})*,[0-9]{3}|[0-9]{1,3}(?:,[0-9]{3})+")
MAX_AMOUNT = Decimal("1e15")  # larger "amounts" are kept as text, never as numbers
_MONTHS = {
    m: i
    for i, names in enumerate(
        [("jan", "january"), ("feb", "february"), ("mar", "march"), ("apr", "april"),
         ("may",), ("jun", "june"), ("jul", "july"), ("aug", "august"),
         ("sep", "sept", "september"), ("oct", "october"), ("nov", "november"),
         ("dec", "december")],
        start=1,
    )
    for m in names
}
_NAME_WORDS = (
    (re.compile(r"\bprivate\b"), "pvt"),
    (re.compile(r"\blimited\b"), "ltd"),
    (re.compile(r"\bcompany\b"), "co"),
)


# --------------------------------------------------------------------------
# Missing and unreadable
# --------------------------------------------------------------------------


def is_missing(raw: object) -> bool:
    return raw is None or str(raw).strip().lower() in MISSING_WORDS


def is_unreadable(raw: object) -> bool:
    if raw is None:
        return False
    word = str(raw).strip().strip(".!()[]").strip().lower()
    return word in UNREADABLE_WORDS


# --------------------------------------------------------------------------
# One cleaner per type (BRD 6.5)
# --------------------------------------------------------------------------


def _ungroup(text: str, thousands: str) -> str | None:
    """Remove thousands separators, only where they sit between proper digit groups."""
    if thousands not in text:
        return text
    sign = "-" if text.startswith("-") else ""
    whole, dot, frac = text.lstrip("-").partition(".")
    if not _GROUPED.fullmatch(whole.replace(thousands, ",")):
        return None
    return f"{sign}{whole.replace(thousands, '')}{dot}{frac}"


def _safe_decimal(text: str) -> Decimal | None:
    """Plain ASCII decimal below MAX_AMOUNT, or None. Never raises."""
    if not _PLAIN_NUMBER.fullmatch(text):
        return None
    number = Decimal(text)
    return number if abs(number) < MAX_AMOUNT else None


def clean_money(
    raw: object, *, thousands: str = ",", decimal_point: str = "."
) -> Decimal | None:
    """'₹2,20,337' -> Decimal('220337.00'); '(0.20)' -> Decimal('-0.20').

    Returns None for text that is not a well-formed amount (bad digit groups,
    unbalanced brackets, non-ASCII digits, absurdly large numbers).
    """
    if is_missing(raw) or is_unreadable(raw):
        return None
    text = _MONEY_NOISE.sub("", str(raw))
    negative = text.startswith("(") and text.endswith(")")
    if negative:
        text = text[1:-1]
    if "(" in text or ")" in text:
        return None
    if decimal_point != ".":  # e.g. CORD: "1.250,50" means 1250.50
        whole, sep, frac = text.partition(decimal_point)
        grouped = _ungroup(whole.replace(thousands, ","), ",")
        if grouped is None:
            return None
        text = f"{grouped}.{frac}" if sep else grouped
    else:
        grouped = _ungroup(text, thousands)
        if grouped is None:
            return None
        text = grouped
    amount = _safe_decimal(text)
    if amount is None:
        return None
    amount = -amount if negative else amount
    return amount.quantize(CENT, rounding=ROUND_HALF_UP)


def clean_number(raw: object) -> Decimal | None:
    """Quantity, rate or GST rate: '28%' -> 28, '3 PCS' -> 3, '6,384.57' -> 6384.57."""
    if is_missing(raw) or is_unreadable(raw):
        return None
    match = _NUMBER_RE.search(str(raw))
    if not match:
        return None
    text = _ungroup(match.group().rstrip(","), ",")
    return _safe_decimal(text) if text is not None else None


def clean_gstin(raw: object) -> str | None:
    if is_missing(raw) or is_unreadable(raw):
        return None
    text = re.sub(r"[^0-9A-Za-z]", "", str(raw)).upper()
    text = re.sub(r"^GSTIN(NO)?", "", text) if len(text) > 15 else text
    return text or None


def clean_date(raw: object) -> date | None:
    """Day comes first in Indian bills: 05/04/2025 is 5 April 2025."""
    if is_missing(raw) or is_unreadable(raw):
        return None
    text = str(raw).strip().lower().replace(",", " ")
    iso = re.fullmatch(r"(\d{4})-(\d{1,2})-(\d{1,2})", text)
    if iso:
        return _date(int(iso[1]), int(iso[2]), int(iso[3]))
    dmy = re.fullmatch(r"(\d{1,2})[/.\-\s](\d{1,2})[/.\-\s](\d{2}|\d{4})", text)
    if dmy:
        return _date(_year(dmy[3]), int(dmy[2]), int(dmy[1]))
    named = re.fullmatch(r"(\d{1,2})[\s\-/.]*([a-z]+)[\s\-/.]*(\d{2}|\d{4})", text)
    if named and named[2] in _MONTHS:
        return _date(_year(named[3]), _MONTHS[named[2]], int(named[1]))
    return None


def _year(text: str) -> int:
    """Two-digit years: 00-69 are 20xx, 70-99 are 19xx (then D01 refuses them)."""
    if len(text) != 2:
        return int(text)
    return (2000 if int(text) < 70 else 1900) + int(text)


def _date(year: int, month: int, day: int) -> date | None:
    try:
        return date(year, month, day)
    except ValueError:
        return None


def clean_bill_number(raw: object) -> str | None:
    if is_missing(raw) or is_unreadable(raw):
        return None
    return str(raw).strip().upper()


# Indian scripts write vowels as marks (कृष्णा = क + ृ + ष + ् + ण + ा). The old cleaner took
# every non-word character as punctuation and dropped those marks, so different names looked
# alike. On (V4, DECISIONS D-091) only punctuation and symbols are dropped.
KEEP_MARKS: ContextVar[bool] = ContextVar("keep_marks", default=False)


def drop_punctuation(text: str) -> str:
    """Punctuation and symbols become spaces; letters, vowel marks and digits stay."""
    return "".join(" " if unicodedata.category(ch)[0] in "PS" else ch for ch in text)


def loose_text(raw: object) -> str | None:
    """Text compared ignoring capitals, spaces and punctuation (letters and marks kept)."""
    if is_missing(raw) or is_unreadable(raw):
        return None
    return "".join(drop_punctuation(str(raw).casefold()).split()) or None


def clean_name(raw: object, keep_marks: bool | None = None) -> str | None:
    """Small letters, no punctuation, single spaces; 'private limited' == 'pvt ltd'."""
    if is_missing(raw) or is_unreadable(raw):
        return None
    text = str(raw).lower()
    text = re.sub(r"(?<=\w)\.(?=\w)", "", text)  # A.B.C. -> ABC.
    if KEEP_MARKS.get() if keep_marks is None else keep_marks:
        text = drop_punctuation(text)
    else:
        text = re.sub(r"[^\w\s]", " ", text)
    for pattern, short in _NAME_WORDS:
        text = pattern.sub(short, text)
    return " ".join(text.split()) or None


def clean_text(raw: object) -> str | None:
    if is_missing(raw) or is_unreadable(raw):
        return None
    return " ".join(str(raw).split())


# --------------------------------------------------------------------------
# Canonical text, agreement, display
# --------------------------------------------------------------------------


def money_text(amount: Decimal) -> str:
    return f"{amount.quantize(CENT, rounding=ROUND_HALF_UP):f}"


def number_text(number: Decimal) -> str:
    return f"{number.normalize():f}"


def canonical(vtype: ValueType, raw: object) -> str | None:
    """One comparable text per value. None if not printed, UNREADABLE if not clear.

    Text that cannot be parsed as its type is kept trimmed, so it still compares exactly.
    """
    if is_missing(raw):
        return None
    if is_unreadable(raw):
        return UNREADABLE
    text = str(raw).strip()
    if vtype is ValueType.MONEY:
        amount = clean_money(text)
        return money_text(amount) if amount is not None else text
    if vtype is ValueType.NUMBER:
        number = clean_number(text)
        return number_text(number) if number is not None else text
    if vtype is ValueType.DATE:
        parsed = clean_date(text)
        return parsed.isoformat() if parsed is not None else text
    if vtype is ValueType.GSTIN:
        return clean_gstin(text)
    if vtype is ValueType.BILL_NUMBER:
        return clean_bill_number(text)
    return clean_text(text)


def name_similarity(a: str, b: str) -> float:
    ca, cb = clean_name(a), clean_name(b)
    if ca is None or cb is None:
        return 1.0 if a.strip() == b.strip() else 0.0
    return fuzz.ratio(ca, cb) / 100


def _digits(text: str) -> str:
    return "".join(ch for ch in text if ch.isdigit())


def _words_agree(a: str, b: str, min_similarity: float) -> bool:
    from core.words import words_to_amount  # words.py does not import clean.py

    x, y = words_to_amount(a), words_to_amount(b)
    if x is not None or y is not None:
        return x == y
    return name_similarity(a, b) >= min_similarity


def values_agree(
    vtype: ValueType, a: str | None, b: str | None, *, min_name_similarity: float = 0.90
) -> bool:
    """BRD 6.6, on canonical texts. One missing and one present never agree.

    Two missing values agree (both say "not printed"). UNREADABLE never agrees.
    """
    if a is None or b is None:
        return a is None and b is None
    if UNREADABLE in (a, b):
        return False
    if vtype in (ValueType.MONEY, ValueType.NUMBER):
        x, y = clean_number(a), clean_number(b)
        if x is None or y is None:
            return a == b
        return abs(x - y) <= CENT
    if vtype is ValueType.WORDS:
        return _words_agree(a, b, min_name_similarity)
    if vtype is ValueType.NAME:  # BRD 6.6: names agree when at least 90% similar
        return name_similarity(a, b) >= min_name_similarity
    if vtype is ValueType.TEXT:
        # A different digit (12mm vs 16mm, Flat 101 vs 102) means different text (D-022).
        return _digits(a) == _digits(b) and name_similarity(a, b) >= min_name_similarity
    return a == b


def indian_money(value: str | Decimal | int | float | None) -> str:
    """Two decimals with Indian digit grouping: '220337' -> '2,20,337.00'.

    Empty for None. Text that is not a number comes back unchanged.
    """
    if value is None:
        return ""
    amount = _safe_decimal(str(value).replace(",", "").strip())
    if amount is None:
        return str(value)
    amount = amount.quantize(CENT, rounding=ROUND_HALF_UP)
    sign = "-" if amount < 0 else ""
    whole, _, frac = f"{abs(amount):f}".partition(".")
    if len(whole) > 3:
        head, tail = whole[:-3], whole[-3:]
        groups: list[str] = []
        while len(head) > 2:
            groups.insert(0, head[-2:])
            head = head[:-2]
        if head:
            groups.insert(0, head)
        whole = ",".join([*groups, tail])
    return f"{sign}{whole}.{frac}"


def display(vtype: ValueType, value: str | None) -> str:
    """How a value is shown to a person: money in Indian style (BRD 5)."""
    if value is None:
        return ""
    if vtype is ValueType.MONEY and value != UNREADABLE:
        return indian_money(value)
    return value
