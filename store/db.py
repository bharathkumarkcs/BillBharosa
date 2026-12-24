"""The SQLite database. The event log only grows: triggers refuse UPDATE and DELETE.

`system_value` and `label` never change after the checks finish (BRD 9.3).
"""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

from sqlalchemy import event as sa_event
from sqlalchemy import text
from sqlalchemy.engine import Engine
from sqlmodel import Session, SQLModel, create_engine

from store import models  # noqa: F401  (registers the tables)

TRIGGERS = (
    """CREATE TRIGGER IF NOT EXISTS events_no_update BEFORE UPDATE ON events
       BEGIN SELECT RAISE(ABORT, 'events can only be added'); END""",
    """CREATE TRIGGER IF NOT EXISTS events_no_delete BEFORE DELETE ON events
       BEGIN SELECT RAISE(ABORT, 'events can only be added'); END""",
    """CREATE TRIGGER IF NOT EXISTS field_values_keep_system BEFORE UPDATE ON field_values
       WHEN OLD.system_value IS NOT NEW.system_value OR OLD.label IS NOT NEW.label
            OR OLD.points IS NOT NEW.points
       BEGIN SELECT RAISE(ABORT, 'system_value and label never change'); END""",
)


def make_engine(db_path: Path | str) -> Engine:
    url = "sqlite://" if str(db_path) == ":memory:" else f"sqlite:///{Path(db_path)}"
    kwargs: dict = {"connect_args": {"check_same_thread": False, "timeout": 30}}
    if str(db_path) == ":memory:":
        from sqlalchemy.pool import StaticPool

        kwargs["poolclass"] = StaticPool
    engine = create_engine(url, **kwargs)

    @sa_event.listens_for(engine, "connect")
    def _pragmas(dbapi_conn, _record) -> None:  # noqa: ANN001
        cur = dbapi_conn.cursor()
        cur.execute("PRAGMA foreign_keys=ON")
        cur.execute("PRAGMA journal_mode=WAL")
        cur.close()
        dbapi_conn.isolation_level = None  # SQLAlchemy sends BEGIN itself, below

    @sa_event.listens_for(engine, "begin")
    def _begin(conn) -> None:  # noqa: ANN001
        # Every transaction takes the write lock first, so a state check and its write
        # cannot interleave with another request's (two approvals of one bill).
        conn.exec_driver_sql("BEGIN IMMEDIATE")

    SQLModel.metadata.create_all(engine)
    with engine.begin() as conn:
        for trigger in TRIGGERS:
            conn.execute(text(trigger))
    return engine


@contextmanager
def session(engine: Engine) -> Iterator[Session]:
    """One transaction: everything inside is saved together, or nothing is."""
    with Session(engine, expire_on_commit=False) as s:
        try:
            yield s
            s.commit()
        except BaseException:
            s.rollback()
            raise
