"""Errors of BRD 11.3, raised by store actions and turned into JSON by the API."""

from __future__ import annotations

from core.schema import ErrorCode

HTTP_CODE = {
    ErrorCode.FILE_NOT_ALLOWED: 400,
    ErrorCode.MANAGER_ONLY: 403,
    ErrorCode.NOT_FOUND: 404,
    ErrorCode.LOCKED: 409,
    ErrorCode.WRONG_STATE: 409,
    ErrorCode.NOTE_NEEDED: 422,
    ErrorCode.VALUE_NOT_VALID: 422,
    ErrorCode.PATRAM_NOT_REACHABLE: 502,
    ErrorCode.INTERNAL: 500,
}

MIN_NOTE = 5  # BRD 4: "a short note, at least 5 characters"


class ActionError(Exception):
    def __init__(self, code: ErrorCode, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.message = message

    @property
    def http(self) -> int:
        return HTTP_CODE[self.code]

    def body(self) -> dict:
        return {"error": {"code": self.code.value, "message": self.message}}


def need_note(note: str | None, what: str = "a note") -> str:
    text = (note or "").strip()
    if len(text) < MIN_NOTE:
        raise ActionError(ErrorCode.NOTE_NEEDED,
                          f"Write {what} of at least {MIN_NOTE} characters")
    return text
