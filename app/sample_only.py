"""The app's no-GPU demo reader: it reads the five sample bills and refuses any other bill.

The mock reader gives an unknown image the answer of sample bill_01, which is right for
tests but wrong in front of a person: their own bill would show another bill's values.
This wrapper is used only when the app itself starts with READER_BACKEND=mock.
"""

from __future__ import annotations

import hashlib

from core.readers.base import Prompt, ReaderBackend, ReaderUnavailable
from core.readers.mock import MockReader, _sample_hashes
from core.schema import ReaderAnswer

ONLY_SAMPLES = ("This copy of BillBharosa runs without a Patram server, so it reads only the "
                "five sample bills. To read your own bills, start Patram 1.5 (README, GPU setup).")


class OnlySampleBills(ReaderUnavailable):
    """The demo reader has no real answer for this bill, so it makes none up."""


class SampleOnlyReader(ReaderBackend):
    name = "mock"

    def __init__(self, inner: MockReader | None = None) -> None:
        self.inner = inner or MockReader()

    def is_reachable(self) -> bool:
        return self.inner.is_reachable()

    def ask(self, image: bytes, prompt: Prompt, max_tokens: int) -> ReaderAnswer:
        if hashlib.sha256(image).hexdigest() not in _sample_hashes():
            raise OnlySampleBills(ONLY_SAMPLES)
        return self.inner.ask(image, prompt, max_tokens)
