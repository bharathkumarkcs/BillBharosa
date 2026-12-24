"""Saving a reading and building the BRD 11.2 result from the database."""

from __future__ import annotations

import json
import re
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from typing import Any

from sqlmodel import Session, select

from core.clean import UNREADABLE
from core.pipeline import PipelineResult, field_name
from core.schema import (
    APP_VERSION,
    LABEL_TO_STATUS,
    PROMPTS_VERSION,
    RULES_VERSION,
    BillResult,
    BillState,
    CheckOut,
    EventType,
    FieldRef,
    Flag,
    FlagOut,
    HumanStatus,
    Label,
    RuleCheck,
    ValueOut,
    VersionsOut,
)
from store.models import Bill, BillVersion, Check, Event, FieldValue, Read, utcnow

SYSTEM = ("system", "system")  # person and role of events written by the app itself
SETTLED_BY_PERSON = (HumanStatus.CONFIRMED.value, HumanStatus.CORRECTED.value)
OPEN_FOR_WORK = (BillState.READY.value, BillState.NEEDS_REVIEW.value)


# --------------------------------------------------------------------------
# Ids shown in the API: b_0012 and v_0101
# --------------------------------------------------------------------------


def bill_ref(bill_id: int) -> str:
    return f"b_{bill_id:04d}"


def value_ref(value_id: int) -> str:
    return f"v_{value_id:04d}"


def parse_ref(text: str, prefix: str) -> int | None:
    digits = text[len(prefix):] if text.startswith(prefix) else text
    return int(digits) if re.fullmatch(r"[0-9]{1,11}", digits) else None


def dumps(data: Any) -> str:
    return json.dumps(data, ensure_ascii=False, default=str)


# --------------------------------------------------------------------------
# Events
# --------------------------------------------------------------------------


def add_event(s: Session, event_type: EventType, person: tuple[str, str], *,
              bill: Bill | None = None, value: FieldValue | None = None,
              old: str | None = None, new: str | None = None,
              reason: str | None = None, note: str | None = None) -> Event:
    event = Event(
        bill_id=bill.id if bill else None,
        bill_version=bill.current_version if bill else None,
        field_value_id=value.id if value else None,
        event_type=event_type.value, person=person[0], role=person[1],
        old_value=old, new_value=new, reason=reason, note=note, app_version=APP_VERSION,
    )
    s.add(event)
    return event


# --------------------------------------------------------------------------
# Saving one reading
# --------------------------------------------------------------------------


def _save_reads(s: Session, version_id: int, result: PipelineResult) -> None:
    for r in result.reads:
        s.add(Read(bill_version_id=version_id, read_name=r.read_name.value,
                   prompt_version=r.prompt_version, model_name=r.model_name,
                   raw_text=r.raw_text, parsed=None if r.parsed is None else dumps(r.parsed),
                   min_prob=r.min_prob, seconds=r.seconds))


def save_checks(s: Session, version_id: int, checks: Iterable[RuleCheck]) -> None:
    """Replace the checks of a version (they are run again after a person's change)."""
    for old in s.exec(select(Check).where(Check.bill_version_id == version_id)).all():
        s.delete(old)
    for c in checks:
        s.add(Check(bill_version_id=version_id, rule_id=c.rule_id.value, result=c.result.value,
                    fields=dumps([field_name(ref) for ref in c.fields]),
                    difference=None if c.difference is None else float(c.difference),
                    detail=c.detail))


def _flags_json(flags: Sequence[FlagOut]) -> str:
    return dumps([{"flag": f.flag.value, "settled": f.settled, "detail": f.detail,
                   "settled_by": None, "note": None} for f in flags])


def save_reading(s: Session, bill: Bill, version: BillVersion, result: PipelineResult) -> None:
    """Store reads, values, checks and flags; set the bill state. One transaction."""
    decision = result.decision
    page = result.intake.first_page
    version.pages, version.width, version.height = len(result.intake.pages), page.width, \
        page.height
    version.photo_quality = result.intake.photo_quality
    version.duplicate_key = "|".join(result.duplicate_key) if result.duplicate_key else None
    version.supply_type, version.no_items = decision.supply_type, decision.no_items
    version.always_review, version.pass_mark = decision.always_review, decision.pass_mark
    s.add(version)
    _save_reads(s, version.id, result)
    for v in decision.values:
        s.add(FieldValue(
            bill_version_id=version.id, field=v.field, item_no=v.item_no, needed=v.needed,
            system_value=v.value, other_readings=dumps(list(v.other_readings)),
            expected_by_maths=v.expected_by_maths, points=v.points, label=v.label.value,
            reason_code=v.reason_code.value if v.reason_code else None, reason=v.reason))
    save_checks(s, version.id, decision.checks)
    bill.document_type = decision.document_type.value if decision.document_type else None
    bill.flags, bill.state, bill.progress = _flags_json(decision.flags), decision.state.value, None
    bill.last_error = None
    s.add(bill)
    add_event(s, EventType.READ_DONE, SYSTEM, bill=bill, new=f"{result.calls} Patram calls")
    add_event(s, EventType.BILL_LABELLED, SYSTEM, bill=bill, new=decision.state.value)



# --------------------------------------------------------------------------
# Reading back
# --------------------------------------------------------------------------


def current_version(s: Session, bill: Bill) -> BillVersion | None:
    return s.exec(select(BillVersion).where(BillVersion.bill_id == bill.id,
                                            BillVersion.version == bill.current_version)).first()


def field_values(s: Session, version: BillVersion | None) -> list[FieldValue]:
    if version is None:
        return []
    query = select(FieldValue).where(FieldValue.bill_version_id == version.id)
    return list(s.exec(query.order_by(FieldValue.id)).all())


def flags_of(bill: Bill) -> list[dict[str, Any]]:
    return json.loads(bill.flags or "[]")


def value_now(fv: FieldValue) -> str | None:
    """The value the rules use now: the person's value if there is one."""
    if fv.human_status == HumanStatus.CORRECTED.value:
        return fv.final_value
    if fv.human_status == HumanStatus.UNREADABLE.value:
        return UNREADABLE
    return fv.system_value


def values_now(fvs: Iterable[FieldValue]) -> dict[FieldRef, str | None]:
    return {(fv.field, fv.item_no): value_now(fv) for fv in fvs}


def final_value(fv: FieldValue) -> str | None:
    if fv.human_status in SETTLED_BY_PERSON:
        return fv.final_value
    if fv.human_status == HumanStatus.NONE.value and fv.label == Label.ACCEPT.value:
        return fv.system_value
    return None


def is_settled(fv: FieldValue) -> bool:
    if fv.human_status in SETTLED_BY_PERSON:
        return True
    return fv.human_status == HumanStatus.NONE.value and fv.label == Label.ACCEPT.value


@dataclass(frozen=True)
class Lock:
    """BRD 4 lock rule: the four points, and the words for the button."""

    locked: bool
    values_left: int
    flags_left: int
    unreadable: int
    message: str | None


def _plural(n: int, word: str) -> str:
    return f"{n} more {word}{'' if n == 1 else 's'}"


def lock_of(bill: Bill, fvs: Sequence[FieldValue]) -> Lock:
    needed = [fv for fv in fvs if fv.needed]
    left = sum(1 for fv in needed if not is_settled(fv))
    unreadable = sum(1 for fv in needed if fv.human_status == HumanStatus.UNREADABLE.value)
    flags = flags_of(bill)
    flags_left = sum(1 for f in flags if not f["settled"])
    not_a_bill = any(f["flag"] == Flag.NOT_A_BILL.value and not f["settled"] for f in flags)
    if not fvs:
        message = "This bill has not been read yet"
    elif not_a_bill:
        message = "This page is not a bill. Reject it."
    elif unreadable:
        message = "A needed value cannot be read. Reject the bill or send it back."
    elif left:
        message = f"Settle {_plural(left, 'value')} to approve"
    elif flags_left:
        message = f"Settle {_plural(flags_left, 'flag')} to approve"
    elif bill.state not in OPEN_FOR_WORK:
        message = f"A bill in {bill.state} cannot be approved"
    else:
        message = None
    return Lock(message is not None, left, flags_left, unreadable, message)


def _value_out(fv: FieldValue) -> ValueOut:
    return ValueOut(
        value_id=value_ref(fv.id), field=fv.field, item_no=fv.item_no, needed=fv.needed,
        value=fv.system_value, status=LABEL_TO_STATUS[Label(fv.label)], points=fv.points,
        reason_code=fv.reason_code, reason=fv.reason,
        other_readings=json.loads(fv.other_readings), expected_by_maths=fv.expected_by_maths,
        human_status=HumanStatus(fv.human_status), final_value=final_value(fv))


def _checks_out(s: Session, version: BillVersion | None) -> list[CheckOut]:
    if version is None:
        return []
    rows = s.exec(select(Check).where(Check.bill_version_id == version.id)
                  .order_by(Check.id)).all()
    return [CheckOut(rule_id=c.rule_id, result=c.result, fields=json.loads(c.fields),
                     difference=c.difference) for c in rows]


def bill_result(s: Session, bill: Bill, pass_mark: float) -> BillResult:
    version = current_version(s, bill)
    fvs = field_values(s, version)
    lock = lock_of(bill, fvs)
    flags = [FlagOut(flag=Flag(f["flag"]), settled=f["settled"], detail=f["detail"])
             for f in flags_of(bill)]
    return BillResult(
        bill_id=bill_ref(bill.id), state=BillState(bill.state),
        document_type=bill.document_type, approve_locked=lock.locked,
        values_left=lock.values_left, flags=flags, values=[_value_out(fv) for fv in fvs],
        checks=_checks_out(s, version),
        versions=VersionsOut(app=APP_VERSION, prompts=PROMPTS_VERSION, rules=RULES_VERSION,
                             pass_mark=version.pass_mark if version and version.pass_mark
                             is not None else pass_mark))


def touch(fv: FieldValue) -> None:
    fv.updated_at = utcnow()
