"""Maths rules M01 to M08 (BRD 7.1).

Each maths check is an equation over the bill's numbers whose `residual` is 0 when
the check holds. Every residual is linear in any single value, so `solve_for` can say
which number one value must have for the check to hold ("The maths says ...").
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal

from core.schema import FieldRef, RuleCheck, RuleId, RuleResult

Nums = Mapping[FieldRef, Decimal]
Residual = Callable[[Nums], Decimal]

CENT = Decimal("0.01")
ZERO = Decimal("0")
HUNDRED = Decimal("100")
TAXABLE: FieldRef = ("totals.taxable_value", None)
CGST: FieldRef = ("totals.cgst", None)
SGST: FieldRef = ("totals.sgst", None)
IGST: FieldRef = ("totals.igst", None)
TAX_TOTAL: FieldRef = ("totals.tax_total", None)
DISCOUNT: FieldRef = ("totals.discount", None)
OTHER: FieldRef = ("totals.other_charges", None)
ROUND_OFF: FieldRef = ("totals.round_off", None)
GRAND: FieldRef = ("totals.grand_total", None)
WORDS: FieldRef = ("amount_in_words", None)  # holds the number parsed from the words
INTRA = "intra_state"


def item(key: str, item_no: int) -> FieldRef:
    return (f"line_items[].{key}", item_no)


@dataclass(frozen=True)
class Equation:
    rule_id: RuleId
    refs: tuple[FieldRef, ...]  # the values a failure can blame
    residual: Residual


class Tolerance:
    """Structural type for settings.money_tolerance (pass_ and near in rupees)."""

    pass_: Decimal
    near: Decimal


def grade(difference: Decimal, tol: Tolerance) -> RuleResult:
    """Up to 0.05 rupees is pass, up to 1.00 is near, more is fail."""
    gap = abs(difference)
    if gap <= tol.pass_:
        return RuleResult.PASS
    if gap <= tol.near:
        return RuleResult.NEAR
    return RuleResult.FAIL


def evaluate(eq: Equation, nums: Nums, tol: Tolerance) -> RuleCheck:
    diff = eq.residual(nums)
    return RuleCheck(eq.rule_id, grade(diff, tol), eq.refs,
                     difference=abs(diff).quantize(CENT, rounding=ROUND_HALF_UP))


def solve_for(eq: Equation, nums: Nums, ref: FieldRef) -> Decimal | None:
    """The number `ref` must have, the others staying the same, for the residual to be 0."""
    if ref not in nums:
        return None
    x0 = nums[ref]
    f0 = eq.residual(nums)
    slope = eq.residual({**nums, ref: x0 + 1}) - f0
    if slope == ZERO:
        return None
    return (x0 - f0 / slope).quantize(CENT, rounding=ROUND_HALF_UP)


def check_m08(nums: Nums) -> RuleCheck:
    """Round-off is between -1 and +1."""
    if ROUND_OFF not in nums:
        return RuleCheck(RuleId.M08, RuleResult.NOT_APPLICABLE, (ROUND_OFF,))
    ok = -1 <= nums[ROUND_OFF] <= 1
    return RuleCheck(RuleId.M08, RuleResult.PASS if ok else RuleResult.FAIL, (ROUND_OFF,))


# --------------------------------------------------------------------------
# Building the equations of one bill
# --------------------------------------------------------------------------


def _sum(n: Nums, refs: tuple[FieldRef, ...]) -> Decimal:
    return sum((n.get(r, ZERO) for r in refs), ZERO)


def _na(rule: RuleId, refs: tuple[FieldRef, ...]) -> RuleCheck:
    return RuleCheck(rule, RuleResult.NOT_APPLICABLE, refs)


def _m01(nums: Nums, i: int) -> Equation | RuleCheck:
    q, r, t = item("quantity", i), item("rate", i), item("taxable_value", i)
    if not {q, r, t} <= nums.keys():
        return _na(RuleId.M01, (q, r, t))
    return Equation(RuleId.M01, (q, r, t), lambda n: n[q] * n[r] - n[t])


def _m02(nums: Nums, i: int, unreadable: frozenset[FieldRef]) -> Equation | RuleCheck:
    t, g = item("taxable_value", i), item("gst_rate", i)
    all_taxes = (item("cgst_amount", i), item("sgst_amount", i), item("igst_amount", i))
    taxes = tuple(r for r in all_taxes if r in nums)
    if not {t, g} <= nums.keys() or not taxes or unreadable & set(all_taxes):
        return _na(RuleId.M02, (t, g, *taxes))
    return Equation(RuleId.M02, (t, g, *taxes),
                    lambda n: n[t] * n[g] / HUNDRED - _sum(n, taxes))


def _m03(nums: Nums, count: int) -> Equation | RuleCheck:
    items = tuple(item("taxable_value", i) for i in range(1, count + 1))
    refs = (*items, TAXABLE)
    if count == 0 or not set(refs) <= nums.keys():
        return _na(RuleId.M03, refs)
    return Equation(RuleId.M03, refs, lambda n: _sum(n, items) - n[TAXABLE])


def _tax_refs(nums: Nums) -> tuple[FieldRef, ...]:
    split = tuple(r for r in (CGST, SGST, IGST) if r in nums)
    if split:
        return split
    return (TAX_TOTAL,) if TAX_TOTAL in nums else ()


TAX_INPUTS = frozenset({CGST, SGST, IGST, TAX_TOTAL})
M05_INPUTS = TAX_INPUTS | {OTHER, DISCOUNT, ROUND_OFF}


def _m04(nums: Nums, count: int, unreadable: frozenset[FieldRef]) -> Equation | RuleCheck:
    pairs = tuple((item("taxable_value", i), item("gst_rate", i)) for i in range(1, count + 1))
    taxes = _tax_refs(nums)
    refs = (*(r for pair in pairs for r in pair), *taxes)
    if count == 0 or not taxes or not set(refs) <= nums.keys() or unreadable & TAX_INPUTS:
        return _na(RuleId.M04, refs or (CGST, SGST, IGST))
    return Equation(RuleId.M04, refs,
                    lambda n: sum((n[t] * n[g] / HUNDRED for t, g in pairs), ZERO)
                    - _sum(n, taxes))


def _bill_has_tax(nums: Nums, count: int) -> bool:
    keys = ("gst_rate", "cgst_amount", "sgst_amount", "igst_amount")
    return any(nums.get(item(k, i), ZERO) > ZERO for i in range(1, count + 1) for k in keys)


def _m05(nums: Nums, count: int, unreadable: frozenset[FieldRef]) -> Equation | RuleCheck:
    """Unreadable inputs, or no tax printed on a bill whose items carry tax: not applicable."""
    taxes = _tax_refs(nums)
    extras = tuple(r for r in (OTHER, ROUND_OFF) if r in nums)
    has_discount = DISCOUNT in nums
    refs = (TAXABLE, *taxes, *extras, *((DISCOUNT,) if has_discount else ()), GRAND)
    if (not {TAXABLE, GRAND} <= nums.keys() or unreadable & M05_INPUTS
            or (not taxes and _bill_has_tax(nums, count))):
        return _na(RuleId.M05, refs)

    def residual(n: Nums) -> Decimal:
        plain = n[TAXABLE] + _sum(n, taxes) + _sum(n, extras) - n[GRAND]
        if not has_discount:
            return plain
        return min(plain, plain - n[DISCOUNT], key=abs)  # pass when one of them fits

    return Equation(RuleId.M05, refs, residual)


def _m06(nums: Nums, supply_type: str | None) -> Equation | RuleCheck:
    if supply_type != INTRA or not {CGST, SGST} <= nums.keys():
        return _na(RuleId.M06, (CGST, SGST))
    return Equation(RuleId.M06, (CGST, SGST), lambda n: n[CGST] - n[SGST])


def _m07(nums: Nums) -> Equation | RuleCheck:
    if not {GRAND, WORDS} <= nums.keys():
        return _na(RuleId.M07, (GRAND,))
    return Equation(RuleId.M07, (GRAND,), lambda n: n[GRAND] - n[WORDS])


def build_equations(
    nums: Nums, item_count: int, supply_type: str | None,
    unreadable: frozenset[FieldRef] = frozenset(),
) -> list[Equation | RuleCheck]:
    """In rule order: an Equation for each check that can run, else a not_applicable check.

    `unreadable` values are printed but not clear; a check that needs one cannot run.
    """
    built: list[Equation | RuleCheck] = []
    built += [_m01(nums, i) for i in range(1, item_count + 1)]
    built += [_m02(nums, i, unreadable) for i in range(1, item_count + 1)]
    built += [_m03(nums, item_count), _m04(nums, item_count, unreadable),
              _m05(nums, item_count, unreadable), _m06(nums, supply_type), _m07(nums)]
    return built
