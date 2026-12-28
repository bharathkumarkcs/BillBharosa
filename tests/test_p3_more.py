"""More P3 tests: extract, image, flags, history, export, results, errors, thread worker."""

from __future__ import annotations

import io
import json
import time

from openpyxl import load_workbook
from PIL import Image

from core.readers.base import ReaderError
from core.readers.mock import MockReader
from core.schema import ReadName
from tests.test_p3_api import (  # noqa: F401  (make is a fixture)
    EXEC,
    MANAGER,
    NOTE,
    App,
    Switch,
    answer,
    make,
    review_bill,
    sample,
    value_of,
)


def test_extract_returns_the_result_and_stores_nothing(make):
    app = make()
    r = app.client.post("/api/extract", files={"file": ("b.png", sample(), "image/png")})
    assert r.status_code == 200
    assert r.json()["bill_id"] == "extract" and r.json()["values"]
    assert app.client.get("/api/bills").json()["total"] == 0


def test_extract_errors_use_the_brd_codes(make):
    app = make()
    bad = app.client.post("/api/extract", files={"file": ("b.jpg", b"MZ", "image/jpeg")})
    assert (bad.status_code, bad.json()["error"]["code"]) == (400, "FILE_NOT_ALLOWED")
    reader = Switch()
    reader.down = True
    down = make(reader).client.post("/api/extract",
                                    files={"file": ("b.png", sample(), "image/png")})
    assert (down.status_code, down.json()["error"]["code"]) == (502, "PATRAM_NOT_REACHABLE")
    broken = MockReader(script={ReadName.READ2: [ReaderError("x")] * 3})
    failed = make(broken).client.post("/api/extract",
                                      files={"file": ("b.png", sample(), "image/png")})
    assert failed.status_code == 502


def test_image_page_and_zoomed_part(make):
    app = make()
    bill = app.one()
    page = app.client.get(f"/api/bills/{bill['bill_id']}/image")
    part = app.client.get(f"/api/bills/{bill['bill_id']}/image", params={"part": "totals"})
    assert page.headers["content-type"] == "image/png"
    assert Image.open(io.BytesIO(part.content)).width == 1600
    assert app.client.get(f"/api/bills/{bill['bill_id']}/image",
                          params={"part": "x"}).status_code == 422
    assert app.client.get(f"/api/bills/{bill['bill_id']}/image",
                          params={"page": 3}).status_code == 404
    assert app.client.get(f"/api/bills/{bill['bill_id']}/image",
                          params={"version": 9}).status_code == 404


def test_duplicate_flag_is_settled_with_a_note_then_approve_opens(make):
    app = make()
    app.one()
    bill = app.one()
    path = f"/api/bills/{bill['bill_id']}/flags/DUPLICATE_BILL/settle"
    assert app.post(path, {}).json()["error"]["code"] == "NOTE_NEEDED"
    out = app.post(path, {"note": "I have checked this, it is a new bill"}).json()
    assert out["flags"][0]["settled"] and out["approve_locked"] is False
    missing = app.post(f"/api/bills/{bill['bill_id']}/flags/SUSPICIOUS_TEXT/settle",
                       {"note": NOTE})
    assert missing.status_code == 404


def test_not_a_bill_flag_can_only_be_rejected(make):
    letter = answer()
    letter["document_type"] = "other"
    letter["totals"] = {**letter["totals"], "grand_total": None}  # a letter has no total (D-088)
    app = make(MockReader(answer=letter))
    bill = app.one()
    assert "NOT_A_BILL" in [f["flag"] for f in bill["flags"]]
    r = app.post(f"/api/bills/{bill['bill_id']}/flags/NOT_A_BILL/settle", {"note": NOTE})
    assert (r.status_code, r.json()["error"]["code"]) == (409, "WRONG_STATE")
    ok = app.post(f"/api/bills/{bill['bill_id']}/reject", {"reason": "wrong document"})
    assert ok.json()["state"] == "REJECTED"


def test_headers_and_unknown_ids(make):
    app = make()
    bill = app.one()
    no_person = app.client.post(f"/api/bills/{bill['bill_id']}/approve")
    assert (no_person.status_code, no_person.json()["error"]["code"]) == (422,
                                                                         "VALUE_NOT_VALID")
    wrong_role = app.post(f"/api/bills/{bill['bill_id']}/approve", headers={
        "X-Person": "A", "X-Role": "boss"})
    assert wrong_role.status_code == 422
    assert app.client.get("/api/bills/b_9999").json()["error"]["code"] == "NOT_FOUND"
    assert app.client.get("/api/bills/hello").status_code == 404
    v = app.post(f"/api/bills/{bill['bill_id']}/values/v_9999/confirm", {"note": NOTE})
    assert v.status_code == 404
    bad_body = app.client.post(f"/api/bills/{bill['bill_id']}/reject", headers=EXEC,
                               content=b"not json")
    assert bad_body.json()["error"]["code"] == "VALUE_NOT_VALID"


def test_values_cannot_change_after_approval_and_wrong_values_are_refused(make):
    app = make()
    bill = app.one()
    total = value_of(bill, "totals.grand_total")
    path = f"/api/bills/{bill['bill_id']}/values/{total['value_id']}/correct"
    assert app.post(path, {"new_value": "abc", "reason": "read wrong"}).json()["error"][
        "code"] == "VALUE_NOT_VALID"
    assert app.post(path, {"new_value": "5.00", "reason": "because"}).status_code == 422
    app.post(f"/api/bills/{bill['bill_id']}/approve")
    late = app.post(path, {"new_value": "5.00", "reason": "read wrong"})
    assert (late.status_code, late.json()["error"]["code"]) == (409, "WRONG_STATE")


def test_use_this_reading_with_the_same_value_is_stored_as_confirmed(make):
    app, bill = review_bill(make)
    v = value_of(bill, "invoice_number")
    out = app.post(f"/api/bills/{bill['bill_id']}/values/{v['value_id']}/correct",
                   {"new_value": v["value"]}).json()
    assert value_of(out["bill"], "invoice_number")["human_status"] == "CONFIRMED"


def test_use_this_reading_from_another_read_needs_no_reason(make):
    app, bill = review_bill(make)
    v = value_of(bill, "invoice_number")
    other = v["other_readings"][0]
    out = app.post(f"/api/bills/{bill['bill_id']}/values/{v['value_id']}/correct",
                   {"new_value": other}).json()
    assert out["saved"]
    assert app.events(event_type="VALUE_CORRECTED")[0]["reason"] == "another reading is right"


def test_edit_on_a_ready_bill_that_breaks_a_check_makes_it_need_review(make):
    app = make()
    bill = app.one()
    gstin = value_of(bill, "supplier.gstin")
    path = f"/api/bills/{bill['bill_id']}/values/{gstin['value_id']}/unreadable"
    out = app.post(path, {"note": "Smudged on paper"}).json()["bill"]
    assert out["state"] == "NEEDS_REVIEW"


def test_history_filters_and_counters(make):
    app, bill = review_bill(make)
    v = value_of(bill, "invoice_number")
    app.post(f"/api/bills/{bill['bill_id']}/values/{v['value_id']}/confirm", {"note": NOTE})
    assert [e["event_type"] for e in app.events(person="Asha")] == ["VALUE_CONFIRMED",
                                                                    "BILL_UPLOADED"]
    assert app.events(state="NEEDS_REVIEW")
    assert app.events(since="2000-01-01", until="2999-01-01")
    bad = app.client.get("/api/history", params={"since": "yesterday"})
    assert bad.json()["error"]["code"] == "VALUE_NOT_VALID"
    counters = app.client.get("/api/history").json()["counters"]
    assert counters["confirmed_by_person"] == 1 and counters["accepted_by_system"] > 0


def test_export_has_only_approved_bills_and_the_corrections_file(make, tmp_path):
    app = make()
    approved = app.one()
    app.one(sample(2))  # stays READY, not in the file
    name = value_of(approved, "supplier.name")
    app.post(f"/api/bills/{approved['bill_id']}/values/{name['value_id']}/correct",
             {"new_value": "=HYPERLINK(1)", "reason": "read wrong"})
    app.post(f"/api/bills/{approved['bill_id']}/approve")
    xlsx = app.client.get("/api/export", params={"format": "xlsx"}, headers=EXEC)
    book = load_workbook(io.BytesIO(xlsx.content))
    bills = list(book["Bills"].values)
    assert len(bills) == 2 and bills[1][0] == approved["bill_id"]
    assert bills[1][1] == "'=HYPERLINK(1)"  # never a formula
    assert bills[1][12] == "220337.00" and bills[1][-1] == 1
    assert len(list(book["Items"].values)) == 4
    csv_text = app.client.get("/api/export", headers=EXEC).content.decode("utf-8-sig")
    assert csv_text.count("\n") == 2
    lines = (app.app.state.ctx.exports_dir / "corrections.jsonl").read_text("utf-8")
    assert json.loads(lines.splitlines()[0])["reason"] == "read wrong"
    assert app.events(event_type="DOWNLOAD_DONE")
    assert app.client.get("/api/export", params={"format": "pdf"},
                          headers=EXEC).status_code == 422


def test_results_latest(make, tmp_path):
    app = make()
    empty = app.client.get("/api/results/latest")
    assert empty.json()["error"]["message"] == "No test has been run yet"
    folder = tmp_path / "results"
    folder.mkdir(exist_ok=True)
    (folder / "run_1").mkdir()
    (folder / "run_1" / "summary.json").write_text('{"v": 1}', encoding="utf-8")
    (folder / "other.json").write_text('{"not": "a summary"}', encoding="utf-8")
    latest = app.client.get("/api/results/latest").json()
    assert latest["results"] == {"v": 1} and latest["file"] == "run_1/summary.json"


def test_send_back_and_new_copy_check_the_state(make):
    app = make()
    bill = app.one()
    r = app.post(f"/api/bills/{bill['bill_id']}/send-back", {"reason": "cannot be read"})
    assert r.json()["error"]["code"] == "WRONG_STATE"
    copy = app.client.post(f"/api/bills/{bill['bill_id']}/new-copy", headers=EXEC,
                           files={"file": ("c.png", sample(), "image/png")})
    assert copy.status_code == 409
    assert app.post(f"/api/bills/{bill['bill_id']}/retry").status_code == 409


def test_too_many_files_and_list_filters(make):
    app = make()
    many = app.client.post("/api/bills", headers=EXEC, files=[
        ("files", (f"{i}.png", b"x", "image/png")) for i in range(21)])
    assert many.status_code == 400
    app.one()
    assert app.client.get("/api/bills", params={"state": "ready"}).json()["total"] == 1
    assert app.client.get("/api/bills", params={"q": "shree"}).json()["total"] == 1
    assert app.client.get("/api/bills", params={"q": "nobody"}).json()["total"] == 0


def test_thread_worker_reads_in_the_background(tmp_path):
    from fastapi.testclient import TestClient

    from app.main import create_app
    from core import config
    from store.db import make_engine

    app = create_app(engine=make_engine(tmp_path / "t.db"), reader=MockReader(),
                     backend="mock", data_dir=tmp_path, results_dir=tmp_path / "r",
                     today=config.TEST_TODAY)
    with TestClient(app) as client:
        out = client.post("/api/bills", headers=MANAGER, files=[
            ("files", ("a.png", sample(1), "image/png")),
            ("files", ("b.png", sample(2), "image/png"))]).json()
        deadline = time.time() + 30
        states: set[str] = set()
        while time.time() < deadline:
            states = {client.get(f"/api/bills/{b['bill_id']}").json()["state"]
                      for b in out["bills"]}
            if states <= {"READY", "NEEDS_REVIEW"}:
                break
            time.sleep(0.1)
    assert states <= {"READY", "NEEDS_REVIEW"}


def test_app_uses_unused_imports_quietly():
    assert App and Switch  # imported for the fixture module
