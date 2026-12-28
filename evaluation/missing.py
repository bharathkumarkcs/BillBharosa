"""Lists the Patram calls a cache_only run needed but found no saved answer for.

`evaluate.py --list-missing FILE` wraps the cache_only reader in `MissingRecorder`. On a
miss it writes down the call (bill, read, cache key, retry key, pixel hash) and answers
with empty text, so the pipeline goes on. A first run over bills with no saved answers
lists read 1, read 2 and the header zoom. Item and total zoom reads are listed only for a
bill whose read 1, read 2 and header answers are all saved, because which zoom reads the
pipeline wants depends on those answers (BRD 8.2 step 4). So the same run, after the first
answers are loaded, lists exactly the zoom reads wanted (NEXT_STEPS F2 c).
`scripts/make_kaggle_eval.py FILE` turns the list into Kaggle jobs.

A retry prompt (BRD 6.4) is not listed on its own when its first prompt is listed: the
notebook asks the retry itself when the first answer has no JSON. When the first answer
is saved but has no JSON and its retry answer is missing, the retry is listed with
`retry_only=True`.
"""

from __future__ import annotations

import base64
import hashlib
import io
import json
from dataclasses import asdict, dataclass
from pathlib import Path

import numpy as np
from PIL import Image

from core.prompts import RETRY_SUFFIX, retry_prompt
from core.readers.base import Prompt, ReaderBackend, ReaderError, ReaderUnavailable
from core.readers.cache import cache_key
from core.schema import ReaderAnswer, ReadName
from evaluation.loaders.base import EvalBill

MISSING_MODEL = "missing"
LIST_VERSION = 4
THUMB = 32  # side of the grey thumbnail in a fingerprint
MAX_THUMB_DIFF = 2  # largest difference of one thumbnail cell (0-255) still "same image"
MAX_MEAN_DIFF = 0.5  # largest mean difference of the thumbnail cells
BASE_READS = frozenset({ReadName.READ1.value, ReadName.READ2.value,
                        ReadName.ZOOM_HEADER.value})


def pixels_sha256(png: bytes) -> str:
    """Hash of the RGB pixels. Kaggle rebuilds each image with the same code and library
    versions and must find the same pixels; PNG bytes may differ between machines."""
    with Image.open(io.BytesIO(png)) as img:
        return hashlib.sha256(img.convert("RGB").tobytes()).hexdigest()


def fingerprint(png: bytes) -> dict:
    """Size and a 32 x 32 grey thumbnail (block means) of an image.

    OpenCV's resize takes other fast CPU paths on other machines and moves a few percent of
    the pixels by 1, so Kaggle's rebuilt image can differ from the laptop's in its pixel hash
    while being the same picture (DECISIONS D-081). The thumbnail tells the two apart from a
    different image. Plain NumPy integer sums, so every machine computes the same bytes."""
    with Image.open(io.BytesIO(png)) as img:
        gray = np.asarray(img.convert("L"), dtype=np.int64)
    h, w = gray.shape
    if h < THUMB or w < THUMB:
        return {"size": [w, h], "thumb": ""}
    rows = (np.arange(THUMB) * h) // THUMB
    cols = (np.arange(THUMB) * w) // THUMB
    sums = np.add.reduceat(np.add.reduceat(gray, rows, axis=0), cols, axis=1)
    counts = np.outer(np.diff(np.append(rows, h)), np.diff(np.append(cols, w)))
    cells = (2 * sums + counts) // (2 * counts)  # rounded block means, integers only
    return {"size": [w, h], "thumb": base64.b64encode(cells.astype(np.uint8).tobytes()).decode()}


def same_picture(a: dict, b: dict) -> bool:
    """True when two fingerprints are of the same picture up to small pixel noise."""
    if list(a.get("size") or []) != list(b.get("size") or []) or not a.get("thumb") \
            or not b.get("thumb"):
        return False
    x = np.frombuffer(base64.b64decode(a["thumb"]), np.uint8).astype(int)
    y = np.frombuffer(base64.b64decode(b["thumb"]), np.uint8).astype(int)
    if x.shape != y.shape:
        return False
    diff = np.abs(x - y)
    return int(diff.max()) <= MAX_THUMB_DIFF and float(diff.mean()) <= MAX_MEAN_DIFF


@dataclass(frozen=True)
class MissingCall:
    dataset: str
    bill_id: str
    split: str
    read: str
    image_sha256: str
    pixels_sha256: str
    max_tokens: int
    key: str
    retry_key: str | None  # JSON reads only: the BRD 6.4 retry prompt's cache key
    retry_only: bool = False  # `key` is the retry prompt's key; ask with the retry prompt
    size: list[int] | None = None  # fingerprint (see `fingerprint`): width, height
    thumb: str = ""  # fingerprint: 32 x 32 grey thumbnail, base64


def _read_name(prompt: Prompt) -> str:
    return getattr(prompt.name, "value", str(prompt.name))


class MissingRecorder(ReaderBackend):
    """cache_only that records misses instead of failing the bill."""

    name = "cache_only"

    def __init__(self, inner: ReaderBackend, model: str) -> None:
        self.inner = inner
        self.model = model
        self.bill: EvalBill | None = None
        self.calls: list[MissingCall] = []
        self._seen: set[tuple[str, str, str]] = set()
        self._base_missing: set[tuple[str, str]] = set()

    def is_reachable(self) -> bool:
        return self.inner.is_reachable()

    def ask(self, image: bytes, prompt: Prompt, max_tokens: int) -> ReaderAnswer:
        try:
            return self.inner.ask(image, prompt, max_tokens)
        except ReaderUnavailable:
            raise
        except ReaderError:
            self._record(image, prompt, max_tokens)
            return ReaderAnswer(text="", tokens=(), seconds=0.0, model_name=MISSING_MODEL)

    def _bill_ref(self) -> tuple[str, str]:
        if self.bill is None:
            raise RuntimeError("MissingRecorder.bill must be set before reading a bill")
        return self.bill.dataset, self.bill.bill_id

    def _record(self, image: bytes, prompt: Prompt, max_tokens: int) -> None:
        ref = self._bill_ref()
        read = _read_name(prompt)
        if read in BASE_READS:
            self._base_missing.add(ref)
        elif ref in self._base_missing:
            return  # listed after read 1, read 2 and the header are saved
        key = cache_key(image, prompt, max_tokens, self.model)
        if prompt.text.endswith(RETRY_SUFFIX):
            base = Prompt(prompt.name, prompt.version, prompt.text[:-len(RETRY_SUFFIX)])
            if (*ref, cache_key(image, base, max_tokens, self.model)) in self._seen:
                return  # the first prompt is listed; the notebook asks the retry itself
            self._add(ref, read, image, max_tokens, key, None, retry_only=True)
            return
        retry = None if read == ReadName.READ2.value else cache_key(
            image, retry_prompt(prompt), max_tokens, self.model)
        self._add(ref, read, image, max_tokens, key, retry)

    def _add(self, ref: tuple[str, str], read: str, image: bytes, max_tokens: int, key: str,
             retry: str | None, retry_only: bool = False) -> None:
        if (*ref, key) in self._seen:
            return
        self._seen.add((*ref, key))
        assert self.bill is not None
        fp = fingerprint(image)
        self.calls.append(MissingCall(ref[0], ref[1], self.bill.split, read,
                                      hashlib.sha256(image).hexdigest(), pixels_sha256(image),
                                      max_tokens, key, retry, retry_only, fp["size"],
                                      fp["thumb"]))

    def summary(self) -> dict[str, int]:
        counts: dict[str, int] = {}
        for call in self.calls:
            name = call.read + (" (retry)" if call.retry_only else "")
            counts[name] = counts.get(name, 0) + 1
        return dict(sorted(counts.items()))


def write_list(path: Path, recorder: MissingRecorder, run_args: dict) -> dict:
    data = {"version": LIST_VERSION, "model": recorder.model, "args": run_args,
            "counts": recorder.summary(), "bills": len({(c.dataset, c.bill_id)
                                                        for c in recorder.calls}),
            "calls": [asdict(c) for c in recorder.calls]}
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=1), encoding="utf-8", newline="\n")
    return data


def read_list(path: Path) -> list[MissingCall]:
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    if data.get("version") != LIST_VERSION:
        raise ValueError(f"{path}: missing-list version {data.get('version')!r}; "
                         f"make it again with evaluate.py --list-missing")
    return [MissingCall(**c) for c in data["calls"]]
