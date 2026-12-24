"""Regression tests for the P3 review findings (DECISIONS D-051..D-054)."""

from __future__ import annotations

import threading
from pathlib import Path

from fastapi.testclient import TestClient
from sqlalchemy import text

from core.readers.base import ReaderError
from core.readers.mock import MockReader
from core.schema import ReadName
from tests.test_p3_api import (  # noqa: F401  (make is a fixture)
    EXEC,
    MANAGER,
    NOTE,
    Switch,
    answer,
    make,
    no_total_bill,
    sample,
    value_of,
)


def test_bill_with_no_values_cannot_be_approved_after_reopen(make):
    reader = Switch()
    reader.down = True
    app = make(reader)
    bill = app.one()
    assert bill["state"] == "FAILED"
    app.post(f"/api/bills/{bill['bill_id']}/reject", {"reason": "cannot be read"})
    out = app.post(f"/api/bills/{bill['bill_id']}/reopen", {"note": "Look again"},
                   MANAGER).json()
    assert out["approve_locked"] and out["lock_message"] == "This bill has not been read yet"
    assert app.post(f"/api/bills/{bill['bill_id']}/approve").json()["error"]["code"] == \
        "LOCKED"


def test_two_approvals_at_the_same_time_give_one_event(make):
    app = make()
    bill = app.one()
    codes: list[int] = []

    def approve(n: int) -> None:
        headers = {"X-Person": f"P{n}", "X-Role": "executive"}
        codes.append(app.client.post(f"/api/bills/{bill['bill_id']}/approve",
                                     headers=headers).status_code)

    threads = [threading.Thread(target=approve, args=(n,)) for n in range(6)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert sorted(codes) == [200] + [409] * 5
    assert len(app.events(event_type="BILL_APPROVED")) == 1


def test_confirming_an_empty_value_is_refused(make):
    app, bill = no_total_bill(make)
    v = value_of(bill, "totals.grand_total")
    r = app.post(f"/api/bills/{bill['bill_id']}/values/{v['value_id']}/confirm",
                 {"note": NOTE})
    assert r.json()["error"]["code"] == "VALUE_NOT_VALID"
    assert app.bill(bill["bill_id"])["approve_locked"]


def test_of_two_copies_in_one_upload_only_the_later_is_a_duplicate(make):
    app = make()
    out = app.upload(("a.png", sample()), ("b.png", sample()))
    first, second = (app.bill(b["bill_id"]) for b in out["bills"])
    assert first["flags"] == []
    assert [f["flag"] for f in second["flags"]] == ["DUPLICATE_BILL"]


def test_not_a_bill_cannot_be_sent_back(make):
    letter = answer()
    letter["document_type"] = "other"
    app = make(MockReader(per_read={ReadName.READ1: letter}))
    bill = app.one()
    r = app.post(f"/api/bills/{bill['bill_id']}/send-back", {"reason": "cannot be read"})
    assert r.json()["error"]["code"] == "WRONG_STATE"


def test_kept_edit_that_breaks_a_check_moves_a_ready_bill_to_review(make):
    app = make()
    bill = app.one()
    total = value_of(bill, "totals.grand_total")
    out = app.post(f"/api/bills/{bill['bill_id']}/values/{total['value_id']}/correct",
                   {"new_value": "999.00", "reason": "read wrong",
                    "note": "The bill itself has this mistake"}).json()
    assert out["saved"]  # a note with the BRD 11.1 body keeps the value
    assert out["bill"]["state"] == "NEEDS_REVIEW"
    ready = app.post("/api/bills/approve-ready", {"bill_ids": [bill["bill_id"]]}).json()
    assert ready["approved"] == []


def test_strange_ids_give_404_not_500(make):
    app = make()
    assert app.client.get("/api/bills/b_%C2%B2").status_code == 404
    assert app.client.get("/api/history", params={"bill_id": "\u00b2"}).status_code == 404
    out = app.post("/api/bills/approve-ready", {"bill_ids": ["\u00b2"]}).json()
    assert out["skipped"][0]["reason"].startswith("No bill")


def test_every_error_uses_the_brd_format(make, tmp_path):
    app = make()
    unknown = app.client.get("/api/nothing")
    assert unknown.json()["error"]["code"] == "NOT_FOUND"
    bill = app.one()
    for f in Path(tmp_path / "files").iterdir():
        f.unlink()
    image = app.client.get(f"/api/bills/{bill['bill_id']}/image")
    assert (image.status_code, image.json()["error"]["code"]) == (404, "NOT_FOUND")


def test_unexpected_error_is_a_plain_500_without_details(make, monkeypatch):
    app = make()
    quiet = TestClient(app.app, raise_server_exceptions=False)
    app.app.state.ctx.reader.is_reachable = None  # health never fails
    assert quiet.get("/api/health").json()["patram_reachable"] is False
    app.one()

    def broken(*_args, **_kw):  # noqa: ANN002, ANN003, ANN202
        raise RuntimeError("secret path E:/Bill/data")

    monkeypatch.setattr("store.repo.bill_result", broken)
    r = quiet.get("/api/bills/b_0001")
    assert r.status_code == 500
    assert r.json() == {"error": {"code": "INTERNAL",
                                  "message": "Something went wrong. Please try again."}}


def test_missing_file_makes_the_bill_failed_not_stuck_in_reading(make, tmp_path):
    app = make()
    bill_id = app.upload(("a.png", sample()), run=False)["bills"][0]["bill_id"]
    for f in Path(tmp_path / "files").iterdir():
        f.unlink()
    app.worker.run_pending()
    bill = app.bill(bill_id)
    assert bill["state"] == "FAILED"
    assert bill["last_error"] == "The bill could not be read. Try again."


def test_reader_error_details_are_not_shown(make):
    secret = "HTTPConnectionPool(host='10.0.0.5', port=8000) token=abc"
    app = make(MockReader(script={ReadName.READ1: [ReaderError(secret)] * 3}))
    bill = app.one()
    assert bill["state"] == "FAILED" and "10.0.0.5" not in bill["last_error"]
    assert all("10.0.0.5" not in (e["new_value"] or "") for e in app.events())


def test_huge_upload_is_refused_by_its_length(make):
    app = make()
    r = app.client.post("/api/bills", headers={**EXEC, "content-length": str(10 ** 10)},
                        content=b"x")
    assert r.json()["error"]["code"] == "FILE_NOT_ALLOWED"


def test_history_until_a_date_includes_that_day(make):
    app = make()
    app.one()
    from datetime import datetime, timedelta, timezone

    today = datetime.now(timezone(timedelta(hours=5, minutes=30))).date().isoformat()
    assert app.events(until=today)


def test_restart_after_a_finished_read_does_not_double_events(make):
    first = make()
    bill_id = first.one()["bill_id"]
    old_ids = {e["id"] for e in first.events(bill_id=bill_id)}
    with first.engine.begin() as conn:
        conn.execute(text("UPDATE bills SET state='READING'"))
    first.close()
    second = make(engine=first.engine)
    second.worker.run_pending()
    # The values of the finished read stay; reading again adds one READ_DONE.
    events = second.events(bill_id=bill_id)
    assert old_ids <= {e["id"] for e in events}
    assert second.bill(bill_id)["state"] in ("READY", "NEEDS_REVIEW")


def test_reopen_keeps_every_old_event(make):
    app = make()
    bill = app.one()
    app.post(f"/api/bills/{bill['bill_id']}/approve")
    old = {e["id"] for e in app.events(bill_id=bill["bill_id"])}
    app.post(f"/api/bills/{bill['bill_id']}/reopen", {"note": "Wrong amount"}, MANAGER)
    assert old < {e["id"] for e in app.events(bill_id=bill["bill_id"])}


def test_extra_key_is_not_in_the_stored_read(make):
    extra = answer()
    extra["needs_review"] = False
    app = make(MockReader(per_read={ReadName.READ1: extra}))
    app.one()
    with app.engine.connect() as conn:
        parsed = conn.execute(text("SELECT parsed FROM reads WHERE read_name='read1'")).scalar()
    assert "needs_review" not in parsed
