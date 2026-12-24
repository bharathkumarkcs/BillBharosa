"""What a person can do with one value (BRD 4), and running the checks again."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from datetime import date

from sqlmodel import Session

from core import config
from core.clean import (
    UNREADABLE,
    canonical,
    clean_date,
    clean_money,
    clean_number,
    is_missing,
    is_unreadable,
    money_text,
    values_agree,
)
from core.pipeline import VTYPES, field_name
from core.rules.blame import maths_value
from core.rules.runner import RuleContext, RuleRun, run_rules
from core.schema import (
    MATHS_RULES,
    ErrorCode,
    EventType,
    FieldRef,
    Flag,
    HumanStatus,
    Label,
    RuleResult,
    ValueType,
)
from store import repo
from store.errors import MIN_NOTE, ActionError, need_note
from store.models import Bill, FieldValue

# Reasons for typing a value (BRD 4 "a reason from the list"; DECISIONS D-046).
EDIT_REASONS = ("read wrong", "missing on the reading", "another reading is right",
                "maths gives the right value", "other")
OPEN_STATES = repo.OPEN_FOR_WORK


@dataclass(frozen=True)
class ValueOutcome:
    """`saved` is False when a check still fails: the value stays open (BRD 4)."""

    saved: bool
    human_status: str
    warning: str | None = None
    expected_by_maths: str | None = None


def _check_open(bill: Bill) -> None:
    if bill.state not in OPEN_STATES:
        raise ActionError(ErrorCode.WRONG_STATE,
                          f"Values cannot be changed while the bill is {bill.state}")


def rerun(s: Session, bill: Bill, values: dict[FieldRef, str | None],
          settings: config.Settings, today: date | None) -> RuleRun:
    items = {item for (_, item) in values if item is not None}
    ctx = RuleContext.build(document_type=bill.document_type, item_count=len(items),
                            today=today, settings=settings)
    return run_rules(values, ctx)


def _after_change(s: Session, bill: Bill, settings: config.Settings) -> None:
    """READY becomes NEEDS_REVIEW when a change leaves something open (BRD 4)."""
    fvs = repo.field_values(s, repo.current_version(s, bill))
    if bill.state == "READY" and repo.lock_of(bill, fvs).locked:
        bill.state = "NEEDS_REVIEW"
    s.add(bill)


def confirm(s: Session, bill: Bill, fv: FieldValue, person: tuple[str, str],
            note: str | None, settings: config.Settings) -> ValueOutcome:
    _check_open(bill)
    if fv.system_value is None or fv.system_value == UNREADABLE:
        raise ActionError(ErrorCode.VALUE_NOT_VALID, "There is no value to confirm. Type the "
                          "value, or mark it as Can't read")
    text = need_note(note)
    return _set_confirmed(s, bill, fv, person, text, settings)


def _set_confirmed(s: Session, bill: Bill, fv: FieldValue, person: tuple[str, str],
                   note: str | None, settings: config.Settings) -> ValueOutcome:
    old = repo.final_value(fv)
    fv.human_status, fv.final_value = HumanStatus.CONFIRMED.value, fv.system_value
    repo.touch(fv)
    s.add(fv)
    repo.add_event(s, EventType.VALUE_CONFIRMED, person, bill=bill, value=fv, old=old,
                   new=fv.system_value, note=note)
    _after_change(s, bill, settings)
    return ValueOutcome(True, fv.human_status)


def unreadable(s: Session, bill: Bill, fv: FieldValue, person: tuple[str, str],
               note: str | None, settings: config.Settings) -> ValueOutcome:
    _check_open(bill)
    text = need_note(note)
    old = repo.final_value(fv)
    fv.human_status, fv.final_value = HumanStatus.UNREADABLE.value, None
    repo.touch(fv)
    s.add(fv)
    repo.add_event(s, EventType.VALUE_UNREADABLE, person, bill=bill, value=fv, old=old,
                   note=text)
    _after_change(s, bill, settings)
    return ValueOutcome(True, fv.human_status)


_PARSERS = {ValueType.MONEY: clean_money, ValueType.NUMBER: clean_number,
            ValueType.DATE: clean_date}
_GSTIN = re.compile(r"[0-9A-Z]{15}")


def _typed_value(vtype: ValueType, raw: str | None) -> str | None:
    """A typed value must be a proper value of its type (DECISIONS D-048)."""
    if raw is None or is_missing(raw) or is_unreadable(raw):
        return None  # "Can't read" is its own action
    parser = _PARSERS.get(vtype)
    if parser is not None and parser(raw.strip()) is None:
        return None
    clean = canonical(vtype, raw)
    if vtype is ValueType.GSTIN and (clean is None or not _GSTIN.fullmatch(clean)):
        return None
    return clean


def _clean_new(fv: FieldValue, new_value: str | None) -> str:
    vtype = VTYPES.get(fv.field, ValueType.TEXT)
    clean = _typed_value(vtype, new_value)
    if clean is None:
        raise ActionError(ErrorCode.VALUE_NOT_VALID,
                          f"'{(new_value or '').strip()[:40]}' is not a valid "
                          f"{vtype.value} for {field_name((fv.field, fv.item_no))}")
    return clean


def _failing(run: RuleRun, ref: FieldRef) -> list:
    return [c for c in run.checks if c.result is RuleResult.FAIL and ref in c.fields]


def _warning(run: RuleRun, ref: FieldRef, failing: list) -> tuple[str, str | None]:
    rules = ", ".join(sorted({c.rule_id.value for c in failing}))
    expected = maths_value(run, ref)
    if expected is None:
        return f"Check {rules} still fails with this value.", None
    shown = money_text(expected)
    return f"Check {rules} still fails. The maths gives {shown}.", shown


def _reason(fv: FieldValue, clean: str, reason: str | None, note: str | None) -> str:
    """'Use this reading' needs no reason; a typed value needs one from the list."""
    vtype = VTYPES.get(fv.field, ValueType.TEXT)
    readings = [*json.loads(fv.other_readings), fv.expected_by_maths]
    if not reason and any(r and values_agree(vtype, r, clean) for r in readings):
        return "another reading is right"
    if reason not in EDIT_REASONS:
        raise ActionError(ErrorCode.VALUE_NOT_VALID,
                          f"Choose a reason: {', '.join(EDIT_REASONS)}")
    if reason == "other":
        need_note(note)
    return reason


def correct(s: Session, bill: Bill, fv: FieldValue, person: tuple[str, str], *,
            new_value: str | None, reason: str | None, note: str | None, keep: bool,
            settings: config.Settings, today: date | None) -> ValueOutcome:
    _check_open(bill)
    clean = _clean_new(fv, new_value)
    vtype = VTYPES.get(fv.field, ValueType.TEXT)
    if fv.system_value is not None and values_agree(vtype, fv.system_value, clean):
        return _set_confirmed(s, bill, fv, person, note or "Use this reading", settings)
    why = _reason(fv, clean, reason, note)
    ref = (fv.field, fv.item_no)
    fvs = repo.field_values(s, repo.current_version(s, bill))
    values = {**repo.values_now(fvs), ref: clean}
    run = rerun(s, bill, values, settings, today)
    failing = _failing(run, ref)
    keep = keep or len((note or "").strip()) >= MIN_NOTE  # a note keeps the value (BRD 4)
    if failing and not keep:
        warning, expected = _warning(run, ref, failing)
        return ValueOutcome(False, fv.human_status, warning, expected)
    kept_note = need_note(note, "a note to keep this value") if failing else note
    _save_correction(s, bill, fv, person, clean, why, kept_note)
    repo.save_checks(s, fv.bill_version_id, run.checks)
    _settle_maths_flag(s, bill, run, person, kept_note if failing else None)
    if failing and bill.state == "READY":
        bill.state = "NEEDS_REVIEW"  # BRD 4: an edit that breaks a check
    _after_change(s, bill, settings)
    return ValueOutcome(True, fv.human_status)


def _save_correction(s: Session, bill: Bill, fv: FieldValue, person: tuple[str, str],
                     clean: str, reason: str, note: str | None) -> None:
    accepted = fv.label == Label.ACCEPT.value and fv.human_status == HumanStatus.NONE.value
    old = repo.final_value(fv) if fv.human_status != HumanStatus.NONE.value \
        else fv.system_value
    fv.human_status, fv.final_value = HumanStatus.CORRECTED.value, clean
    repo.touch(fv)
    s.add(fv)
    # BRD 4: a person changing a value the system had accepted is a silent error found.
    kind = EventType.SILENT_ERROR_FOUND if accepted else EventType.VALUE_CORRECTED
    repo.add_event(s, kind, person, bill=bill, value=fv, old=old, new=clean, reason=reason,
                   note=note)


def _settle_maths_flag(s: Session, bill: Bill, run: RuleRun, person: tuple[str, str],
                       note: str | None) -> None:
    """BILL_MATHS_WRONG is settled when the maths now adds up, or a person keeps a value
    with a note (DECISIONS D-045)."""
    maths_fail = any(c.result is RuleResult.FAIL and c.rule_id in MATHS_RULES
                     for c in run.checks)
    if maths_fail and note is None:
        return
    flags = repo.flags_of(bill)
    changed = False
    for f in flags:
        if f["flag"] == Flag.BILL_MATHS_WRONG.value and not f["settled"]:
            f.update(settled=True, settled_by=person[0],
                     note=note or "The maths adds up after the correction")
            changed = True
    if changed:
        bill.flags = repo.dumps(flags)
        repo.add_event(s, EventType.FLAG_SETTLED, person, bill=bill,
                       new=Flag.BILL_MATHS_WRONG.value, note=note)
