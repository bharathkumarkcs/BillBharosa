"""Finding which value is wrong (BRD 7.5).

A failed check involves several values; blame only the likely one, so the person
does not have to check too much.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from decimal import Decimal

from core.rules import maths
from core.rules.maths import Equation
from core.rules.runner import RuleContext, RuleRun, Values, run_rules
from core.schema import MATHS_RULES, PROOF_RULES, FieldRef, RuleCheck, RuleId, RuleResult

MAX_SPREAD = Decimal("1.00")
# Rules outside the maths group blame the value they check (BRD 7.5).
VALUE_RULES = frozenset({RuleId.M08, RuleId.G01, RuleId.G02, RuleId.G03, RuleId.G04,
                         RuleId.G06, RuleId.G09, RuleId.D01, RuleId.S04})


@dataclass(frozen=True)
class Blame:
    values: Mapping[FieldRef, str | None]  # after step 2 (switches to other readings)
    run: RuleRun
    blamed: Mapping[FieldRef, frozenset[RuleId]]
    expected: Mapping[FieldRef, Decimal]  # "The maths says ..." for blamed values
    maths_wrong_checks: tuple[RuleCheck, ...] = field(default=())
    proven: frozenset[FieldRef] = field(default=frozenset())

    @property
    def bill_maths_wrong(self) -> bool:
        return bool(self.maths_wrong_checks)


def _fails(run: RuleRun) -> int:
    return sum(1 for c in run.checks if c.result is RuleResult.FAIL)


def _switch_to_better_readings(
    values: Values, alternatives: Mapping[FieldRef, tuple[str, ...]], ctx: RuleContext
) -> tuple[dict[FieldRef, str | None], RuleRun]:
    """Step 2: try other readings; keep a switch only if fewer checks fail. Repeat."""
    current = dict(values)
    run = run_rules(current, ctx)
    while True:
        best: tuple[dict[FieldRef, str | None], RuleRun] | None = None
        for ref, readings in alternatives.items():
            for reading in readings:
                if reading == current.get(ref):
                    continue
                trial = {**current, ref: reading}
                trial_run = run_rules(trial, ctx)
                if _fails(trial_run) < _fails(best[1] if best else run):
                    best = (trial, trial_run)
        if best is None:
            return current, run
        current, run = best


def _refs_with(run: RuleRun, result: RuleResult, rules: frozenset[RuleId] | None = None
               ) -> frozenset[FieldRef]:
    return frozenset(
        ref for c in run.checks
        if c.result is result and (rules is None or c.rule_id in rules)
        for ref in c.fields
    )


def _failing(run: RuleRun) -> set[tuple[RuleId, tuple[FieldRef, ...]]]:
    return {(c.rule_id, c.fields) for c in run.checks if c.result is RuleResult.FAIL}


def _fix_explains_all(
    values: Values, ref: FieldRef, number: Decimal, run: RuleRun, ctx: RuleContext
) -> bool:
    """The corrected number clears every failed maths check and breaks no other check."""
    fixed = run_rules({**values, ref: format(number, "f")}, ctx)
    before = _failing(run)
    after = _failing(fixed)
    still_failing_maths = {f for f in after if f[0] in MATHS_RULES} & before
    return not still_failing_maths and after <= before


def _single_explainers(
    failed: list[tuple[RuleCheck, Equation]], values: Values, run: RuleRun,
    has_pass: frozenset[FieldRef], ctx: RuleContext,
) -> dict[FieldRef, Decimal]:
    """Step 3: values in every failed check, with no passing check, needing one number."""
    common = set(failed[0][0].fields)
    for check, _ in failed[1:]:
        common &= set(check.fields)
    found: dict[FieldRef, Decimal] = {}
    for ref in sorted(common - has_pass, key=str):
        solved = [maths.solve_for(eq, run.nums, ref) for _, eq in failed]
        if any(s is None for s in solved):
            continue
        numbers = [s for s in solved if s is not None]
        if max(numbers) - min(numbers) > MAX_SPREAD:
            continue
        if ref == maths.ROUND_OFF and not -1 <= numbers[0] <= 1:
            continue
        if not _fix_explains_all(values, ref, numbers[0], run, ctx):
            continue
        found[ref] = numbers[0]
    return found


def _blame_maths(
    failed: list[tuple[RuleCheck, Equation]], values: Values, run: RuleRun,
    has_pass: frozenset[FieldRef], ctx: RuleContext,
) -> tuple[dict[FieldRef, set[RuleId]], dict[FieldRef, Decimal]]:
    """Steps 3 to 5 for the failed maths checks that the reads do not all agree on."""
    blamed: dict[FieldRef, set[RuleId]] = {}
    rules = {c.rule_id for c, _ in failed}
    single = _single_explainers(failed, values, run, has_pass, ctx)
    if single:
        for ref in single:
            blamed[ref] = set(rules)
        return blamed, single
    involved = {ref for c, _ in failed for ref in c.fields}
    suspects = involved - has_pass or involved
    for check, _ in failed:
        for ref in check.fields:
            if ref in suspects:
                blamed.setdefault(ref, set()).add(check.rule_id)
    return blamed, {}


def find_blame(
    values: Values,
    alternatives: Mapping[FieldRef, tuple[str, ...]],
    agreed: frozenset[FieldRef],
    ctx: RuleContext,
) -> Blame:
    """BRD 7.5 steps 1 to 6.

    `values` start as the read-1 values (step 1), `alternatives` are the other reads'
    different values, and `agreed` are the values on which every read agrees (step 6).
    """
    current, run = _switch_to_better_readings(values, alternatives, ctx)
    # "A passing check of its own" means a passing proof rule (M01 to M07, G02).
    has_pass = _refs_with(run, RuleResult.PASS, PROOF_RULES)
    failed = [(c, eq) for c, eq in run.equations if c.result is RuleResult.FAIL]
    wrong_bill = [(c, eq) for c, eq in failed if set(c.fields) <= agreed]
    to_explain = [(c, eq) for c, eq in failed if not set(c.fields) <= agreed]

    blamed, expected = ((_blame_maths(to_explain, current, run, has_pass, ctx))
                        if to_explain else ({}, {}))
    for check in run.checks:
        if check.result is RuleResult.FAIL and check.rule_id in VALUE_RULES:
            for ref in check.fields:
                blamed.setdefault(ref, set()).add(check.rule_id)

    return Blame(
        values=current,
        run=run,
        blamed={ref: frozenset(rules) for ref, rules in blamed.items()},
        expected=expected,
        maths_wrong_checks=tuple(c for c, _ in wrong_bill),
        proven=_refs_with(run, RuleResult.PASS, PROOF_RULES),
    )


def maths_value(run: RuleRun, ref: FieldRef) -> Decimal | None:
    """The number the maths gives for one value, from the first check that involves it."""
    for check, eq in run.equations:
        if ref in check.fields and check.rule_id in MATHS_RULES:
            solved = maths.solve_for(eq, run.nums, ref)
            if solved is not None:
                return solved
    return None
