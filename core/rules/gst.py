"""GST rules G01 to G09 (BRD 7.2). Plain functions: values in, results out."""

from __future__ import annotations

import re
from collections.abc import Callable, Mapping
from datetime import date
from decimal import Decimal

from core.schema import FieldRef, RuleCheck, RuleId, RuleResult

CHARS = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ"
PATTERN = re.compile(r"^[0-9]{2}[A-Z]{5}[0-9]{4}[A-Z][1-9A-Z]Z[0-9A-Z]$")
BILL_NUMBER_RE = re.compile(r"^[A-Z0-9/\-]{1,16}$")
HSN_RE = re.compile(r"^(\d{4}|\d{6}|\d{8})$")
PLACE = ("place_of_supply", None)
SUPPLIER_GSTIN: FieldRef = ("supplier.gstin", None)
BUYER_GSTIN: FieldRef = ("buyer.gstin", None)
INTRA, INTER = "intra_state", "inter_state"
ZERO = Decimal("0")


def gstin_check_char(first14: str) -> str:
    total = 0
    for i, ch in enumerate(first14):
        product = CHARS.index(ch) * (1 if i % 2 == 0 else 2)
        total += product // 36 + product % 36
    return CHARS[(36 - total % 36) % 36]


def gstin_ok(value: str) -> bool:
    return bool(PATTERN.match(value)) and gstin_check_char(value[:14]) == value[14]


def _na(rule: RuleId, fields: tuple[FieldRef, ...]) -> RuleCheck:
    return RuleCheck(rule, RuleResult.NOT_APPLICABLE, fields)


def _result(rule: RuleId, ok: bool, fields: tuple[FieldRef, ...], *, bad: RuleResult,
            detail: str = "") -> RuleCheck:
    return RuleCheck(rule, RuleResult.PASS if ok else bad, fields, detail=detail)


def check_g01(gstin: str | None, ref: FieldRef) -> RuleCheck:
    if gstin is None:
        return _na(RuleId.G01, (ref,))
    return _result(RuleId.G01, bool(PATTERN.match(gstin)), (ref,), bad=RuleResult.FAIL)


def check_g02(gstin: str | None, ref: FieldRef) -> RuleCheck:
    if gstin is None:
        return _na(RuleId.G02, (ref,))
    return _result(RuleId.G02, gstin_ok(gstin), (ref,), bad=RuleResult.FAIL)


def check_g03(
    gstin: str | None, printed_code: str | None, ref: FieldRef, state_codes: Mapping[str, str]
) -> RuleCheck:
    """First two digits are a real state code and match the printed code (if printed)."""
    if gstin is None or len(gstin) < 2:
        return _na(RuleId.G03, (ref,))
    code = gstin[:2]
    ok = code in state_codes and (printed_code is None or printed_code.zfill(2) == code)
    return _result(RuleId.G03, ok, (ref,), bad=RuleResult.FAIL)


def place_state_code(text: str | None, state_codes: Mapping[str, str]) -> str | None:
    """'Maharashtra (27)', '27-Maharashtra', '27' or 'west bengal' -> two-digit code."""
    if text is None:
        return None
    digits = re.search(r"\b(\d{1,2})\b", text)
    if digits and digits[1].zfill(2) in state_codes:
        return digits[1].zfill(2)
    wanted = re.sub(r"[^a-z]", "", text.lower())
    for code, name in state_codes.items():
        if re.sub(r"[^a-z]", "", name.lower()) == wanted:
            return code
    return None


def _positive(amount: Decimal | None) -> bool:
    return amount is not None and amount > ZERO


def supply_type_from_taxes(
    cgst: Decimal | None, sgst: Decimal | None, igst: Decimal | None
) -> str | None:
    """Worked out by code from the printed taxes (BRD 6.1)."""
    if _positive(igst) and not (_positive(cgst) or _positive(sgst)):
        return INTER
    if (_positive(cgst) or _positive(sgst)) and not _positive(igst):
        return INTRA
    return None


def check_g04(
    supplier_code: str | None,
    place_code: str | None,
    cgst: Decimal | None,
    sgst: Decimal | None,
    igst: Decimal | None,
) -> RuleCheck:
    """Same state: only CGST and SGST. Different states: only IGST. Blames place of supply."""
    if supplier_code is None or place_code is None or (cgst, sgst, igst) == (None, None, None):
        return _na(RuleId.G04, (PLACE,))
    if supplier_code == place_code:
        ok = not _positive(igst)
    else:
        ok = not (_positive(cgst) or _positive(sgst))
    return _result(RuleId.G04, ok, (PLACE,), bad=RuleResult.FAIL)


def check_g05(
    rate: Decimal | None,
    bill_date: date | None,
    ref: FieldRef,
    allowed: Callable[[date], frozenset[Decimal]] | None = None,
) -> RuleCheck:
    if rate is None or bill_date is None:
        return _na(RuleId.G05, (ref,))
    if allowed is None:
        from core.config import allowed_gst_rates

        allowed = allowed_gst_rates
    return _result(RuleId.G05, rate in allowed(bill_date), (ref,), bad=RuleResult.NEAR)


def check_g06(supplier: str | None, buyer: str | None) -> RuleCheck:
    fields = (SUPPLIER_GSTIN, BUYER_GSTIN)
    if supplier is None or buyer is None:
        return _na(RuleId.G06, fields)
    return _result(RuleId.G06, supplier != buyer, fields, bad=RuleResult.FAIL)


def check_g07(bill_number: str | None) -> RuleCheck:
    ref: FieldRef = ("invoice_number", None)
    if bill_number is None:
        return _na(RuleId.G07, (ref,))
    return _result(RuleId.G07, bool(BILL_NUMBER_RE.match(bill_number)), (ref,),
                   bad=RuleResult.NEAR)


def check_g08(hsn: str | None, ref: FieldRef) -> RuleCheck:
    if hsn is None:
        return _na(RuleId.G08, (ref,))
    return _result(RuleId.G08, bool(HSN_RE.match(hsn.replace(" ", ""))), (ref,),
                   bad=RuleResult.NEAR)


def check_g09(buyer: str | None, own_gstins: tuple[str, ...]) -> RuleCheck:
    """Optional: buyer must be one of our own GST numbers. Off when the list is empty."""
    if buyer is None or not own_gstins:
        return _na(RuleId.G09, (BUYER_GSTIN,))
    return _result(RuleId.G09, buyer in own_gstins, (BUYER_GSTIN,), bad=RuleResult.FAIL)
