"""The one small interface in front of Patram (BRD 10.2).

Only modules in core/readers/ may call Patram (BRD 14.3, rule 4).
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass

from core.schema import ReadName, ReaderAnswer


@dataclass(frozen=True)
class Prompt:
    """A versioned prompt. `name` says which read it is; `text` is sent to Patram."""

    name: ReadName
    version: str
    text: str

    @property
    def key(self) -> str:
        return f"{self.name.value}_{self.version}"


class ReaderError(Exception):
    """Patram answered, but the call failed in a way that a retry may fix."""


class ReaderUnavailable(ReaderError):
    """Patram is not reachable (server or tunnel down)."""


class ReaderBackend(ABC):
    """Every backend returns the text and, when available, the token probabilities."""

    name: str = "base"

    @abstractmethod
    def ask(self, image: bytes, prompt: Prompt, max_tokens: int) -> ReaderAnswer:
        """Send one page image (PNG or JPEG bytes) and one prompt; return the answer."""

    def is_reachable(self) -> bool:
        """Health check used by GET /api/health."""
        return True
