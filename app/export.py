"""Download of approved bills (BRD 9.4): bills sheet, items sheet, corrections file."""

from __future__ import annotations

import csv
import io
import json
from collections.abc import Sequence
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

from openpyxl import Workbook
from sqlmodel import Session, select

from core.schema import BillState, HumanStatus
from store import repo
from store.models import Bill, Check, Event, FieldValue

BILL_COLUMNS = (
    ("bill id", None), ("supplier name", "supplier.name"),
    ("supplier GST number", "supplier.gstin"), ("buyer GST number", "buyer.gstin"),
    ("bill number", "invoice_number"), ("date", "invoice_date"),
    ("place of supply", "place_of_supply"), ("taxable value", "totals.taxable_value"),
    ("CGST", "totals.cgst"), ("SGST", "totals.sgst"), ("IGST", "totals.igst"),
    ("round-off", "totals.round_off"), ("grand total", "totals.grand_total"),
)
BILL_TAIL = ("approved by", "approved at", "number of corrected values")
ITEM_COLUMNS = (
    ("description", "description"), ("HSN or SAC", "hsn_sac"), ("quantity", "quantity"),
    ("unit", "unit"), ("rate", "rate"), ("taxable value", "taxable_value"),
    ("GST rate", "gst_rate"), ("CGST", "cgst_amount"), ("SGST", "sgst_amount"),
    ("IGST", "igst_amount"),
)
# Cells starting with these could run as a formula in a spreadsheet; quote them.
FORMULA_START = ("=", "+", "-", "@", "\t", "\r")
# Times are stored in UTC and shown in Indian time (BRD 9.3, D-073).
INDIA = timezone(timedelta(hours=5, minutes=30))


def india_time(moment: datetime | None) -> str | None:
    if moment is None:
        return None
    when = moment if moment.tzinfo else moment.replace(tzinfo=timezone.utc)
    return when.astimezone(INDIA).isoformat(timespec="seconds")


def _safe(cell: Any) -> Any:
    if isinstance(cell, str) and cell.startswith(FORMULA_START) and not _is_number(cell):
        return "'" + cell
    return cell


def _is_number(text: str) -> bool:
    try:
        float(text)
    except ValueError:
        return False
    return True


def _approved(s: Session) -> list[tuple[Bill, list[FieldValue]]]:
    bills = s.exec(select(Bill).where(Bill.state == BillState.APPROVED.value)
                   .order_by(Bill.id)).all()
    return [(b, repo.field_values(s, repo.current_version(s, b))) for b in bills]


def _shown(fv: FieldValue) -> str | None:
    return repo.final_value(fv) or fv.system_value


def tables(s: Session) -> tuple[list[list[Any]], list[list[Any]]]:
    bill_rows = [[h for h, _ in BILL_COLUMNS] + list(BILL_TAIL)]
    item_rows = [["bill id", "item number"] + [h for h, _ in ITEM_COLUMNS]]
    for bill, fvs in _approved(s):
        top = {fv.field: _shown(fv) for fv in fvs if fv.item_no is None}
        corrected = sum(1 for fv in fvs if fv.human_status == HumanStatus.CORRECTED.value)
        ref = repo.bill_ref(bill.id)
        bill_rows.append([ref] + [top.get(f) for _, f in BILL_COLUMNS[1:]] + [
            bill.decided_by, india_time(bill.decided_at),
            corrected])
        for item_no in sorted({fv.item_no for fv in fvs if fv.item_no is not None}):
            cells = {fv.field.removeprefix("line_items[]."): _shown(fv)
                     for fv in fvs if fv.item_no == item_no}
            item_rows.append([ref, item_no] + [cells.get(k) for _, k in ITEM_COLUMNS])
    return bill_rows, item_rows


def to_csv(rows: Sequence[Sequence[Any]]) -> bytes:
    buf = io.StringIO()
    writer = csv.writer(buf)
    for row in rows:
        writer.writerow([_safe(c) for c in row])
    return buf.getvalue().encode("utf-8-sig")


def to_xlsx(bill_rows: Sequence[Sequence[Any]], item_rows: Sequence[Sequence[Any]]) -> bytes:
    book = Workbook()
    sheet = book.active
    sheet.title = "Bills"
    for row in bill_rows:
        sheet.append([_safe(c) for c in row])
    items = book.create_sheet("Items")
    for row in item_rows:
        items.append([_safe(c) for c in row])
    buf = io.BytesIO()
    book.save(buf)
    return buf.getvalue()


def write_corrections(s: Session, path: Path) -> int:
    """exports/corrections.jsonl: corrected values with their rule results (BRD 9.4)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    lines = []
    for bill, fvs in _approved(s):
        checks = s.exec(select(Check).where(Check.bill_version_id == fvs[0].bill_version_id)
                        ).all() if fvs else []
        rules = {c.rule_id: c.result for c in checks}
        for fv in fvs:
            if fv.human_status != HumanStatus.CORRECTED.value:
                continue
            event = s.exec(select(Event).where(Event.field_value_id == fv.id)
                           .order_by(Event.id.desc())).first()
            lines.append(json.dumps({
                "bill_id": repo.bill_ref(bill.id), "field": fv.field, "item_no": fv.item_no,
                "system_value": fv.system_value, "final_value": fv.final_value,
                "reason": event.reason if event else None, "rule_results": rules},
                ensure_ascii=False))
    path.write_text("".join(line + "\n" for line in lines), encoding="utf-8")
    return len(lines)
