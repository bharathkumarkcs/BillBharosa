"""Date and document rules D01 to D04 (BRD 7.3). Q01 photo quality lives in core/intake.py."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

from core.clean import clean_bill_number, clean_date, clean_gstin, is_missing
from core.schema import FieldRef, RuleCheck, RuleId, RuleResult

GST_START = date(2017, 7, 1)
DATE_REF: FieldRef = ("invoice_date", None)


def check_d01(raw_date: str | None, today: date) -> RuleCheck:
    """The date is real, not before 1 July 2017 and not after "today" (a setting)."""
    if is_missing(raw_date):
        return RuleCheck(RuleId.D01, RuleResult.NOT_APPLICABLE, (DATE_REF,))
    parsed = clean_date(raw_date)
    ok = parsed is not None and GST_START <= parsed <= today
    detail = "" if ok else f"date {raw_date!r} is not possible"
    return RuleCheck(RuleId.D01, RuleResult.PASS if ok else RuleResult.FAIL, (DATE_REF,),
                     detail=detail)


def financial_year(day: date) -> str:
    """April to March: 5 April 2025 -> '2025-26'."""
    start = day.year if day.month >= 4 else day.year - 1
    return f"{start}-{str(start + 1)[-2:]}"


def duplicate_key(
    supplier_gstin: str | None, invoice_number: str | None, invoice_date: str | None
) -> tuple[str, str, str] | None:
    """Key for D02: same supplier GST number, bill number and financial year."""
    gstin, number = clean_gstin(supplier_gstin), clean_bill_number(invoice_number)
    day = clean_date(invoice_date)
    if gstin is None or number is None or day is None:
        return None
    return gstin, number, financial_year(day)


def is_not_a_bill(
    document_type: str | None, supplier_name: str | None, grand_total: str | None,
    other_with_total_is_bill: bool = False,
) -> bool:
    """D03: the page is not a bill or a receipt. With `other_with_total_is_bill` (V4,
    DECISIONS D-088) a page Patram calls "other" still counts as a bill when a grand total
    was read: foreign invoices are often called "other"."""
    if document_type == "other":
        return not (other_with_total_is_bill and not is_missing(grand_total))
    return is_missing(supplier_name) and is_missing(grand_total)


def needs_review_for_amount(grand_total: Decimal | None, threshold: Decimal | None) -> bool:
    """D04: grand total above `always_review_above` (off when the setting is null)."""
    return threshold is not None and grand_total is not None and grand_total > threshold
