"""SQLite tables (BRD 9.1). Times are stored in UTC (BRD 9.3, rule 6)."""

from __future__ import annotations

from datetime import UTC, datetime

from sqlmodel import Field, SQLModel


def utcnow() -> datetime:
    return datetime.now(UTC)


class User(SQLModel, table=True):
    __tablename__ = "users"
    id: int | None = Field(default=None, primary_key=True)
    name: str = Field(index=True)
    role: str
    created_at: datetime = Field(default_factory=utcnow)


class Bill(SQLModel, table=True):
    __tablename__ = "bills"
    id: int | None = Field(default=None, primary_key=True)
    state: str = Field(index=True)
    document_type: str | None = None
    current_version: int = 1
    file_name: str
    uploaded_by: str
    uploaded_at: datetime = Field(default_factory=utcnow)
    decided_by: str | None = None
    decided_at: datetime | None = None
    decision_reason: str | None = None
    decision_note: str | None = None
    flags: str = "[]"  # JSON list of {flag, settled, detail, settled_by, note}
    progress: str | None = None  # waiting, read 1, read 2, zoom read, checking
    last_error: str | None = None


class BillVersion(SQLModel, table=True):
    __tablename__ = "bill_versions"
    id: int | None = Field(default=None, primary_key=True)
    bill_id: int = Field(foreign_key="bills.id", index=True)
    version: int
    file_path: str
    sha256: str = Field(index=True)
    pages: int = 0
    width: int = 0
    height: int = 0
    photo_quality: str | None = None
    duplicate_key: str | None = Field(default=None, index=True)
    supply_type: str | None = None
    no_items: bool = False
    always_review: bool = False
    pass_mark: float | None = None
    created_at: datetime = Field(default_factory=utcnow)


class Read(SQLModel, table=True):
    __tablename__ = "reads"
    id: int | None = Field(default=None, primary_key=True)
    bill_version_id: int = Field(foreign_key="bill_versions.id", index=True)
    read_name: str
    prompt_version: str
    model_name: str
    raw_text: str
    parsed: str | None = None  # JSON
    min_prob: float | None = None
    seconds: float = 0.0
    created_at: datetime = Field(default_factory=utcnow)


class FieldValue(SQLModel, table=True):
    __tablename__ = "field_values"
    id: int | None = Field(default=None, primary_key=True)
    bill_version_id: int = Field(foreign_key="bill_versions.id", index=True)
    field: str
    item_no: int | None = None
    needed: bool = False
    system_value: str | None = None
    other_readings: str = "[]"  # JSON list
    expected_by_maths: str | None = None
    points: float = 0.0
    label: str
    reason_code: str | None = None
    reason: str | None = None
    human_status: str = "NONE"
    final_value: str | None = None
    updated_at: datetime = Field(default_factory=utcnow)


class Check(SQLModel, table=True):
    __tablename__ = "checks"
    id: int | None = Field(default=None, primary_key=True)
    bill_version_id: int = Field(foreign_key="bill_versions.id", index=True)
    rule_id: str
    result: str
    fields: str = "[]"  # JSON list of field names
    difference: float | None = None
    detail: str = ""


class Event(SQLModel, table=True):
    __tablename__ = "events"
    id: int | None = Field(default=None, primary_key=True)
    bill_id: int | None = Field(default=None, index=True)
    bill_version: int | None = None
    field_value_id: int | None = None
    event_type: str = Field(index=True)
    person: str
    role: str
    old_value: str | None = None
    new_value: str | None = None
    reason: str | None = None
    note: str | None = None
    created_at: datetime = Field(default_factory=utcnow)
    app_version: str
