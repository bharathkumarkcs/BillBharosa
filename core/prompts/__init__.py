"""Versioned prompts (BRD 6.3). One file per read: <read_name>_<version>.txt.

Tune the wording only on the validation split, and give a changed prompt a new version.
"""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from core.readers.base import Prompt
from core.schema import PROMPTS_VERSION, ReadName

PROMPT_DIR = Path(__file__).resolve().parent
RETRY_SUFFIX = "\n\nReturn only valid JSON."


@lru_cache(maxsize=None)
def load_prompt(read: ReadName | str, version: str = PROMPTS_VERSION) -> Prompt:
    read = ReadName(read)
    path = PROMPT_DIR / f"{read.value}_{version}.txt"
    return Prompt(read, version, path.read_text(encoding="utf-8").strip())


def retry_prompt(prompt: Prompt) -> Prompt:
    """The same prompt asking once more for valid JSON (BRD 6.4)."""
    return Prompt(prompt.name, prompt.version, prompt.text + RETRY_SUFFIX)
