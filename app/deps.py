"""Shared pieces of the API: the app context, the person headers and request bodies."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from pathlib import Path
from urllib.parse import unquote

from fastapi import Header, Request
from pydantic import BaseModel, Field
from sqlalchemy.engine import Engine

from app.worker import Worker
from core import config
from core.readers.base import ReaderBackend
from core.schema import ErrorCode, Role
from store.errors import ActionError

MAX_TEXT = 1000


@dataclass
class AppContext:
    engine: Engine
    reader: ReaderBackend
    backend: str
    worker: Worker
    settings: config.Settings
    pass_mark: float
    data_dir: Path
    results_dir: Path
    exports_dir: Path
    today: date | None


def ctx(request: Request) -> AppContext:
    return request.app.state.ctx


def person(x_person: str | None = Header(default=None),
           x_role: str | None = Header(default=None)) -> tuple[str, str]:
    """The name and role for the log (BRD 11). They are not a login."""
    # The pages send the name percent-encoded, so names in any script survive the header.
    name = unquote(x_person or "").strip()
    role = (x_role or "").strip().lower()
    if not name or len(name) > 100:
        raise ActionError(ErrorCode.VALUE_NOT_VALID, "Send your name in the X-Person header")
    if role not in {r.value for r in Role}:
        raise ActionError(ErrorCode.VALUE_NOT_VALID,
                          "Send X-Role: executive, manager or tester")
    return name, role


class NoteBody(BaseModel):
    note: str | None = Field(default=None, max_length=MAX_TEXT)


class CorrectBody(BaseModel):
    new_value: str | None = Field(default=None, max_length=MAX_TEXT)
    reason: str | None = Field(default=None, max_length=200)
    note: str | None = Field(default=None, max_length=MAX_TEXT)
    keep: bool = False  # keep the value although a check still fails (needs a note)


class ReasonBody(BaseModel):
    reason: str | None = Field(default=None, max_length=200)
    note: str | None = Field(default=None, max_length=MAX_TEXT)


class ApproveReadyBody(BaseModel):
    bill_ids: list[str] = Field(default_factory=list, max_length=1000)
