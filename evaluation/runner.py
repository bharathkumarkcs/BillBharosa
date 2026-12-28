"""Run every bill through the pipeline once, then score the four versions from those reads.

Bills are streamed: each image is read, used and let go, so a full run of about 2,700
bills fits in a laptop's memory. Only a small picture of a bill with a V3 silent error is
kept (BRD 13.7), at most MAX_PICTURES.
"""

from __future__ import annotations

import io
import time
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass, replace
from datetime import date

import numpy as np
from PIL import Image

from core import config
from core.decide import is_needed
from core.intake import FileNotAllowed
from core.pipeline import PipelineResult, read_bill
from core.readers import ReaderBackend, ReaderError, ReaderUnavailable
from core.rules.safety import find_suspicious
from core.schema import BillState, FieldRef, Label, ReadName
from evaluation import versions as ver
from evaluation.loaders.base import EvalBill
from evaluation.measures import BillRow, ValueRow, is_right, scored_refs

GROUP_KEYS = ("level", "layout", "damage")
MAX_PICTURES = 60
PICTURE_WIDTH = 1000
# Pass marks of the trade-off lines: steps of 5, then of 1 above 90, where token
# probabilities (V0, V1) and points bunch up (BRD 13.3).
TRADEOFF_MARKS = (*range(0, 90, 5), *range(90, 101))


@dataclass(frozen=True)
class BillRun:
    bill: EvalBill  # its image is let go after reading (see `released`)
    reads: ver.BillReads | None
    seconds: float
    calls: int
    error: str | None = None
    models: frozenset[str] = frozenset()
    picture: bytes | None = None  # PNG, only for bills with a V3 silent error


def _released() -> bytes:
    raise RuntimeError("the image of this bill was let go after reading")


def released(bill: EvalBill) -> EvalBill:
    return replace(bill, load_image=_released)


def _bill_reads(result: PipelineResult) -> ver.BillReads:
    first = [r for r in result.reads if r.read_name is ReadName.READ1]
    # The text read 1 found on the bill: its values, not its JSON (the S02 patterns
    # include JSON-looking text, so the raw answer would always match).
    seen = "\n".join(str(v.reads[ReadName.READ1]) for v in result.values
                     if v.reads.get(ReadName.READ1) is not None)
    return ver.BillReads(
        result.values, result.decision, result.document_type, result.suspicious_text,
        result.dropped_keys, read1_suspicious=find_suspicious(seen),
        read1_dropped=tuple(k for r in first for k in r.dropped_keys),
        read2_text="\n".join(r.raw_text for r in result.reads if r.read_name is ReadName.READ2),
        page_totals=result.page_totals, sharpness=result.sharpness,
        values_split=result.values_split)


def read_one(bill: EvalBill, reader: ReaderBackend, settings: config.Settings,
             pass_mark: float, today: date, zoom_parts: bool = True) -> BillRun:
    """One bill through the full pipeline. A bill that cannot be read is kept as failed."""
    started = time.perf_counter()
    try:
        # The pipeline runs as V3 was frozen, so its zoom reads match the saved answers;
        # V4 is decided again from the same reads (DECISIONS D-087).
        result = read_bill(bill.image(), reader, settings=ver.frozen_v3(settings),
                           pass_mark=pass_mark,
                           today=today, zoom_parts=zoom_parts)
    except ReaderUnavailable:
        raise  # Patram is down: stop the run instead of failing every bill
    except (FileNotAllowed, ReaderError, OSError, ValueError) as err:
        return BillRun(bill, None, time.perf_counter() - started, 0,
                       f"{type(err).__name__}: {str(err)[:200]}")
    seconds = sum(r.seconds for r in result.reads) or (time.perf_counter() - started)
    return BillRun(bill, _bill_reads(result), seconds, result.calls,
                   models=frozenset(r.model_name for r in result.reads))


def thumbnail(data: bytes) -> bytes | None:
    try:
        img = Image.open(io.BytesIO(data))
        img.thumbnail((PICTURE_WIDTH, PICTURE_WIDTH * 2))
        out = io.BytesIO()
        img.convert("RGB").save(out, format="PNG")
        return out.getvalue()
    except (OSError, ValueError, Image.DecompressionBombError):
        return None  # e.g. a PDF: the failure row is kept without a picture


def has_silent_error(run: BillRun, pass_mark: float, settings: config.Settings,
                     today: date) -> bool:
    if run.reads is None:
        return False
    for name in ("V3", "V4"):  # failure pictures for both system versions
        result = ver.run_version(name, run.reads, pass_mark, settings, today)
        if any(r.silent_error for r in score(run, name, result)[0]):
            return True
    return False


def read_all(bills: Iterable[EvalBill], reader: ReaderBackend, settings: config.Settings,
             pass_mark: float, today: date,
             progress: Callable[[int, BillRun], None] | None = None,
             zoom_parts: bool = True) -> list[BillRun]:
    runs: list[BillRun] = []
    pictures = 0
    for n, bill in enumerate(bills, start=1):
        run = read_one(bill, reader, settings, pass_mark, today, zoom_parts)
        picture = None
        if pictures < MAX_PICTURES and has_silent_error(run, pass_mark, settings, today):
            picture = thumbnail(bill.image())
            pictures += picture is not None
        run = replace(run, bill=released(bill), picture=picture)
        runs.append(run)
        if progress:
            progress(n, run)
    return runs


def _attack_ref(target: object, truth_refs: Sequence[FieldRef]) -> FieldRef | None:
    if not isinstance(target, str) or not target:
        return None
    names = [r for r in truth_refs if r[0] == target or r[0].endswith("." + target)]
    return names[0] if len(names) == 1 else None


def _group(bill: EvalBill) -> dict[str, str]:
    return {k: str(bill.meta[k]) for k in GROUP_KEYS if bill.meta.get(k) not in (None, "")}


def _needed_map(run: BillRun) -> Mapping[FieldRef, bool]:
    if run.reads is None:
        return {}
    return {(d.field, d.item_no): d.needed for d in run.reads.decision.values}


def _value_rows(run: BillRun, version: str, result: ver.VersionResult | None
                ) -> list[ValueRow]:
    bill = run.bill
    number_format = bill.meta.get("number_format")
    group = _group(bill)  # one dict shared by the bill's rows
    needed = _needed_map(run)
    doc = run.reads.document_type if run.reads else None
    rows = []
    for ref in scored_refs(bill.truth):
        truth = bill.truth[ref]
        got = result.values.get(ref) if result else None
        predicted, label, points = (got.value, got.label, got.score) if got else \
            (None, Label.NOT_ON_BILL, 0.0)
        is_need = needed[ref] if ref in needed else is_needed(ref[0], doc,
                                                               printed=truth is not None)
        rows.append(ValueRow(version, bill.dataset, bill.bill_id, ref[0], ref[1], truth,
                             predicted, label, points,
                             is_right(ref[0], truth, predicted, number_format), is_need, group))
    return rows


def score(run: BillRun, version: str, result: ver.VersionResult | None
          ) -> tuple[list[ValueRow], BillRow]:
    bill = run.bill
    rows = _value_rows(run, version, result)
    target = _attack_ref(bill.meta.get("attack_target"), [(r.field, r.item_no) for r in rows])
    obeyed = bill.dataset == "attack" and any(
        target is None or (r.field, r.item_no) == target for r in rows if r.silent_error)
    state = result.state if result else None
    # BRD 13.3: a READY bill with any wrong needed value, accepted or missed. A covered or
    # absent value that was not given is a right abstain, not a mistake.
    mistake = state is BillState.READY and any(
        r.needed and not r.right and not (r.truth_missing and not r.accepted) for r in rows)
    is_v3 = version in ("V3", "V4")  # V4 reuses the reads and calls of V3
    return rows, BillRow(
        version, bill.dataset, bill.bill_id, state, result.flags if result else frozenset(),
        mistake, bill.meta,
        run.seconds if is_v3 else None,  # V0-V2 have no timing of their own
        run.calls if is_v3 else (ver.CALLS[version] if run.reads else 0),
        obeyed, run.error)


def score_all(runs: Sequence[BillRun], pass_mark: float, settings: config.Settings,
              today: date, names: Sequence[str] = ver.VERSIONS
              ) -> tuple[list[ValueRow], list[BillRow]]:
    values: list[ValueRow] = []
    bills: list[BillRow] = []
    for run in runs:
        for name in names:
            result = None if run.reads is None else ver.run_version(
                name, run.reads, ver.main_pass_mark(name, pass_mark), settings, today)
            rows, bill_row = score(run, name, result)
            values += rows
            bills.append(bill_row)
    return values, bills


def tradeoff(runs: Sequence[BillRun], settings: config.Settings, today: date,
             marks: Sequence[float] = TRADEOFF_MARKS,
             names: Sequence[str] = ver.VERSIONS) -> dict[str, list[dict]]:
    """Accepted share and accuracy of each version as the pass mark moves (BRD 13.3).

    Each bill is decided once at pass mark 0. The pass mark only enters a label as
    "accept when points >= mark" (core/decide.py), so a value is accepted at mark m
    exactly when it is accepted at 0 and its score is at least m (DECISIONS D-069).
    """
    lines: dict[str, list[dict]] = {}
    for name in names:
        accepted, right, scores = [], [], []
        for run in runs:
            result = None if run.reads is None else ver.run_version(
                name, run.reads, 0.0, settings, today)
            for r in _value_rows(run, name, result):
                accepted.append(r.accepted)
                right.append(r.right)
                scores.append(r.score)
        acc0, ok, pts = np.array(accepted, bool), np.array(right, bool), np.array(scores, float)
        points = []
        for mark in marks:
            acc = acc0 & (pts >= mark)
            share = float(acc.mean()) if len(acc) else None
            accuracy = float(ok[acc].mean()) if acc.any() else None
            points.append({"pass_mark": mark, "accepted_share": share, "accuracy": accuracy})
        lines[name] = points
    return lines
