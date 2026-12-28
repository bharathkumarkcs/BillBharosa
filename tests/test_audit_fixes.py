"""Tests for the gaps found by the BRD completeness audit (D-072 .. D-076).

Numbers from the mock reader only test the code; they are not results.
"""

from __future__ import annotations

import io
import os
from datetime import datetime, timezone

from PIL import Image
from sqlmodel import select

from app import export
from check import main as check_main
from core import config
from core.intake import PHOTO_MESSAGE
from core.readers.mock import MockReader
from core.schema import ITEM_KEYS, BillState, ReadName
from store.db import session
from store.models import Bill
from core import pipeline
from tests.test_p3_api import (  # noqa: F401  (make is a fixture)
    EXEC,
    answer,
    make,
    sample,
)

# ------------------------------------------------------------------ export (BRD 9.4)


def test_export_item_columns_use_the_schema_item_keys():
    keys = [key for _, key in export.ITEM_COLUMNS]
    assert set(keys) <= set(ITEM_KEYS)
    assert keys[-3:] == ["cgst_amount", "sgst_amount", "igst_amount"]


def test_export_item_tax_amounts_reach_the_items_sheet(make):
    printed = answer()
    for item in printed["line_items"]:
        item.update(cgst_amount="10.00", sgst_amount="10.00", igst_amount=None)
    app = make(MockReader(answer=printed))
    app.one()
    with session(app.engine) as s:  # approval itself is tested in test_p3_more
        for bill in s.exec(select(Bill)).all():
            bill.state = BillState.APPROVED.value
            s.add(bill)
    with session(app.engine) as s:
        _, items = export.tables(s)
    assert items[0][-3:] == ["CGST", "SGST", "IGST"]
    assert len(items) > 1
    assert all(row[-3] == "10.00" and row[-2] == "10.00" for row in items[1:])


def test_approved_at_is_written_in_indian_time():
    moment = datetime(2026, 12, 1, 6, 0, tzinfo=timezone.utc)
    assert export.india_time(moment) == "2026-12-01T11:30:00+05:30"
    assert export.india_time(moment.replace(tzinfo=None)) == "2026-12-01T11:30:00+05:30"
    assert export.india_time(None) is None


# ------------------------------------------------------------------ .env (BRD 10.6)


def test_env_file_is_read_and_real_variables_win(tmp_path, monkeypatch):
    env = tmp_path / ".env"
    env.write_text("# comment\n\nREADER_BACKEND=vllm_http\nexport APP_PORT='9090'\n"
                   'PATRAM_MODEL="patram-x"\nbroken line\n=nokey\n', "utf-8")
    assert config.read_env_file(env) == {"READER_BACKEND": "vllm_http", "APP_PORT": "9090",
                                         "PATRAM_MODEL": "patram-x"}
    monkeypatch.setenv("READER_BACKEND", "mock")
    for key in ("APP_PORT", "PATRAM_MODEL"):
        monkeypatch.setenv(key, "x")  # registers the old value, so it is put back
        monkeypatch.delenv(key)
    added = config.use_env_file(env)
    assert set(added) == {"APP_PORT", "PATRAM_MODEL"}
    assert os.environ["READER_BACKEND"] == "mock"  # the real variable wins
    assert config.load_env().app_port == 9090


def test_missing_env_file_changes_nothing(tmp_path):
    assert config.read_env_file(tmp_path / "none") == {}
    assert config.use_env_file(tmp_path / "none") == ()


# ------------------------------------------------------------------ AT20 page actions


def test_at20_letter_page_offers_only_reject(make):
    letter = answer()
    letter["document_type"] = "other"
    letter["totals"] = {**letter["totals"], "grand_total": None}  # a letter has no total (D-088)
    app = make(MockReader(answer=letter))
    bill = app.one()
    assert bill["lock_message"] == "This page is not a bill. Reject it."
    page = app.client.get(f"/bills/{bill['bill_id']}").text
    assert 'id="reject-form"' in page
    assert 'id="send-back"' not in page and 'id="approve"' not in page


def test_reject_and_send_back_show_only_where_they_work(make):
    app = make()
    ready = app.one()
    assert ready["state"] == "READY"
    page = app.client.get(f"/bills/{ready['bill_id']}").text
    assert 'id="approve"' in page
    assert 'id="reject-form"' not in page and 'id="send-back"' not in page
    app.post(f"/api/bills/{ready['bill_id']}/approve")
    done = app.client.get(f"/bills/{ready['bill_id']}").text
    assert 'id="reject-form"' not in done and 'id="send-back"' not in done


# ------------------------------------------------------------------ Q01 photo quality


def _small_png() -> bytes:
    page = Image.open(io.BytesIO(sample())).convert("RGB").resize((300, 420))
    buf = io.BytesIO()
    page.save(buf, format="PNG")
    return buf.getvalue()


def test_q01_photo_message_is_shown_and_label_is_unchanged(make, monkeypatch):
    # The message alone never changes a label (BRD Q01). The D-099 blur rule is switched off here.
    monkeypatch.setattr(pipeline, "blur_pass_mark", lambda mark, _sharp, _settings: mark)
    app = make(MockReader(answer=answer()))
    clear = app.one()
    small = app.one(_small_png())
    assert clear["photo_quality"] is None and small["photo_quality"] == PHOTO_MESSAGE
    assert [v["status"] for v in small["values"]] == [v["status"] for v in clear["values"]]
    assert PHOTO_MESSAGE in app.client.get(f"/bills/{small['bill_id']}").text


def test_q01_blur_rule_only_makes_labels_stricter(make):
    # D-099 (a disclosed step past Q01): a blurred page needs 10 more points, never fewer.
    app = make(MockReader(answer=answer()))
    clear = app.one()
    small = app.one(_small_png())
    pairs = list(zip([v["status"] for v in clear["values"]], [v["status"] for v in small["values"]]))
    assert all(after == before or before == "accept" for before, after in pairs)
    assert all(after != "accept" or before == "accept" for before, after in pairs)


def test_q01_check_command_prints_the_photo_message(tmp_path, capsys):
    path = tmp_path / "small.png"
    path.write_bytes(_small_png())
    assert check_main([str(path), "--backend", "mock"]) == 0
    assert PHOTO_MESSAGE in capsys.readouterr().out


# ------------------------------------------------------------------ D02 duplicate race


def test_d02_copies_read_at_the_same_time_still_flag_the_later_one(make):
    app = make(MockReader(answer=answer()))  # two different files, the same bill
    out = app.upload(("a.png", sample(1)), ("b.png", sample(2)), run=False)
    first, second = (b["bill_id"] for b in out["bills"])
    app.worker._queue.reverse()  # the later copy is saved first, as in a race
    app.worker.run_pending()
    assert app.bill(first)["flags"] == []
    later = app.bill(second)
    assert [f["flag"] for f in later["flags"]] == ["DUPLICATE_BILL"]
    assert later["state"] == "NEEDS_REVIEW"
    labelled = [e for e in app.events(event_type="BILL_LABELLED")
                if e.get("reason") == "DUPLICATE_BILL"]
    assert len(labelled) == 1


def test_d02_recheck_does_not_flag_twice(make):
    app = make()
    app.one()
    again = app.one()
    assert [f["flag"] for f in again["flags"]] == ["DUPLICATE_BILL"]


# ------------------------------------------------------------------ run_info model version


def test_run_info_records_the_patram_revision(monkeypatch):
    from datetime import date

    from evaluation.output import run_info
    monkeypatch.setenv("PATRAM_REVISION", "abc123")
    info = run_info("r", {}, 75, date(2026, 12, 31), {}, "mock", ())
    assert info["model"]["revision"] == "abc123"
    monkeypatch.delenv("PATRAM_REVISION")
    assert run_info("r", {}, 75, date(2026, 12, 31), {}, "mock", ())["model"][
        "revision"] == "not given"
