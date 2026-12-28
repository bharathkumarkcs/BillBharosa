"""The front page, then the four pages of BRD 5: My bills, Check bill, History, Test results.

Pages are Jinja2 templates with autoescape on, so text from a bill is always shown as
plain text, never as HTML (BRD 5, AT30). Every action goes through the same API.
"""

from __future__ import annotations

import re
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import urlencode
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Request
from fastapi.responses import FileResponse, HTMLResponse
from fastapi.templating import Jinja2Templates
from sqlmodel import select

from app import api, api_misc
from app.deps import AppContext, ctx, person
from core import config
from core.clean import display
from core.pipeline import VTYPES, field_name
from core.schema import ITEM_KEYS, BillState, ErrorCode, ValueType
from store import actions, repo
from store.db import session
from store.errors import ActionError
from store.value_actions import EDIT_REASONS
from store.models import Bill

TEMPLATES = Jinja2Templates(directory=str(Path(__file__).parent / "templates"))
INDIA = timezone(timedelta(hours=5, minutes=30))
router = APIRouter()
Ctx = Annotated[AppContext, Depends(ctx)]

COUNTERS = (("READING", "Reading"), ("READY", "Ready"), ("NEEDS_REVIEW", "Needs review"),
            ("APPROVED", "Approved"), ("REJECTED", "Rejected"), ("SENT_BACK", "Sent back"))
LABEL_WORDS = {"accept": ("Accept", "green"), "send_for_review": ("Review", "amber"),
               "abstain": ("Can't read", "grey")}
SECTIONS = (("Bill details", ("document_type", "invoice_number", "invoice_date",
                              "place_of_supply", "reverse_charge", "supply_type",
                              "amount_in_words")),
            ("Supplier", ("supplier.",)), ("Buyer", ("buyer.",)), ("Totals", ("totals.",)))
PART_OF = {"line_items[]": "items", "totals": "totals"}


# ------------------------------------------------------------------ small helpers

def ist(moment: str | datetime | None) -> str:
    """Times are stored in UTC and shown in Indian time (BRD 9.3)."""
    if moment is None:
        return ""
    when = datetime.fromisoformat(moment) if isinstance(moment, str) else moment
    if when.tzinfo is None:
        when = when.replace(tzinfo=timezone.utc)
    return when.astimezone(INDIA).strftime("%d %b %Y, %H:%M")


def shown(field: str, value: str | None) -> str:
    vtype = VTYPES.get(field, ValueType.TEXT)
    text = display(vtype, value)
    return f"₹{text}" if vtype is ValueType.MONEY and text and text[0].isdigit() else text


def words(field: str, item_no: int | None = None) -> str:
    name = field_name((field, item_no))
    for old, new in (("line_items[", "Item "), ("].", ": "), ("totals.", ""),
                     ("supplier.", "Supplier "), ("buyer.", "Buyer "), ("_", " ")):
        name = name.replace(old, new)
    return name[:1].upper() + name[1:]


TEMPLATES.env.filters.update(ist=ist, words=words)
TEMPLATES.env.globals.update(shown=shown, label_words=LABEL_WORDS)


def _page(request: Request, name: str, **data: Any) -> HTMLResponse:
    return TEMPLATES.TemplateResponse(request, name, data)


# ------------------------------------------------------------------ Front page

# Real Patram numbers for the final version (V4), copied from results/final_v4b/tables.md
# (test split) and results/fresh_gst/tables.md (fresh held-out GST bills, frozen rules).
FRONT_NUMBERS = {
    "fresh_wrong": "1 of 3,982", "fresh_right": "99.97%", "test_precision": "99.8%",
    "test_catch": "98.0%", "test_accepted": "64.2%", "fresh_accepted": "70.2%",
    "value_count": "39,443", "bills": "1,138", "fresh_bills": "90",
}
# Silent errors (wrong values accepted) per version on the test split, same file.
SILENT_BY_VERSION = (("V0", "Patram alone", 2704), ("V1", "Two reads", 1201),
                     ("V2", "Rules", 645), ("V3", "Zoom reads", 79),
                     ("V4", "Final", 41))


@router.get("/", response_class=HTMLResponse)
def front_page(request: Request) -> HTMLResponse:
    """The public page: what BillBharosa does and how well, with a way in. No login."""
    top = max(n for _, _, n in SILENT_BY_VERSION)
    bars = [{"key": k, "name": name, "n": n, "share": max(n / top, 0.012)}
            for k, name, n in SILENT_BY_VERSION]
    return _page(request, "landing.html", numbers=FRONT_NUMBERS, bars=bars)


@router.get("/front/bill.png")
def front_bill() -> FileResponse:
    """The made-up sample bill shown on the front page."""
    return FileResponse(config.ROOT / "samples" / "bill_01.png", media_type="image/png")


# ------------------------------------------------------------------ My bills

@router.get("/app", response_class=HTMLResponse)
def my_bills(request: Request, c: Ctx, state: str | None = None, q: str | None = None,
             page: int = 1, size: int | None = None) -> HTMLResponse:
    page = min(max(page, 1), 10_000)
    size = size if size in PAGE_SIZES else None
    listed = api.list_bills(c, state=state, q=q, page=page, page_size=size)
    counts = listed["counts"]
    per_page = listed["page_size"]
    pages = max(1, -(-listed["total"] // per_page))
    first = (page - 1) * per_page + 1 if listed["total"] else 0
    return _page(request, "bills.html", bills=listed["bills"], counts=counts,
                 counters=COUNTERS, state=(state or "").upper(), q=q or "",
                 total=listed["total"], ready=api.ready_bills(c), page=page, pages=pages,
                 page_links=page_links(page, pages), size=size, sizes=PAGE_SIZES, per_page=per_page,
                 first=first, last=min(page * per_page, listed["total"]),
                 empty=sum(counts.values()) == 0)


PAGE_SIZES = (10, 25, 50, 100)


def page_links(page: int, pages: int) -> list[int | None]:
    """Page numbers to show: the first, the last and two either side; None is a gap."""
    keep = sorted({1, pages, *range(max(1, page - 2), min(pages, page + 2) + 1)})
    out: list[int | None] = []
    for n in keep:
        if out and n - (out[-1] or 0) > 1:
            out.append(None)
        out.append(n)
    return out


@router.post("/samples/load")
def load_samples(c: Ctx, who: Annotated[tuple[str, str], Depends(person)]
                 ) -> dict[str, Any]:
    """The 'try our sample bills' button: uploads samples/bill_01..05."""
    ids = []
    for path in sorted((config.ROOT / "samples").glob("bill_*.png")):
        with session(c.engine) as s:
            bill = actions.upload(s, path.read_bytes(), path.name, who, c.data_dir,
                                  c.settings)
            ids.append(bill.id)
    for bill_id in ids:
        c.worker.submit(bill_id)
    return {"bills": [repo.bill_ref(i) for i in ids]}


# ------------------------------------------------------------------ Check bill

def _section_of(field: str) -> str:
    for title, prefixes in SECTIONS:
        if any(field == p or (p.endswith(".") and field.startswith(p)) for p in prefixes):
            return title
    return "Bill details"


def _part(field: str) -> str:
    return next((part for prefix, part in PART_OF.items() if field.startswith(prefix)),
                "header")


def _doubtful(v: dict[str, Any]) -> bool:
    settled = v["human_status"] in ("CONFIRMED", "CORRECTED") or (
        v["human_status"] == "NONE" and v["status"] == "accept")
    return v["needed"] and not settled


def _bill_view(bill: dict[str, Any]) -> dict[str, Any]:
    sections: dict[str, list[dict[str, Any]]] = {title: [] for title, _ in SECTIONS}
    items: dict[int, dict[str, dict[str, Any]]] = {}
    needs_you = []
    for v in bill["values"]:
        v = {**v, "part": _part(v["field"]), "doubtful": _doubtful(v)}
        if v["doubtful"]:
            needs_you.append(v)
        if v["item_no"] is not None:
            items.setdefault(v["item_no"], {})[v["field"].removeprefix("line_items[].")] = v
        else:
            sections[_section_of(v["field"])].append(v)
    columns = [k for k in ITEM_KEYS if any(k in row for row in items.values())]  # bill order
    return {"needs_you": needs_you, "sections": sections, "items": dict(sorted(items.items())),
            "item_columns": columns}


def _next_bill(c: AppContext, bill_id: str) -> str | None:
    with session(c.engine) as s:
        rows = s.exec(select(Bill.id).where(Bill.state == BillState.NEEDS_REVIEW.value)
                      .order_by(Bill.id)).all()
    current = repo.parse_ref(bill_id, "b_")
    later = [i for i in rows if i != current]
    return repo.bill_ref(later[0]) if later else None


def _top_line(bill: dict[str, Any], doubtful: int) -> str:
    if bill["state"] in ("UPLOADED", "READING"):
        return f"Reading: {bill.get('progress') or 'waiting'}"
    if bill["state"] == "FAILED":
        return bill.get("last_error") or "The bill could not be read"
    if doubtful:
        return f"{doubtful} value{'s' if doubtful != 1 else ''} need{'' if doubtful != 1 else 's'} you"
    return bill.get("lock_message") or "Every needed value is settled"


CHECK_GROUPS = (("M", "Maths", "chart"), ("G", "GST rules", "bill"), ("D", "Dates", "clock"),
                ("S", "Safety", "lock"))


def _label_of(v: dict[str, Any]) -> str:
    """One of accept, review, missing, unreadable: the same words the list's details use."""
    if v["human_status"] in ("CONFIRMED", "CORRECTED"):
        return "accept"
    if v["human_status"] == "UNREADABLE":
        return "unreadable"
    if v["status"] == "abstain":
        missing = not v["needed"] and v.get("reason_code") != "UNREADABLE"
        return "missing" if missing else "unreadable"
    return "accept" if v["status"] == "accept" else "review"


AMOUNT_ROWS = (("Taxable value", "totals.taxable_value", "bill"), ("CGST", "totals.cgst", "chart"),
               ("SGST", "totals.sgst", "chart"), ("IGST", "totals.igst", "chart"),
               ("Round off", "totals.round_off", "minus"))


def _next_step(bill: dict[str, Any], doubtful: int) -> dict[str, str]:
    """The one thing to do now, in plain words, with where the button goes."""
    state = bill["state"]
    if state in ("UPLOADED", "READING"):
        return {"title": "Wait for the reading", "text": "Patram is reading the bill. This page updates by itself.",
                "button": "", "href": ""}
    if state == "FAILED":
        return {"title": "Try again", "text": bill.get("last_error") or "The bill could not be read.",
                "button": "Go to Try again", "href": "#retry"}
    if doubtful:
        return {"title": f"Settle {doubtful} value{'s' if doubtful != 1 else ''}",
                "text": "Check each value below against the bill, then approve it.",
                "button": "Go to the values", "href": "#needs-title"}
    if state == "READY":
        return {"title": "Approve the bill", "text": "Every needed value is settled and proved.",
                "button": "Go to Approve", "href": "#approve"}
    words = {"APPROVED": "This bill is approved and in the export.",
             "REJECTED": "This bill was rejected. The history shows why.",
             "SENT_BACK": "This bill was sent back for a clear copy."}
    return {"title": "Nothing to do", "text": words.get(state, "Nothing to do right now."), "button": "", "href": ""}


def _story(bill: dict[str, Any], doubtful: int) -> dict[str, Any]:
    """Everything the top of Check bill shows: facts, numbers, steps and the reasoning."""
    one = {v["field"]: (v["final_value"] if v["human_status"] == "CORRECTED" else v["value"])
           for v in bill["values"] if v["item_no"] is None}
    labels = {k: 0 for k in ("accept", "review", "missing", "unreadable")}
    for v in bill["values"]:
        labels[_label_of(v)] += 1
    groups = []
    for prefix, name, icon_name in CHECK_GROUPS:
        ran = [c for c in bill["checks"] if c["rule_id"].startswith(prefix)
               and c["result"] != "not_applicable"]
        if ran:
            passed = sum(c["result"] == "pass" for c in ran)
            groups.append({"name": name, "icon": icon_name, "passed": passed, "ran": len(ran)})
    ran_all = sum(g["ran"] for g in groups)
    passed_all = sum(g["passed"] for g in groups)
    count = len(bill["values"])
    read = bill["state"] not in ("UPLOADED", "READING", "FAILED")
    done = [True, read, read, read and not doubtful, bill["state"] == "APPROVED"]
    names = ["Received", "Read by Patram", "Checked by code",
             f"Settle {doubtful} value{'s' if doubtful != 1 else ''}" if doubtful else "Values settled", "Approve"]
    current = next((i for i, d in enumerate(done) if not d), None)
    steps = [{"n": i + 1, "name": n, "done": d, "now": i == current} for i, (n, d) in enumerate(zip(names, done))]
    all_checks = ran_all and passed_all == ran_all
    confidence = ("High" if all_checks and not doubtful else
                  "Medium" if all_checks and doubtful <= 3 else "Low") if read else "—"
    amounts = [{"name": n, "value": one.get(k), "icon": i} for n, k, i in AMOUNT_ROWS
               if one.get(k) not in (None, "", "0", "0.00", "0.0")]
    return {"one": one, "labels": labels, "groups": groups, "steps": steps,
            "stage": (current + 1) if current is not None else 5, "next": _next_step(bill, doubtful),
            "accepted_share": round(100 * labels["accept"] / max(1, count)), "value_count": count,
            "item_count": len({v["item_no"] for v in bill["values"] if v["item_no"] is not None}),
            "checks_ran": ran_all, "checks_passed": passed_all, "confidence": confidence,
            "amounts": amounts}


@router.get("/bills/{bill_id}", response_class=HTMLResponse)
def check_bill(request: Request, c: Ctx, bill_id: str) -> HTMLResponse:
    try:
        bill = api.get_bill(c, bill_id)
    except ActionError:
        missing = _page(request, "missing.html", what=bill_id[:20])
        missing.status_code = 404
        return missing
    view = _bill_view(bill)
    return _page(request, "bill.html", bill=bill, **view,
                 story=_story(bill, len(view["needs_you"])),
                 top_line=_top_line(bill, len(view["needs_you"])),
                 next_bill=_next_bill(c, bill_id),
                 reject_reasons=actions.REJECT_REASONS,
                 edit_reasons=EDIT_REASONS)


# ------------------------------------------------------------------ History

@router.get("/history", response_class=HTMLResponse)
def history_page(request: Request, c: Ctx, person: str | None = None,
                 state: str | None = None, supplier: str | None = None,
                 since: str | None = None, until: str | None = None,
                 bill_id: str | None = None, page: int = 1) -> HTMLResponse:
    error = None
    page = min(max(page, 1), 100_000)
    try:
        data = api_misc.history(c, bill_id=bill_id or None, person=person or None,
                                event_type=None, state=state or None,
                                supplier=supplier or None, since=since or None,
                                until=until or None, page=page)
    except ActionError as exc:
        error, data = exc.message, {"events": [], "more": False,
                                    "counters": api_misc._counters(c)}
    timeline: dict[str, list[dict[str, Any]]] = {}
    for e in reversed(data["events"]):  # each bill's timeline reads oldest first
        timeline.setdefault(e["bill_id"] or "Other", []).append(e)
    states = _bill_states(c, [k for k in timeline if k != "Other"])
    return _page(request, "history.html", timeline=timeline, counters=data["counters"],
                 states=states, error=error, page=page, more=data["more"],
                 query=_query(person=person, state=state, supplier=supplier, since=since,
                              until=until, bill_id=bill_id), filters={
                     "person": person or "", "state": state or "", "supplier": supplier or "",
                     "since": since or "", "until": until or "", "bill_id": bill_id or ""})


def _query(**values: str | None) -> str:
    """Filters for the pager links, safely encoded, ending in '&' when not empty."""
    kept = {k: v for k, v in values.items() if v}
    return urlencode(kept) + "&" if kept else ""


def _bill_states(c: AppContext, refs: list[str]) -> dict[str, str]:
    ids = [i for i in (repo.parse_ref(r, "b_") for r in refs) if i is not None]
    with session(c.engine) as s:
        rows = s.exec(select(Bill.id, Bill.state).where(Bill.id.in_(ids))).all() if ids else []
    return {repo.bill_ref(i): st for i, st in rows}


# ------------------------------------------------------------------ Test results

# Up to three folder levels of plain names, ending in .png: no "..", no drive, no "\\".
PICTURE_PATH = re.compile(r"(?:[A-Za-z0-9_-][A-Za-z0-9_.-]{0,99}/){0,3}"
                          r"[A-Za-z0-9_-][A-Za-z0-9_.-]{0,99}\.png")


@router.get("/results/files/{name:path}")
def result_picture(c: Ctx, name: str) -> FileResponse:
    """A chart or failure picture from results/; never a path outside it."""
    root = c.results_dir.resolve()
    path = (root / name).resolve()
    if not PICTURE_PATH.fullmatch(name) or ".." in name or root not in path.parents \
            or not path.is_file():
        raise ActionError(ErrorCode.NOT_FOUND, "No such picture")
    return FileResponse(path, media_type="image/png")


@router.get("/results", response_class=HTMLResponse)
def results_page(request: Request, c: Ctx) -> HTMLResponse:
    try:
        latest = api_misc.latest_results(c)
    except ActionError:
        latest = None
    return _page(request, "results.html", latest=latest)
