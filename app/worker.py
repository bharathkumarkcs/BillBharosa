"""Reads bills in the background, two at a time (BRD 10.1, 10.5).

- A bill goes UPLOADED -> READING -> READY / NEEDS_REVIEW, or FAILED.
- All results of one reading are saved in one transaction, so a restart in the middle
  leaves no half events; bills left in READING go back to UPLOADED (AT24).
- One bad bill never stops the others.
"""

from __future__ import annotations

import logging
import threading
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from pathlib import Path

from sqlalchemy.engine import Engine
from sqlmodel import or_, select

from core import config
from core.intake import FileNotAllowed
from core.pipeline import read_bill
from app.sample_only import OnlySampleBills
from core.readers.base import ReaderBackend, ReaderError, ReaderUnavailable
from core.schema import BillState, EventType
from store import actions, repo
from store.db import session
from store.models import Bill, BillVersion

log = logging.getLogger("billbharosa.worker")

PATRAM_DOWN = "Patram is not reachable. Check the server and the tunnel."
NO_ANSWER = "Patram did not answer after 3 tries. Try again."
COULD_NOT_READ = "The bill could not be read. Try again."


class Worker:
    """`manual=True` keeps the queue until `run_pending()` is called (used in tests)."""

    def __init__(self, engine: Engine, reader: ReaderBackend, *,
                 settings: config.Settings, pass_mark: float, today: date | None = None,
                 manual: bool = False) -> None:
        self.engine, self.reader, self.settings = engine, reader, settings
        self.pass_mark, self.today, self.manual = pass_mark, today, manual
        self._queue: list[int] = []
        self._lock = threading.Lock()
        self._pool = None if manual else ThreadPoolExecutor(
            max(1, settings.patram.bills_at_once), "reader")

    # ---------------------------------------------------------------- queue

    def submit(self, bill_id: int) -> None:
        if self._pool is None:
            with self._lock:
                self._queue.append(bill_id)
            return
        self._pool.submit(self.process, bill_id)

    def run_pending(self) -> None:
        while True:
            with self._lock:
                if not self._queue:
                    return
                bill_id = self._queue.pop(0)
            self.process(bill_id)

    def recover(self) -> list[int]:
        """On start: READING goes back to UPLOADED, and every UPLOADED bill is queued."""
        with session(self.engine) as s:
            for bill in s.exec(select(Bill).where(Bill.state == BillState.READING.value)):
                bill.state, bill.progress = BillState.UPLOADED.value, None
                s.add(bill)
        with session(self.engine) as s:
            ids = [b.id for b in s.exec(select(Bill).where(
                Bill.state == BillState.UPLOADED.value).order_by(Bill.id))]
        for bill_id in ids:
            self.submit(bill_id)
        return ids

    def shutdown(self) -> None:
        if self._pool is not None:
            self._pool.shutdown(wait=False, cancel_futures=True)

    # ---------------------------------------------------------------- one bill

    def _claim(self, bill_id: int) -> tuple[bytes, BillVersion] | None:
        with session(self.engine) as s:
            bill = s.get(Bill, bill_id)
            if bill is None or bill.state != BillState.UPLOADED.value:
                return None  # already read, or taken by the other thread
            version = repo.current_version(s, bill)
            bill.state, bill.progress = BillState.READING.value, "waiting"
            s.add(bill)
        return Path(version.file_path).read_bytes(), version

    def _progress(self, bill_id: int):  # noqa: ANN202
        def report(step: str) -> None:
            with session(self.engine) as s:
                bill = s.get(Bill, bill_id)
                if bill is not None and bill.state == BillState.READING.value:
                    bill.progress = step
                    s.add(bill)
        return report

    def _is_duplicate(self, bill_id: int):  # noqa: ANN202
        def check(key: tuple[str, str, str] | None, sha: str) -> bool:
            joined = "|".join(key) if key else None
            with session(self.engine) as s:
                same = or_(BillVersion.sha256 == sha, BillVersion.duplicate_key == joined) \
                    if joined else BillVersion.sha256 == sha
                # Only an earlier bill counts: of two copies, the later one is the duplicate.
                found = s.exec(select(BillVersion.id).where(
                    BillVersion.bill_id < bill_id, same)).first()
            return found is not None
        return check

    def process(self, bill_id: int) -> None:
        """Never raises: anything that goes wrong makes the bill FAILED (BRD 10.5)."""
        try:
            self._process(bill_id)
        except Exception:
            log.exception("reading bill %s failed", bill_id)
            self._fail(bill_id, COULD_NOT_READ)

    def _process(self, bill_id: int) -> None:
        claimed = self._claim(bill_id)
        if claimed is None:
            return
        data, version = claimed
        try:
            result = read_bill(data, self.reader, settings=self.settings,
                               pass_mark=self.pass_mark, today=self.today,
                               is_duplicate=self._is_duplicate(bill_id),
                               progress=self._progress(bill_id))
        except OnlySampleBills as exc:
            self._fail(bill_id, str(exc))
            return
        except ReaderUnavailable:
            self._fail(bill_id, PATRAM_DOWN)
            return
        except ReaderError:
            log.warning("Patram did not answer for bill %s", bill_id, exc_info=True)
            self._fail(bill_id, NO_ANSWER)  # details stay in the log, not in the API
            return
        except FileNotAllowed as exc:
            self._fail(bill_id, f"The file cannot be read: {exc}")
            return
        with session(self.engine) as s:
            bill = s.get(Bill, bill_id)
            fresh = s.get(BillVersion, version.id)
            if bill is None or bill.state != BillState.READING.value:
                return
            repo.save_reading(s, bill, fresh, result)
            actions.mark_late_duplicates(s, bill, fresh)

    def _fail(self, bill_id: int, message: str) -> None:
        with session(self.engine) as s:
            bill = s.get(Bill, bill_id)
            if bill is None or bill.state not in (BillState.READING.value,
                                                  BillState.UPLOADED.value):
                return
            bill.state, bill.progress, bill.last_error = BillState.FAILED.value, None, message
            s.add(bill)
            repo.add_event(s, EventType.READ_FAILED, repo.SYSTEM, bill=bill, new=message)
