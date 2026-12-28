"""Bill endpoints of BRD 11.1. The pages use the same API that a judge can call."""

from __future__ import annotations

import threading
from functools import lru_cache
from pathlib import Path
from typing import Annotated, Any

from fastapi import APIRouter, Depends, File, Query, UploadFile
from fastapi.responses import Response
from sqlmodel import Session, func, select

from app.deps import (
    ApproveReadyBody,
    AppContext,
    CorrectBody,
    NoteBody,
    ReasonBody,
    ctx,
    person,
)
from core.bands import bands
from core import config
from core.intake import FileNotAllowed, render_pages
from core.schema import LABEL_TO_STATUS, BillState, ErrorCode, Label, Status
from store import actions, repo, value_actions
from store.db import session
from store.errors import ActionError
from store.models import Bill, BillVersion

router = APIRouter(prefix="/api")
Ctx = Annotated[AppContext, Depends(ctx)]
Person = Annotated[tuple[str, str], Depends(person)]
PAGE_SIZE = 50
PARTS = {"header": 0, "items": 1, "totals": 2}
REVIEW_FIRST = (BillState.NEEDS_REVIEW.value, BillState.FAILED.value,
                BillState.SENT_BACK.value)


async def _read_upload(upload: UploadFile, max_bytes: int) -> bytes:
    data = await upload.read(max_bytes + 1)
    if len(data) > max_bytes:
        raise FileNotAllowed(f"file is larger than {max_bytes // (1024 * 1024)} MB")
    return data


def _bill_out(s: Session, c: AppContext, bill: Bill) -> dict[str, Any]:
    """BRD 11.2 result plus what the pages need (DECISIONS D-047)."""
    out = repo.bill_result(s, bill, c.pass_mark).to_api()
    version = repo.current_version(s, bill)
    fvs = repo.field_values(s, version)
    out.update(lock_message=repo.lock_of(bill, fvs).message, progress=bill.progress,
               last_error=bill.last_error, file_name=bill.file_name,
               version=bill.current_version,
               photo_quality=version.photo_quality if version else None)  # Q01
    return out


# ------------------------------------------------------------------ upload and list

@router.post("/bills")
async def upload_bills(c: Ctx, who: Person, files: list[UploadFile] = File(...)
                       ) -> dict[str, Any]:
    most = c.settings.limits.files  # BRD 10.6 limits.files (D-076)
    if len(files) > most:
        raise ActionError(ErrorCode.FILE_NOT_ALLOWED, f"Upload at most {most} files")
    bills, refused = [], []
    max_bytes = c.settings.limits.file_mb * 1024 * 1024
    for upload in files:
        name = upload.filename or "bill"
        try:
            data = await _read_upload(upload, max_bytes)
            with session(c.engine) as s:
                bill = actions.upload(s, data, name, who, c.data_dir, c.settings)
            bills.append({"bill_id": repo.bill_ref(bill.id), "file_name": bill.file_name,
                          "state": bill.state})
            c.worker.submit(bill.id)
        except FileNotAllowed as exc:  # one bad file never stops the others (AT02)
            refused.append({"file_name": name[:200], "error": {
                "code": ErrorCode.FILE_NOT_ALLOWED.value, "message": str(exc)}})
    if not bills:
        raise ActionError(ErrorCode.FILE_NOT_ALLOWED,
                          refused[0]["error"]["message"] if refused else "No file sent")
    return {"bills": bills, "refused": refused}


def _row(s: Session, bill: Bill) -> dict[str, Any]:
    fvs = repo.field_values(s, repo.current_version(s, bill))
    shown = {fv.field: repo.final_value(fv) or fv.system_value
             for fv in fvs if fv.item_no is None}
    return {"bill_id": repo.bill_ref(bill.id), "file_name": bill.file_name,
            "state": bill.state, "progress": bill.progress,
            "supplier": shown.get("supplier.name"),
            "invoice_number": shown.get("invoice_number"),
            "invoice_date": shown.get("invoice_date"),
            "grand_total": shown.get("totals.grand_total"),
            "buyer": shown.get("buyer.name"),
            "doubtful": repo.lock_of(bill, fvs).values_left,
            "value_count": len(fvs), "accepted": sum(_is_accepted(fv) for fv in fvs),
            "uploaded_at": bill.uploaded_at.isoformat()}


def _is_accepted(fv: Any) -> bool:
    """Accepted by the checks, or settled as right by a person."""
    if fv.human_status in ("CONFIRMED", "CORRECTED"):
        return True
    return fv.human_status == "NONE" and \
        LABEL_TO_STATUS[Label(fv.label)] == Status.ACCEPT


def _matches(row: dict[str, Any], q: str) -> bool:
    words = (row["file_name"], row["supplier"], row["invoice_number"], row["bill_id"])
    return any(q in (w or "").lower() for w in words)


def ready_bills(c: AppContext) -> list[dict[str, Any]]:
    """Every READY bill, for 'Approve all ready bills' (not only the first page)."""
    with session(c.engine) as s:
        bills = s.exec(select(Bill).where(Bill.state == BillState.READY.value)
                       .order_by(Bill.id)).all()
        return [_row(s, b) for b in bills]


@router.get("/bills")
def list_bills(c: Ctx, state: str | None = None, q: str | None = None,
               page: Annotated[int, Query(ge=1, le=10_000)] = 1,
               page_size: Annotated[int | None, Query(ge=5, le=100)] = None) -> dict[str, Any]:
    size = page_size or PAGE_SIZE
    start = (page - 1) * size
    with session(c.engine) as s:
        counts = dict(s.exec(select(Bill.state, func.count()).group_by(Bill.state)).all())
        query = select(Bill)
        if state:
            # "Reading" also covers bills still waiting their turn (BRD 5.1 progress).
            wanted = ("UPLOADED", "READING") if state.upper() == "READING" else (state.upper(),)
            query = query.where(Bill.state.in_(wanted))
        bills = list(s.exec(query).all())
        bills.sort(key=lambda b: (b.state not in REVIEW_FIRST, -b.id))
        if q:  # a search looks inside the read values, so every bill needs its row
            rows = [r for r in (_row(s, b) for b in bills) if _matches(r, q.strip().lower()[:100])]
            total, rows = len(rows), rows[start:start + size]
        else:  # only the shown page is built: a long list stays quick
            total, rows = len(bills), [_row(s, b) for b in bills[start:start + size]]
    return {"bills": rows, "total": total, "page": page, "page_size": size, "counts": counts}


@router.get("/bills/{bill_id}")
def get_bill(c: Ctx, bill_id: str) -> dict[str, Any]:
    with session(c.engine) as s:
        return _bill_out(s, c, actions.get_bill(s, bill_id))


@router.get("/bills/{bill_id}/image")
def bill_image(c: Ctx, bill_id: str, version: int | None = None,
               page: Annotated[int, Query(ge=1, le=10)] = 1,
               part: str | None = None) -> Response:
    with session(c.engine) as s:
        bill = actions.get_bill(s, bill_id)
        number = version or bill.current_version
        row = s.exec(select(BillVersion).where(BillVersion.bill_id == bill.id,
                                               BillVersion.version == number)).first()
    if row is None:
        raise ActionError(ErrorCode.NOT_FOUND, f"No version {number} of this bill")
    if part is not None and part not in PARTS:
        raise ActionError(ErrorCode.VALUE_NOT_VALID, "part is header, items or totals")
    with _RENDERING:  # at most two pictures are made at once, to save memory
        png = _picture(row.file_path, row.sha256, page, part, c.settings)
    return Response(png, media_type="image/png", headers={"Cache-Control": "max-age=3600"})


_RENDERING = threading.BoundedSemaphore(2)


@lru_cache(maxsize=32)
def _picture(file_path: str, sha256: str, page: int, part: str | None,
             settings: config.Settings) -> bytes:
    """A page or a zoomed part, kept for the next request (the file never changes)."""
    try:
        _, pages = render_pages(Path(file_path).read_bytes(), settings)
    except OSError as exc:
        raise ActionError(ErrorCode.NOT_FOUND, "The stored file of this bill is missing") \
            from exc
    if page > len(pages):
        raise ActionError(ErrorCode.NOT_FOUND, f"The bill has {len(pages)} page{'' if len(pages) == 1 else 's'}")
    png = pages[page - 1].png
    return png if part is None else bands(png, settings)[PARTS[part]]


# ------------------------------------------------------------------ one value

def _value_action(c: AppContext, bill_id: str, value_id: str, run) -> dict[str, Any]:  # noqa: ANN001
    with session(c.engine) as s:
        bill = actions.get_bill(s, bill_id)
        fv = actions.get_value(s, bill, value_id)
        outcome = run(s, bill, fv)  # not saved: nothing stored, the value stays open (AT10)
        result = _bill_out(s, c, bill)
    return {"saved": outcome.saved, "warning": outcome.warning,
            "expected_by_maths": outcome.expected_by_maths, "bill": result}


@router.post("/bills/{bill_id}/values/{value_id}/confirm")
def confirm_value(c: Ctx, who: Person, bill_id: str, value_id: str, body: NoteBody
                  ) -> dict[str, Any]:
    return _value_action(c, bill_id, value_id, lambda s, b, fv: value_actions.confirm(
        s, b, fv, who, body.note, c.settings))


@router.post("/bills/{bill_id}/values/{value_id}/correct")
def correct_value(c: Ctx, who: Person, bill_id: str, value_id: str, body: CorrectBody
                  ) -> dict[str, Any]:
    return _value_action(c, bill_id, value_id, lambda s, b, fv: value_actions.correct(
        s, b, fv, who, new_value=body.new_value, reason=body.reason, note=body.note,
        keep=body.keep, settings=c.settings, today=c.today))


@router.post("/bills/{bill_id}/values/{value_id}/unreadable")
def unreadable_value(c: Ctx, who: Person, bill_id: str, value_id: str, body: NoteBody
                     ) -> dict[str, Any]:
    return _value_action(c, bill_id, value_id, lambda s, b, fv: value_actions.unreadable(
        s, b, fv, who, body.note, c.settings))


# ------------------------------------------------------------------ whole bill

@router.post("/bills/{bill_id}/flags/{flag}/settle")
def settle_flag(c: Ctx, who: Person, bill_id: str, flag: str, body: NoteBody
                ) -> dict[str, Any]:
    with session(c.engine) as s:
        bill = actions.get_bill(s, bill_id)
        actions.settle_flag(s, bill, flag, who, body.note)
        return _bill_out(s, c, bill)


@router.post("/bills/approve-ready")
def approve_ready(c: Ctx, who: Person, body: ApproveReadyBody) -> dict[str, Any]:
    with session(c.engine) as s:
        done, skipped = actions.approve_ready(s, body.bill_ids, who)
    return {"approved": done,
            "skipped": [{"bill_id": k.bill_id, "reason": k.reason} for k in skipped]}


@router.post("/bills/{bill_id}/approve")
def approve(c: Ctx, who: Person, bill_id: str) -> dict[str, Any]:
    with session(c.engine) as s:
        bill = actions.get_bill(s, bill_id)
        message = actions.approve(s, bill, who)
        nxt = s.exec(select(Bill.id).where(Bill.state == BillState.NEEDS_REVIEW.value,
                                           Bill.id != bill.id).order_by(Bill.id)).first()
        return {"message": message, "bill": _bill_out(s, c, bill),
                "next_bill": repo.bill_ref(nxt) if nxt else None}


@router.post("/bills/{bill_id}/reject")
def reject(c: Ctx, who: Person, bill_id: str, body: ReasonBody) -> dict[str, Any]:
    with session(c.engine) as s:
        bill = actions.get_bill(s, bill_id)
        actions.reject(s, bill, who, body.reason, body.note)
        return _bill_out(s, c, bill)


@router.post("/bills/{bill_id}/send-back")
def send_back(c: Ctx, who: Person, bill_id: str, body: ReasonBody) -> dict[str, Any]:
    with session(c.engine) as s:
        bill = actions.get_bill(s, bill_id)
        message = actions.send_back(s, bill, who, body.reason, body.note)
        return {"message": message, "bill": _bill_out(s, c, bill)}


@router.post("/bills/{bill_id}/new-copy")
async def new_copy(c: Ctx, who: Person, bill_id: str, file: UploadFile = File(...)
                   ) -> dict[str, Any]:
    data = await _read_upload(file, c.settings.limits.file_mb * 1024 * 1024)
    with session(c.engine) as s:
        bill = actions.new_copy(s, actions.get_bill(s, bill_id), data,
                                file.filename or "bill", who, c.data_dir, c.settings)
        out = _bill_out(s, c, bill)
        bill_no = bill.id
    c.worker.submit(bill_no)
    return out


@router.post("/bills/{bill_id}/retry")
def retry(c: Ctx, who: Person, bill_id: str) -> dict[str, Any]:
    with session(c.engine) as s:
        bill = actions.get_bill(s, bill_id)
        actions.retry(s, bill)
        out = _bill_out(s, c, bill)
        bill_no = bill.id
    c.worker.submit(bill_no)
    return out


@router.post("/bills/{bill_id}/reopen")
def reopen(c: Ctx, who: Person, bill_id: str, body: NoteBody) -> dict[str, Any]:
    with session(c.engine) as s:
        bill = actions.get_bill(s, bill_id)
        actions.reopen(s, bill, who, body.note)
        return _bill_out(s, c, bill)
