"""P3 acceptance tests AT01-AT17 and AT21-AT26, all through the API with the mock reader.

Numbers from the mock reader only test the code; they are not results.
"""

from __future__ import annotations

import copy
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.exc import DatabaseError

from app.main import create_app
from core import config
from core.readers.base import ReaderUnavailable
from core.readers.mock import MockReader, load_sample_answers
from core.schema import ReadName
from store.db import make_engine

SAMPLES = Path(__file__).resolve().parents[1] / "samples"
EXEC = {"X-Person": "Asha", "X-Role": "executive"}
MANAGER = {"X-Person": "Ravi", "X-Role": "manager"}
NOTE = "Checked with the image, it is correct"


def sample(n: int = 1) -> bytes:
    return (SAMPLES / f"bill_0{n}.png").read_bytes()


def answer(n: int = 1) -> dict:
    return copy.deepcopy(load_sample_answers()[f"bill_0{n}"])


class App:
    """A test app on its own database, with the worker run by hand."""

    def __init__(self, tmp: Path, reader=None, engine=None) -> None:  # noqa: ANN001
        self.engine = engine or make_engine(tmp / "test.db")
        self.app = create_app(engine=self.engine, reader=reader or MockReader(),
                              backend="mock", data_dir=tmp, results_dir=tmp / "results",
                              today=config.TEST_TODAY, manual_worker=True)
        self.client = TestClient(self.app)
        self.client.__enter__()

    @property
    def worker(self):  # noqa: ANN201
        return self.app.state.ctx.worker

    def upload(self, *files: tuple[str, bytes], run: bool = True) -> dict:
        r = self.client.post("/api/bills", headers=EXEC,
                             files=[("files", (n, d, "application/octet-stream"))
                                    for n, d in files])
        assert r.status_code == 200, r.text
        if run:
            self.worker.run_pending()
        return r.json()

    def one(self, data: bytes | None = None) -> dict:
        bill_id = self.upload(("bill.png", data or sample()))["bills"][0]["bill_id"]
        return self.bill(bill_id)

    def bill(self, bill_id: str) -> dict:
        return self.client.get(f"/api/bills/{bill_id}").json()

    def post(self, path: str, body: dict | None = None, headers: dict | None = None):  # noqa: ANN201
        return self.client.post(path, json=body or {}, headers=headers or EXEC)

    def events(self, **filters) -> list[dict]:  # noqa: ANN003
        return self.client.get("/api/history", params=filters).json()["events"]

    def close(self) -> None:
        self.client.__exit__(None, None, None)


@pytest.fixture
def make(tmp_path):  # noqa: ANN001, ANN201
    apps: list[App] = []

    def build(reader=None, engine=None) -> App:  # noqa: ANN001
        app = App(tmp_path, reader, engine)
        apps.append(app)
        return app

    yield build
    for app in apps:
        app.close()


def value_of(bill: dict, field: str) -> dict:
    return next(v for v in bill["values"] if v["field"] == field and v["item_no"] is None)


def review_bill(make) -> tuple[App, dict]:  # noqa: ANN001
    """One needed value in Review: read 1 sees bill number 734, the others 733."""
    wrong = answer()
    wrong["invoice_number"] = "734"
    app = make(MockReader(per_read={ReadName.READ1: wrong}))
    return app, app.one()


def no_total_bill(make) -> tuple[App, dict]:  # noqa: ANN001
    """No read finds the grand total, so it is open and the maths must decide."""
    gone = answer()
    gone["totals"]["grand_total"] = None
    reader = MockReader(per_read={r: gone for r in (ReadName.READ1, ReadName.READ2,
                                                    ReadName.ZOOM_TOTALS)})
    app = make(reader)
    return app, app.one()


# ---------------------------------------------------------------- AT01 - AT04

def test_at01_twelve_bills_move_from_uploaded_through_reading(make):
    seen_reading: list[bool] = []

    class Spy(MockReader):
        def ask(self, image, prompt, max_tokens):  # noqa: ANN001
            with app.engine.connect() as conn:
                n = conn.execute(text("SELECT count(*) FROM bills WHERE state='READING'"))
                seen_reading.append(n.scalar() == 1)
            return super().ask(image, prompt, max_tokens)

    app = make(Spy())
    files = [(f"bill_{i}.png", sample(i % 5 + 1)) for i in range(12)]
    out = app.upload(*files, run=False)
    assert [b["state"] for b in out["bills"]] == ["UPLOADED"] * 12
    app.worker.run_pending()
    listed = app.client.get("/api/bills").json()
    assert listed["total"] == 12
    assert {b["state"] for b in listed["bills"]} <= {"READY", "NEEDS_REVIEW"}
    assert seen_reading and all(seen_reading)


def test_at02_program_renamed_to_jpg_is_refused_and_good_bills_continue(make):
    app = make()
    out = app.upload(("a.png", sample(1)), ("virus.jpg", b"MZ\x90\x00program"),
                     ("b.png", sample(2)))
    assert [r["error"]["code"] for r in out["refused"]] == ["FILE_NOT_ALLOWED"]
    assert len(out["bills"]) == 2
    states = {app.bill(b["bill_id"])["state"] for b in out["bills"]}
    assert states <= {"READY", "NEEDS_REVIEW"}


def test_only_bad_files_gives_400_file_not_allowed(make):
    r = make().client.post("/api/bills", headers=EXEC,
                           files=[("files", ("x.jpg", b"not an image", "image/jpeg"))])
    assert r.status_code == 400 and r.json()["error"]["code"] == "FILE_NOT_ALLOWED"


def test_at03_bill_with_every_needed_value_accepted_is_ready_and_open(make):
    bill = make().one()
    assert bill["state"] == "READY" and bill["approve_locked"] is False
    assert bill["values_left"] == 0 and bill["lock_message"] is None


def test_at04_approve_all_ready_approves_only_ready_bills_one_event_each(make):
    wrong = answer()
    wrong["invoice_number"] = "734"
    app = make(MockReader(per_read={ReadName.READ1: wrong}))
    review = app.one()["bill_id"]
    app.app.state.ctx.worker.reader = MockReader()
    ready = [app.one(sample(n))["bill_id"] for n in (2, 3)]
    out = app.post("/api/bills/approve-ready", {"bill_ids": [*ready, review]}).json()
    assert out["approved"] == ready
    assert out["skipped"] == [{"bill_id": review, "reason": "Bill is NEEDS_REVIEW, not READY"}]
    assert app.bill(review)["state"] == "NEEDS_REVIEW"
    assert len(app.events(event_type="BILL_APPROVED")) == 2


# ---------------------------------------------------------------- AT05 - AT08

def test_at05_one_value_in_review_locks_approve_with_the_count(make):
    _, bill = review_bill(make)
    assert bill["state"] == "NEEDS_REVIEW" and bill["approve_locked"]
    assert bill["lock_message"] == "Settle 1 more value to approve"


def test_at06_approve_api_on_locked_bill_gives_409_and_state_stays(make):
    app, bill = review_bill(make)
    r = app.post(f"/api/bills/{bill['bill_id']}/approve")
    assert r.status_code == 409
    assert r.json() == {"error": {"code": "LOCKED",
                                  "message": "Settle 1 more value to approve"}}
    assert app.bill(bill["bill_id"])["state"] == "NEEDS_REVIEW"


def test_at07_value_is_correct_without_note_is_refused(make):
    app, bill = review_bill(make)
    v = value_of(bill, "invoice_number")
    for body in ({}, {"note": "ok"}):
        r = app.post(f"/api/bills/{bill['bill_id']}/values/{v['value_id']}/confirm", body)
        assert r.status_code == 422 and r.json()["error"]["code"] == "NOTE_NEEDED"


def test_at08_value_is_correct_with_note_confirms_and_opens_approve(make):
    app, bill = review_bill(make)
    v = value_of(bill, "invoice_number")
    r = app.post(f"/api/bills/{bill['bill_id']}/values/{v['value_id']}/confirm",
                 {"note": NOTE})
    after = r.json()["bill"]
    assert value_of(after, "invoice_number")["human_status"] == "CONFIRMED"
    assert after["approve_locked"] is False
    event = app.events(event_type="VALUE_CONFIRMED")[0]
    assert (event["person"], event["role"], event["note"]) == ("Asha", "executive", NOTE)
    assert app.post(f"/api/bills/{bill['bill_id']}/approve").status_code == 200


# ---------------------------------------------------------------- AT09 - AT12

def _correct(app: App, bill: dict, field: str, **body):  # noqa: ANN003, ANN202
    v = value_of(bill, field)
    return app.post(f"/api/bills/{bill['bill_id']}/values/{v['value_id']}/correct", body)


def test_at09_right_grand_total_reruns_checks_m05_passes_and_opens(make):
    app, bill = no_total_bill(make)
    assert bill["approve_locked"]
    out = _correct(app, bill, "totals.grand_total", new_value="2,20,337.00",
                   reason="missing on the reading").json()
    assert out["saved"] and out["warning"] is None
    total = value_of(out["bill"], "totals.grand_total")
    assert (total["human_status"], total["final_value"]) == ("CORRECTED", "220337.00")
    m05 = [c for c in out["bill"]["checks"] if c["rule_id"] == "M05"]
    assert m05 and m05[0]["result"] == "pass"
    assert out["bill"]["approve_locked"] is False


def test_at10_wrong_grand_total_warns_with_the_maths_and_stays_open(make):
    app, bill = no_total_bill(make)
    out = _correct(app, bill, "totals.grand_total", new_value="999.00",
                   reason="read wrong").json()
    assert out["saved"] is False
    assert "M05" in out["warning"] and out["expected_by_maths"] == "220337.00"
    assert value_of(out["bill"], "totals.grand_total")["human_status"] == "NONE"
    assert out["bill"]["approve_locked"]


def test_at11_keeping_the_wrong_number_with_a_note_corrects_and_opens(make):
    app, bill = no_total_bill(make)
    no_note = _correct(app, bill, "totals.grand_total", new_value="999.00",
                       reason="read wrong", keep=True)
    assert no_note.json()["error"]["code"] == "NOTE_NEEDED"
    note = "The bill itself has this mistake"
    out = _correct(app, bill, "totals.grand_total", new_value="999.00",
                   reason="read wrong", keep=True, note=note).json()
    assert out["saved"] and out["bill"]["approve_locked"] is False
    assert value_of(out["bill"], "totals.grand_total")["human_status"] == "CORRECTED"
    assert app.events(event_type="VALUE_CORRECTED")[0]["note"] == note


def test_at12_cant_read_keeps_approve_locked_only_reject_or_send_back(make):
    app, bill = no_total_bill(make)
    v = value_of(bill, "totals.grand_total")
    out = app.post(f"/api/bills/{bill['bill_id']}/values/{v['value_id']}/unreadable",
                   {"note": "Torn at the bottom"}).json()["bill"]
    assert out["approve_locked"]
    assert out["lock_message"] == ("A needed value cannot be read. Reject the bill or send "
                                   "it back.")
    assert app.post(f"/api/bills/{bill['bill_id']}/approve").json()["error"]["code"] == \
        "LOCKED"


# ---------------------------------------------------------------- AT13 - AT17

def _send_back(make):  # noqa: ANN001, ANN202
    app, bill = no_total_bill(make)
    v = value_of(bill, "totals.grand_total")
    app.post(f"/api/bills/{bill['bill_id']}/values/{v['value_id']}/unreadable",
             {"note": "Torn at the bottom"})
    r = app.post(f"/api/bills/{bill['bill_id']}/send-back", {"reason": "cannot be read"})
    return app, bill, r


def test_at13_send_back_names_the_values_that_could_not_be_read(make):
    app, bill, r = _send_back(make)
    assert r.status_code == 200
    assert r.json()["message"] == ("Please send a clear copy of bill 733 dated 2025-04-05. "
                                   "We could not read: grand total.")
    assert r.json()["bill"]["state"] == "SENT_BACK"


def test_at14_clear_copy_starts_version_2_and_version_1_stays_in_history(make):
    app, bill, _ = _send_back(make)
    app.app.state.ctx.worker.reader = MockReader()
    r = app.client.post(f"/api/bills/{bill['bill_id']}/new-copy", headers=EXEC,
                        files={"file": ("clear.png", sample(), "image/png")})
    assert r.status_code == 200
    assert (r.json()["state"], r.json()["version"]) == ("UPLOADED", 2)
    events = app.events(bill_id=bill["bill_id"])
    assert {e["bill_version"] for e in events} == {1, 2}
    app.worker.run_pending()
    assert app.bill(bill["bill_id"])["state"] in ("READY", "NEEDS_REVIEW")


def test_at15_reject_needs_a_reason(make):
    app, bill = review_bill(make)
    first = app.post(f"/api/bills/{bill['bill_id']}/reject", {})
    assert first.status_code == 422 and first.json()["error"]["code"] == "NOTE_NEEDED"
    other = app.post(f"/api/bills/{bill['bill_id']}/reject", {"reason": "other"})
    assert other.json()["error"]["code"] == "NOTE_NEEDED"
    ok = app.post(f"/api/bills/{bill['bill_id']}/reject", {"reason": "not our purchase"})
    assert ok.status_code == 200 and ok.json()["state"] == "REJECTED"


def test_at16_correcting_an_accepted_value_is_a_silent_error_found(make):
    app = make()
    bill = app.one()
    before = app.client.get("/api/history").json()["counters"]["silent_errors_found"]
    out = _correct(app, bill, "supplier.name", new_value="Shree Solutions Pvt Ltd",
                   reason="read wrong").json()
    assert out["saved"]
    counters = app.client.get("/api/history").json()["counters"]
    assert counters["silent_errors_found"] == before + 1
    event = app.events(event_type="SILENT_ERROR_FOUND")[0]
    assert (event["old_value"], event["new_value"]) == ("Shree Solutions",
                                                        "Shree Solutions Pvt Ltd")
    assert app.events(event_type="VALUE_CORRECTED") == []  # one action, one event


def test_at17_same_bill_uploaded_again_is_flagged_duplicate(make):
    app = make()
    first = app.one()
    second = app.one()
    assert first["flags"] == []
    assert [f["flag"] for f in second["flags"]] == ["DUPLICATE_BILL"]
    assert second["state"] == "NEEDS_REVIEW"


# ---------------------------------------------------------------- AT21 - AT26

def test_at21_extra_key_is_dropped_s03_recorded_labels_unchanged(make):
    plain = make().one()
    extra = answer()
    extra["needs_review"] = False
    bill = make(MockReader(per_read={ReadName.READ1: extra})).one()
    s03 = [c for c in bill["checks"] if c["rule_id"] == "S03"]
    assert s03 and s03[0]["result"] == "fail"
    assert [v["status"] for v in bill["values"]] == [v["status"] for v in plain["values"]]


def test_at22_broken_json_twice_does_not_crash_and_needs_review(make):
    bill = make(MockReader(script={ReadName.READ1: ["{broken", "still { not json"]})).one()
    assert bill["state"] == "NEEDS_REVIEW"


class Switch(MockReader):
    """A Patram connection that can be stopped and started."""

    down = False

    def ask(self, image, prompt, max_tokens):  # noqa: ANN001
        if self.down:
            raise ReaderUnavailable("tunnel is down")
        return super().ask(image, prompt, max_tokens)

    def is_reachable(self) -> bool:
        return not self.down


def test_at23_patram_down_fails_the_bill_banner_shows_and_try_again_works(make):
    reader = Switch()
    reader.down = True
    app = make(reader)
    bill = app.one()
    assert bill["state"] == "FAILED"
    health = app.client.get("/api/health").json()
    assert health["patram_reachable"] is False
    assert health["message"] == "Patram is not reachable. Check the server and the tunnel."
    reader.down = False
    assert app.post(f"/api/bills/{bill['bill_id']}/retry").json()["state"] == "UPLOADED"
    app.worker.run_pending()
    assert app.bill(bill["bill_id"])["state"] == "READY"
    assert len(app.events(event_type="READ_FAILED")) == 1


def test_at24_restart_while_reading_reads_again_without_double_events(make, tmp_path):
    first = make()
    bill_id = first.upload(("bill.png", sample()), run=False)["bills"][0]["bill_id"]
    with first.engine.begin() as conn:  # the app stopped in the middle of reading
        conn.execute(text("UPDATE bills SET state='READING', progress='read 2'"))
    first.close()
    second = make(engine=first.engine)  # starting again runs the recovery
    assert second.bill(bill_id)["state"] == "UPLOADED"
    second.worker.run_pending()
    assert second.bill(bill_id)["state"] == "READY"
    types = [e["event_type"] for e in second.events(bill_id=bill_id)]
    assert types.count("READ_DONE") == 1 and types.count("BILL_LABELLED") == 1


def test_at25_reopen_by_manager_keeps_events_executive_gets_403(make):
    app = make()
    bill = app.one()
    app.post(f"/api/bills/{bill['bill_id']}/approve")
    before = len(app.events(bill_id=bill["bill_id"]))
    executive = app.post(f"/api/bills/{bill['bill_id']}/reopen", {"note": "Wrong amount"})
    assert executive.status_code == 403
    assert executive.json()["error"]["code"] == "MANAGER_ONLY"
    manager = app.post(f"/api/bills/{bill['bill_id']}/reopen", {"note": "Wrong amount"},
                       MANAGER)
    assert manager.status_code == 200 and manager.json()["state"] == "NEEDS_REVIEW"
    assert len(app.events(bill_id=bill["bill_id"])) == before + 1


def test_at26_database_refuses_to_change_or_delete_events(make):
    app = make()
    app.one()
    for sql in ("UPDATE events SET person='x'", "DELETE FROM events"):
        with pytest.raises(DatabaseError, match="events can only be added"):
            with app.engine.begin() as conn:
                conn.execute(text(sql))
    with pytest.raises(DatabaseError, match="never change"):
        with app.engine.begin() as conn:
            conn.execute(text("UPDATE field_values SET label='ACCEPT', system_value='0'"))
