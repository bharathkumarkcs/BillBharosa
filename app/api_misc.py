"""Health, one-file extract, history, export and test results (BRD 11.1)."""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from typing import Annotated, Any

from fastapi import APIRouter, Depends, File, Query, UploadFile
from fastapi.responses import Response
from sqlmodel import func, or_, select
from starlette.concurrency import run_in_threadpool

from app import export
from app.api import _read_upload
from app.deps import AppContext, ctx, person
from app.worker import PATRAM_DOWN
from core.pipeline import read_bill, to_bill_result
from core.schema import ErrorCode, EventType, HumanStatus, Label
from store import repo
from store.db import session
from store.errors import ActionError
from store.models import Bill, BillVersion, Event, FieldValue

router = APIRouter(prefix="/api")
Ctx = Annotated[AppContext, Depends(ctx)]
EVENTS_PAGE = 200
RESULTS_FILE = "summary.json"
DATE_ONLY = len("2026-12-24")
INDIA = timezone(timedelta(hours=5, minutes=30))


@router.get("/health")
def health(c: Ctx) -> dict[str, Any]:
    try:
        reachable = bool(c.reader.is_reachable())
    except Exception:  # a health check never fails the page
        reachable = False
    return {"app": "ok", "patram_reachable": reachable, "backend": c.backend,
            "message": None if reachable else PATRAM_DOWN}


@router.post("/extract")
async def extract(c: Ctx, file: UploadFile = File(...)) -> dict[str, Any]:
    """Check one file and return the result at once. Nothing is stored."""
    data = await _read_upload(file, c.settings.limits.file_mb * 1024 * 1024)
    result = await run_in_threadpool(read_bill, data, c.reader, settings=c.settings,
                                     pass_mark=c.pass_mark, today=c.today)
    return to_bill_result(result.decision, "extract").to_api()


def _event_out(e: Event, fields: dict[int, FieldValue] | None = None) -> dict[str, Any]:
    fv = (fields or {}).get(e.field_value_id) if e.field_value_id else None
    return {"id": e.id, "field": fv.field if fv else None,
            "item_no": fv.item_no if fv else None, "bill_id": repo.bill_ref(e.bill_id) if e.bill_id else None,
            "bill_version": e.bill_version,
            "value_id": repo.value_ref(e.field_value_id) if e.field_value_id else None,
            "event_type": e.event_type, "person": e.person, "role": e.role,
            "old_value": e.old_value, "new_value": e.new_value, "reason": e.reason,
            "note": e.note, "created_at": e.created_at.isoformat(),
            "app_version": e.app_version}


def _counters(c: AppContext) -> dict[str, int]:
    with session(c.engine) as s:
        def count(*where) -> int:  # noqa: ANN002
            return s.exec(select(func.count()).select_from(FieldValue).where(*where)).one()
        silent = s.exec(select(func.count()).select_from(Event).where(
            Event.event_type == EventType.SILENT_ERROR_FOUND.value)).one()
        return {
            "accepted_by_system": count(FieldValue.label == Label.ACCEPT.value,
                                        FieldValue.human_status == HumanStatus.NONE.value),
            "confirmed_by_person": count(FieldValue.human_status
                                         == HumanStatus.CONFIRMED.value),
            "corrected_by_person": count(FieldValue.human_status
                                         == HumanStatus.CORRECTED.value),
            "silent_errors_found": silent,
        }


def _since(text: str | None) -> datetime | None:
    if not text:
        return None
    try:
        moment = datetime.fromisoformat(text)
    except ValueError as exc:
        raise ActionError(ErrorCode.VALUE_NOT_VALID, "Dates look like 2026-12-24") from exc
    # A date without a zone is Indian time, as the pages show it (BRD 9.3).
    return moment if moment.tzinfo else moment.replace(tzinfo=INDIA)


def _bills_of_supplier(text: str):  # noqa: ANN202
    """Bills whose supplier name contains the text (the person's value if corrected)."""
    pattern = f"%{text.strip()[:100]}%"
    named = select(BillVersion.bill_id).join(
        FieldValue, FieldValue.bill_version_id == BillVersion.id).where(
        FieldValue.field == "supplier.name",
        or_(FieldValue.system_value.ilike(pattern), FieldValue.final_value.ilike(pattern)))
    return named


@router.get("/history")
def history(c: Ctx, bill_id: str | None = None, person: str | None = None,
            event_type: str | None = None, state: str | None = None,
            supplier: str | None = None,
            since: str | None = None, until: str | None = None,
            page: Annotated[int, Query(ge=1, le=100_000)] = 1) -> dict[str, Any]:
    query = select(Event)
    if bill_id:
        number = repo.parse_ref(bill_id, "b_")
        if number is None:
            raise ActionError(ErrorCode.NOT_FOUND, f"No bill {bill_id[:20]}")
        query = query.where(Event.bill_id == number)
    if person:
        query = query.where(Event.person == person)
    if event_type:
        query = query.where(Event.event_type == event_type.upper())
    if state:
        query = query.where(Event.bill_id.in_(select(Bill.id).where(
            Bill.state == state.upper())))
    if supplier:
        query = query.where(Event.bill_id.in_(_bills_of_supplier(supplier)))
    if (start := _since(since)) is not None:
        query = query.where(Event.created_at >= start)
    if (end := _since(until)) is not None:
        if len(until or "") <= DATE_ONLY:  # "until 2026-12-24" includes that whole day
            end += timedelta(days=1)
        query = query.where(Event.created_at < end)
    with session(c.engine) as s:
        rows = s.exec(query.order_by(Event.id.desc()).offset((page - 1) * EVENTS_PAGE)
                      .limit(EVENTS_PAGE)).all()
        ids = {e.field_value_id for e in rows if e.field_value_id}
        fields = {fv.id: fv for fv in s.exec(select(FieldValue).where(
            FieldValue.id.in_(ids))).all()} if ids else {}
        events = [_event_out(e, fields) for e in rows]
    return {"events": events, "page": page, "page_size": EVENTS_PAGE,
            "more": len(events) == EVENTS_PAGE, "counters": _counters(c)}


@router.get("/export")
def export_bills(c: Ctx, who: Annotated[tuple[str, str], Depends(person)],
                 format: str = "csv") -> Response:  # noqa: A002
    if format not in ("csv", "xlsx"):
        raise ActionError(ErrorCode.VALUE_NOT_VALID, "format is csv or xlsx")
    with session(c.engine) as s:
        bill_rows, item_rows = export.tables(s)
        export.write_corrections(s, c.exports_dir / "corrections.jsonl")
        repo.add_event(s, EventType.DOWNLOAD_DONE, who, new=f"{len(bill_rows) - 1} bills "
                       f"as {format}")
    if format == "csv":
        return Response(export.to_csv(bill_rows), media_type="text/csv", headers={
            "Content-Disposition": 'attachment; filename="approved_bills.csv"'})
    return Response(export.to_xlsx(bill_rows, item_rows), media_type=(
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"), headers={
        "Content-Disposition": 'attachment; filename="approved_bills.xlsx"'})


@router.get("/results/latest")
def latest_results(c: Ctx) -> dict[str, Any]:
    """The newest results/**/summary.json that evaluate.py wrote (DECISIONS D-059).

    `folder` is the summary's folder relative to results/, and `pictures` lists every .png
    in it, so the trade-off chart shows even if the summary does not name it.
    """
    files = sorted(c.results_dir.rglob(RESULTS_FILE), key=lambda p: p.stat().st_mtime)
    if not files:
        raise ActionError(ErrorCode.NOT_FOUND, "No test has been run yet")
    latest = files[-1]
    try:
        data = json.loads(latest.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise ActionError(ErrorCode.NOT_FOUND, "The latest results file cannot be read") \
            from exc
    folder = latest.parent.relative_to(c.results_dir).as_posix()
    prefix = "" if folder == "." else folder + "/"
    pictures = sorted(prefix + p.name for p in latest.parent.glob("*.png"))
    return {"file": prefix + latest.name, "folder": prefix.rstrip("/"), "pictures": pictures,
            "results": data}
