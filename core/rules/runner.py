"""Runs every rule of BRD section 7 on one set of values. No AI, no I/O beyond config."""

from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from typing import Any

from core import config
from core.clean import UNREADABLE, canonical, clean_date, clean_number
from core.rules import dates, gst, maths, safety
from core.rules.maths import Equation
from core.schema import (
    FIELD_BY_NAME,
    ITEM_PREFIX,
    Extraction,
    FieldRef,
    RuleCheck,
    ValueType,
    flatten_extraction,
)
from core.words import words_to_amount

Values = Mapping[FieldRef, str | None]
SUP, BUY = ("supplier.gstin", None), ("buyer.gstin", None)
NUMERIC = (ValueType.MONEY, ValueType.NUMBER)


@dataclass(frozen=True)
class RuleContext:
    """Everything a rule needs besides the values themselves."""

    document_type: str | None
    item_count: int
    today: date
    settings: config.Settings
    state_codes: Mapping[str, str]
    allowed_rates: Callable[[date], frozenset[Decimal]]

    @classmethod
    def build(
        cls,
        *,
        document_type: str | None,
        item_count: int,
        today: date | None = None,
        settings: config.Settings | None = None,
    ) -> RuleContext:
        settings = settings or config.load_settings()
        return cls(
            document_type=document_type,
            item_count=item_count,
            today=settings.today_or(today),
            settings=settings,
            state_codes=config.load_state_codes(),
            allowed_rates=config.allowed_gst_rates,
        )


@dataclass(frozen=True)
class RuleRun:
    checks: tuple[RuleCheck, ...]
    equations: tuple[tuple[RuleCheck, Equation], ...]
    nums: Mapping[FieldRef, Decimal]
    supply_type: str | None


def vtype_of(field: str) -> ValueType:
    return FIELD_BY_NAME[field].vtype


def values_from_answer(answer: Mapping[str, Any]) -> dict[FieldRef, str | None]:
    """Canonical values of one answer (BRD 6.3 layout), keyed by (field, item number)."""
    extraction = Extraction.model_validate(answer)
    return {
        (v.field, v.item_no): canonical(vtype_of(v.field), v.raw)
        for v in flatten_extraction(extraction)
    }


def numbers(values: Values) -> dict[FieldRef, Decimal]:
    """The numeric values that are present and readable, plus the amount in words."""
    nums: dict[FieldRef, Decimal] = {}
    for ref, text in values.items():
        if text is None or text == UNREADABLE or ref[0] not in FIELD_BY_NAME:
            continue
        if vtype_of(ref[0]) in NUMERIC:
            number = clean_number(text)
            if number is not None:
                nums[ref] = number
    words = words_to_amount(values.get(("amount_in_words", None)))
    if words is not None:
        nums[maths.WORDS] = words
    return nums


def _text(values: Values, field: str, item_no: int | None = None) -> str | None:
    value = values.get((field, item_no))
    return None if value == UNREADABLE else value


def _supplier_code(values: Values, ctx: RuleContext) -> str | None:
    gstin = _text(values, "supplier.gstin")
    if gstin and gstin[:2].isdigit():
        return gstin[:2]
    code = _text(values, "supplier.state_code")
    if code and code.isdigit():
        return code.zfill(2)
    return gst.place_state_code(_text(values, "supplier.state"), ctx.state_codes)


def _supply_type(nums: Mapping[FieldRef, Decimal], supplier: str | None,
                 place: str | None) -> str | None:
    by_tax = gst.supply_type_from_taxes(nums.get(maths.CGST), nums.get(maths.SGST),
                                        nums.get(maths.IGST))
    if by_tax is not None:
        return by_tax
    if supplier is None or place is None:
        return None
    return gst.INTRA if supplier == place else gst.INTER


def _maths(nums: Mapping[FieldRef, Decimal], ctx: RuleContext, supply_type: str | None,
           unreadable: frozenset[FieldRef]
           ) -> tuple[list[RuleCheck], list[tuple[RuleCheck, Equation]]]:
    checks: list[RuleCheck] = []
    equations: list[tuple[RuleCheck, Equation]] = []
    for built in maths.build_equations(nums, ctx.item_count, supply_type, unreadable):
        if isinstance(built, Equation):
            check = maths.evaluate(built, nums, ctx.settings.money_tolerance)
            equations.append((check, built))
            checks.append(check)
        else:
            checks.append(built)
    checks.append(maths.check_m08(nums))
    return checks, equations


def _gst(values: Values, nums: Mapping[FieldRef, Decimal], ctx: RuleContext,
         supplier: str | None, place: str | None) -> list[RuleCheck]:
    checks: list[RuleCheck] = []
    for ref, code_field in ((SUP, "supplier.state_code"), (BUY, "buyer.state_code")):
        value = _text(values, ref[0])
        checks += [gst.check_g01(value, ref), gst.check_g02(value, ref),
                   gst.check_g03(value, _text(values, code_field), ref, ctx.state_codes)]
    checks.append(gst.check_g04(supplier, place, nums.get(maths.CGST), nums.get(maths.SGST),
                                nums.get(maths.IGST)))
    bill_date = clean_date(_text(values, "invoice_date"))
    for i in range(1, ctx.item_count + 1):
        rate_ref = (f"{ITEM_PREFIX}gst_rate", i)
        checks.append(gst.check_g05(nums.get(rate_ref), bill_date, rate_ref, ctx.allowed_rates))
    checks.append(gst.check_g06(_text(values, "supplier.gstin"), _text(values, "buyer.gstin")))
    checks.append(gst.check_g07(_text(values, "invoice_number")))
    for i in range(1, ctx.item_count + 1):
        hsn_ref = (f"{ITEM_PREFIX}hsn_sac", i)
        checks.append(gst.check_g08(_text(values, hsn_ref[0], i), hsn_ref))
    checks.append(gst.check_g09(_text(values, "buyer.gstin"), ctx.settings.own_gstins))
    return checks


def _item_amounts(nums: Mapping[FieldRef, Decimal], count: int) -> list[Decimal | None]:
    keys = ("taxable_value", "total")
    return [nums.get((f"{ITEM_PREFIX}{k}", i)) for i in range(1, count + 1) for k in keys]


def run_rules(values: Values, ctx: RuleContext) -> RuleRun:
    """Every rule that can run on these values. A rule missing a value is not_applicable."""
    nums = numbers(values)
    supplier = _supplier_code(values, ctx)
    place = gst.place_state_code(_text(values, "place_of_supply"), ctx.state_codes)
    supply_type = _supply_type(nums, supplier, place)
    unreadable = frozenset(ref for ref, text in values.items() if text == UNREADABLE)
    maths_checks, equations = _maths(nums, ctx, supply_type, unreadable)
    checks = [
        *maths_checks,
        *_gst(values, nums, ctx, supplier, place),
        dates.check_d01(_text(values, "invoice_date"), ctx.today),
        safety.check_s04(nums.get(maths.GRAND), _item_amounts(nums, ctx.item_count)),
    ]
    return RuleRun(tuple(checks), tuple(equations), nums, supply_type)
