"""Cleans and compares values (BRD 6.5, 6.6).

Every value is turned into one canonical text before it is compared or stored:
money "220337.00", numbers "3" or "6384.57", dates "2025-04-05", GST numbers in
capitals. None means "not on the page"; UNREADABLE means "printed but not clear".
"""

from __future__ import annotations

import re
from datetime import date
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation

from rapidfuzz import fuzz

from core.schema import UNREADABLE_WORDS, ValueType

CENT = Decimal("0.01")
UNREADABLE = "UNREADABLE"
MISSING_WORDS = frozenset({"", "null", "none", "n/a"})

_MONEY_NOISE = re.compile(r"₹|\bRs\.?|\bINR\b|/-|\s", re.IGNORECASE)
_NUMBER_RE = re.compile(r"-?\d+(?:\.\d+)?")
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
    return raw is not None and str(raw).strip().lower() in UNREADABLE_WORDS


# --------------------------------------------------------------------------
# One cleaner per type (BRD 6.5)
# --------------------------------------------------------------------------


def clean_money(
    raw: object, *, thousands: str = ",", decimal_point: str = "."
) -> Decimal | None:
    """'₹2,20,337' -> Decimal('220337.00'); '(0.20)' -> Decimal('-0.20')."""
    if is_missing(raw) or is_unreadable(raw):
        return None
    text = _MONEY_NOISE.sub("", str(raw))
    negative = text.startswith("(") and text.endswith(")")
    text = text.strip("()")
    text = text.replace(thousands, "")
    if decimal_point != ".":
        text = text.replace(decimal_point, ".")
    try:
        amount = Decimal(text)
    except InvalidOperation:
        return None
    if not amount.is_finite():
        return None
    amount = -amount if negative else amount
    return amount.quantize(CENT, rounding=ROUND_HALF_UP)


def clean_number(raw: object) -> Decimal | None:
    """Quantity, rate or GST rate: '28%' -> 28, '3 PCS' -> 3, '6,384.57' -> 6384.57."""
    if is_missing(raw) or is_unreadable(raw):
        return None
    match = _NUMBER_RE.search(str(raw).replace(",", ""))
    return Decimal(match.group()) if match else None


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
    return 2000 + int(text) if len(text) == 2 else int(text)


def _date(year: int, month: int, day: int) -> date | None:
    try:
        return date(year, month, day)
    except ValueError:
        return None


def clean_bill_number(raw: object) -> str | None:
    if is_missing(raw) or is_unreadable(raw):
        return None
    return str(raw).strip().upper()


def clean_name(raw: object) -> str | None:
    """Small letters, no punctuation, single spaces; 'private limited' == 'pvt ltd'."""
    if is_missing(raw) or is_unreadable(raw):
        return None
    text = str(raw).lower()
    text = re.sub(r"(?<=\w)\.(?=\w)", "", text)  # A.B.C. -> ABC.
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
        return 0.0
    return fuzz.ratio(ca, cb) / 100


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
    if vtype in (ValueType.NAME, ValueType.TEXT, ValueType.WORDS):
        return name_similarity(a, b) >= min_name_similarity
    return a == b


def indian_money(value: str | Decimal | int | float | None) -> str:
    """Two decimals with Indian digit grouping: '220337' -> '2,20,337.00'.

    Empty for None. Text that is not a number comes back unchanged.
    """
    if value is None:
        return ""
    try:
        amount = Decimal(str(value).replace(",", "").strip())
    except InvalidOperation:
        return str(value)
    if not amount.is_finite():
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
