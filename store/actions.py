"""Bill actions and states (BRD 4): upload, flags, approve, reject, send back, reopen."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from pathlib import Path

from sqlmodel import Session, or_, select

from core import config
from core.intake import FileNotAllowed, check_file
from core.pipeline import field_name
from core.schema import BillState, ErrorCode, EventType, Flag, HumanStatus, Label, Role
from store import repo
from store.errors import ActionError, need_note
from store.models import Bill, BillVersion, FieldValue, User, utcnow

REJECT_REASONS = ("wrong document", "duplicate", "maths on the bill is wrong",
                  "not our purchase", "cannot be read", "other")
SEND_BACK_TEXT = ("Please send a clear copy of bill {invoice_number} dated {invoice_date}. "
                  "We could not read: {values}.")
EXTENSIONS = {"jpg": ".jpg", "png": ".png", "pdf": ".pdf"}
MAX_NAME = 200


# --------------------------------------------------------------------------
# Finding things
# --------------------------------------------------------------------------


def get_bill(s: Session, bill_ref: str) -> Bill:
    bill_id = repo.parse_ref(bill_ref, "b_")
    bill = s.get(Bill, bill_id) if bill_id is not None else None
    if bill is None:
        raise ActionError(ErrorCode.NOT_FOUND, f"No bill {bill_ref[:20]}")
    return bill


def get_value(s: Session, bill: Bill, value_ref: str) -> FieldValue:
    value_id = repo.parse_ref(value_ref, "v_")
    fv = s.get(FieldValue, value_id) if value_id is not None else None
    version = repo.current_version(s, bill)
    if fv is None or version is None or fv.bill_version_id != version.id:
        raise ActionError(ErrorCode.NOT_FOUND, f"No value {value_ref[:20]} on this bill")
    return fv


def remember_person(s: Session, person: tuple[str, str]) -> None:
    name, role = person
    if s.exec(select(User).where(User.name == name, User.role == role)).first() is None:
        s.add(User(name=name, role=role))


def _need_state(bill: Bill, *states: BillState) -> None:
    if bill.state not in {st.value for st in states}:
        allowed = " or ".join(st.value for st in states)
        raise ActionError(ErrorCode.WRONG_STATE,
                          f"This needs a bill in {allowed}; this bill is {bill.state}")


# --------------------------------------------------------------------------
# Upload
# --------------------------------------------------------------------------


def _save_file(data_dir: Path, bill_id: int, version: int, kind: str, data: bytes) -> Path:
    folder = Path(data_dir) / "files"
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"{repo.bill_ref(bill_id)}_v{version}{EXTENSIONS[kind]}"
    path.write_bytes(data)
    return path


def _add_version(s: Session, bill: Bill, data: bytes, data_dir: Path,
                 settings: config.Settings) -> BillVersion:
    intake = check_file(data, settings)  # raises FileNotAllowed
    path = _save_file(data_dir, bill.id, bill.current_version, intake.kind, data)
    page = intake.first_page
    version = BillVersion(bill_id=bill.id, version=bill.current_version, file_path=str(path),
                          sha256=intake.sha256, pages=len(intake.pages), width=page.width,
                          height=page.height, photo_quality=intake.photo_quality)
    s.add(version)
    return version


def upload(s: Session, data: bytes, file_name: str, person: tuple[str, str],
           data_dir: Path, settings: config.Settings) -> Bill:
    """One file becomes one bill in UPLOADED. Raises FileNotAllowed for a bad file."""
    check_file(data, settings)  # refuse before anything is stored
    bill = Bill(state=BillState.UPLOADED.value, file_name=_safe_name(file_name),
                uploaded_by=person[0])
    s.add(bill)
    s.flush()
    _add_version(s, bill, data, data_dir, settings)
    remember_person(s, person)
    repo.add_event(s, EventType.BILL_UPLOADED, person, bill=bill, new=bill.file_name)
    return bill


def _safe_name(file_name: str) -> str:
    name = Path(file_name or "bill").name.strip() or "bill"
    return name[:MAX_NAME]


def new_copy(s: Session, bill: Bill, data: bytes, file_name: str, person: tuple[str, str],
             data_dir: Path, settings: config.Settings) -> Bill:
    """A clear copy of a SENT_BACK bill starts as the next version in UPLOADED (AT14)."""
    _need_state(bill, BillState.SENT_BACK)
    check_file(data, settings)
    bill.current_version += 1
    _add_version(s, bill, data, data_dir, settings)
    bill.state, bill.flags, bill.file_name = BillState.UPLOADED.value, "[]", _safe_name(
        file_name)
    bill.decided_by = bill.decided_at = bill.decision_reason = bill.decision_note = None
    s.add(bill)
    remember_person(s, person)
    repo.add_event(s, EventType.NEW_COPY_RECEIVED, person, bill=bill,
                   new=f"version {bill.current_version}")
    return bill


# --------------------------------------------------------------------------
# Flags
# --------------------------------------------------------------------------


def settle_flag(s: Session, bill: Bill, flag: str, person: tuple[str, str],
                note: str | None) -> None:
    _need_state(bill, BillState.READY, BillState.NEEDS_REVIEW)
    flags = repo.flags_of(bill)
    found = next((f for f in flags if f["flag"] == flag), None)
    if found is None:
        raise ActionError(ErrorCode.NOT_FOUND, f"This bill has no flag {flag[:30]}")
    if flag == Flag.NOT_A_BILL.value:
        raise ActionError(ErrorCode.WRONG_STATE, "A page that is not a bill can only be "
                          "rejected")
    text = need_note(note)
    found.update(settled=True, settled_by=person[0], note=text)
    bill.flags = repo.dumps(flags)
    s.add(bill)
    remember_person(s, person)
    repo.add_event(s, EventType.FLAG_SETTLED, person, bill=bill, new=flag, note=text)


# --------------------------------------------------------------------------
# Approve
# --------------------------------------------------------------------------


def _values(s: Session, bill: Bill) -> list[FieldValue]:
    return repo.field_values(s, repo.current_version(s, bill))


def _value_of(fvs: Sequence[FieldValue], field: str) -> str | None:
    fv = next((f for f in fvs if f.field == field and f.item_no is None), None)
    return None if fv is None else (repo.final_value(fv) or fv.system_value)


def approve(s: Session, bill: Bill, person: tuple[str, str]) -> str:
    """Approve one bill, or raise LOCKED / WRONG_STATE. Returns the message to show."""
    _need_state(bill, BillState.READY, BillState.NEEDS_REVIEW)
    fvs = _values(s, bill)
    lock = repo.lock_of(bill, fvs)
    if lock.locked:
        raise ActionError(ErrorCode.LOCKED, lock.message or "Approve is locked")
    bill.state, bill.decided_by, bill.decided_at = BillState.APPROVED.value, person[0], \
        utcnow()
    s.add(bill)
    remember_person(s, person)
    repo.add_event(s, EventType.BILL_APPROVED, person, bill=bill, old=lock_state(lock),
                   new=BillState.APPROVED.value)
    number = _value_of(fvs, "invoice_number") or repo.bill_ref(bill.id)
    supplier = _value_of(fvs, "supplier.name") or "the supplier"
    return f"Bill {number} from {supplier} approved. Proceed for payment."


def lock_state(lock: repo.Lock) -> str:
    return "open" if not lock.locked else "locked"


@dataclass(frozen=True)
class Skipped:
    bill_id: str
    reason: str


def approve_ready(s: Session, bill_refs: Sequence[str], person: tuple[str, str]
                  ) -> tuple[list[str], list[Skipped]]:
    """Approve only bills that are READY now; one event for each bill (BRD 9.3)."""
    done: list[str] = []
    skipped: list[Skipped] = []
    for ref in dict.fromkeys(bill_refs):
        try:
            bill = get_bill(s, ref)
            if bill.state != BillState.READY.value:
                skipped.append(Skipped(ref, f"Bill is {bill.state}, not READY"))
                continue
            approve(s, bill, person)
            done.append(repo.bill_ref(bill.id))
        except ActionError as exc:
            skipped.append(Skipped(ref, exc.message))
    return done, skipped


# --------------------------------------------------------------------------
# Reject, send back, retry, reopen
# --------------------------------------------------------------------------


def reject(s: Session, bill: Bill, person: tuple[str, str], reason: str | None,
           note: str | None) -> None:
    _need_state(bill, BillState.NEEDS_REVIEW, BillState.SENT_BACK, BillState.FAILED)
    if not reason or not reason.strip():
        raise ActionError(ErrorCode.NOTE_NEEDED, "Choose a reason to reject the bill")
    if reason not in REJECT_REASONS:
        raise ActionError(ErrorCode.VALUE_NOT_VALID,
                          f"Choose a reason: {', '.join(REJECT_REASONS)}")
    text = need_note(note) if reason == "other" else (note or None)
    _decide(s, bill, person, BillState.REJECTED, reason, text, EventType.BILL_REJECTED)


def _decide(s: Session, bill: Bill, person: tuple[str, str], state: BillState,
            reason: str | None, note: str | None, event: EventType,
            new: str | None = None) -> None:
    old = bill.state
    bill.state, bill.decided_by, bill.decided_at = state.value, person[0], utcnow()
    bill.decision_reason, bill.decision_note = reason, note
    s.add(bill)
    remember_person(s, person)
    repo.add_event(s, event, person, bill=bill, old=old, new=new or state.value,
                   reason=reason, note=note)


def _words(name: str) -> str:
    text = name.replace("line_items[", "item ").replace("].", " ")
    return text.replace("totals.", "").replace(".", " ").replace("_", " ")


def send_back_message(fvs: Sequence[FieldValue]) -> str:
    missing = [fv for fv in fvs if fv.human_status == HumanStatus.UNREADABLE.value
               or (fv.needed and fv.human_status == HumanStatus.NONE.value
                   and fv.label == Label.ABSTAIN.value)]
    names = ", ".join(_words(field_name((fv.field, fv.item_no))) for fv in missing)
    return SEND_BACK_TEXT.format(invoice_number=_value_of(fvs, "invoice_number") or "-",
                                 invoice_date=_value_of(fvs, "invoice_date") or "-",
                                 values=names or "some values")


def send_back(s: Session, bill: Bill, person: tuple[str, str], reason: str | None,
              note: str | None) -> str:
    _need_state(bill, BillState.NEEDS_REVIEW)
    if any(f["flag"] == Flag.NOT_A_BILL.value for f in repo.flags_of(bill)):
        raise ActionError(ErrorCode.WRONG_STATE, "A page that is not a bill can only be "
                          "rejected")
    if not reason or not reason.strip():
        raise ActionError(ErrorCode.NOTE_NEEDED, "Write why the bill is sent back")
    message = send_back_message(_values(s, bill))
    _decide(s, bill, person, BillState.SENT_BACK, reason.strip()[:200], note,
            EventType.BILL_SENT_BACK, new=message)
    return message


def retry(s: Session, bill: Bill) -> None:
    """A FAILED bill waits for the worker again; the worker writes the read events."""
    _need_state(bill, BillState.FAILED)
    bill.state, bill.last_error = BillState.UPLOADED.value, None
    s.add(bill)


def reopen(s: Session, bill: Bill, person: tuple[str, str], note: str | None) -> None:
    if person[1] != Role.MANAGER.value:
        raise ActionError(ErrorCode.MANAGER_ONLY, "Only a manager can reopen a bill")
    _need_state(bill, BillState.APPROVED, BillState.REJECTED)
    text = need_note(note)
    old = bill.state
    bill.state = BillState.NEEDS_REVIEW.value
    bill.decided_by = bill.decided_at = bill.decision_reason = bill.decision_note = None
    s.add(bill)
    remember_person(s, person)
    repo.add_event(s, EventType.BILL_REOPENED, person, bill=bill, old=old,
                   new=BillState.NEEDS_REVIEW.value, note=text)


__all__ = ["FileNotAllowed", "REJECT_REASONS", "approve", "approve_ready", "get_bill",
           "get_value", "new_copy", "reject", "reopen", "retry", "send_back",
           "settle_flag", "upload"]


# --------------------------------------------------------------------------
# Duplicate re-check at save time (rule D02)
# --------------------------------------------------------------------------

def _same_bill(version: BillVersion):  # noqa: ANN202
    """Same file, or same supplier GST number + bill number + date (rule D02)."""
    if version.duplicate_key:
        return or_(BillVersion.sha256 == version.sha256,
                   BillVersion.duplicate_key == version.duplicate_key)
    return BillVersion.sha256 == version.sha256


def _add_duplicate_flag(s: Session, bill: Bill) -> bool:
    flags = repo.flags_of(bill)
    if bill.state not in repo.OPEN_FOR_WORK or any(
            f["flag"] == Flag.DUPLICATE_BILL.value for f in flags):
        return False
    flags.append({"flag": Flag.DUPLICATE_BILL.value, "settled": False,
                  "detail": "found when a copy read at the same time was saved",
                  "settled_by": None, "note": None})
    old = bill.state
    bill.flags, bill.state = repo.dumps(flags), BillState.NEEDS_REVIEW.value
    s.add(bill)
    repo.add_event(s, EventType.BILL_LABELLED, repo.SYSTEM, bill=bill, old=old, new=bill.state,
              reason="DUPLICATE_BILL")
    return True


def mark_late_duplicates(s: Session, bill: Bill, version: BillVersion) -> int:
    """Re-check D02 at save time, inside the save transaction (D-075).

    Two copies read at the same time each check D02 before the other is saved, so both
    could pass. Of two copies the later bill is the duplicate: flag this bill if an
    earlier one is saved, and flag later bills already saved with the same key.
    """
    same = _same_bill(version)
    current = (BillVersion.bill_id == Bill.id) & (BillVersion.version == Bill.current_version)
    earlier = s.exec(select(BillVersion.id).where(BillVersion.bill_id < bill.id, same)).first()
    marked = int(earlier is not None and _add_duplicate_flag(s, bill))
    later = s.exec(select(Bill).join(BillVersion, current).where(
        Bill.id > bill.id, same, BillVersion.duplicate_key.is_not(None))).all()
    return marked + sum(_add_duplicate_flag(s, other) for other in later)

