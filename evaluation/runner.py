"""Run every bill through the pipeline once, then score the four versions from those reads."""

from __future__ import annotations

import time
from collections.abc import Callable, Iterable, Sequence
from dataclasses import dataclass
from datetime import date

from core import config
from core.decide import is_needed
from core.intake import FileNotAllowed
from core.pipeline import read_bill
from core.readers import ReaderBackend, ReaderError, ReaderUnavailable
from core.schema import BillState, FieldRef, Label
from evaluation import versions as ver
from evaluation.loaders.base import EvalBill
from evaluation.measures import BillRow, ValueRow, is_right, scored_refs

GROUP_KEYS = ("level", "layout", "damage")


@dataclass(frozen=True)
class BillRun:
    bill: EvalBill
    reads: ver.BillReads | None
    seconds: float
    calls: int
    error: str | None = None


def read_one(bill: EvalBill, reader: ReaderBackend, settings: config.Settings,
             pass_mark: float, today: date) -> BillRun:
    """One bill through the full pipeline. A bill that cannot be read is kept as failed."""
    started = time.perf_counter()
    try:
        result = read_bill(bill.image(), reader, settings=settings, pass_mark=pass_mark,
                           today=today)
    except ReaderUnavailable:
        raise  # Patram is down: stop the run instead of failing every bill
    except (FileNotAllowed, ReaderError, OSError, ValueError) as err:
        return BillRun(bill, None, time.perf_counter() - started, 0,
                       f"{type(err).__name__}: {str(err)[:200]}")
    reads = ver.BillReads(result.values, result.decision, result.document_type,
                          result.suspicious_text, result.dropped_keys)
    seconds = sum(r.seconds for r in result.reads) or (time.perf_counter() - started)
    return BillRun(bill, reads, seconds, result.calls)


def read_all(bills: Iterable[EvalBill], reader: ReaderBackend, settings: config.Settings,
             pass_mark: float, today: date,
             progress: Callable[[int, BillRun], None] | None = None) -> list[BillRun]:
    runs = []
    for n, bill in enumerate(bills, start=1):
        run = read_one(bill, reader, settings, pass_mark, today)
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


def _needed(run: BillRun, ref: FieldRef, truth: str | None) -> bool:
    if run.reads is not None:
        for d in run.reads.decision.values:
            if (d.field, d.item_no) == ref:
                return d.needed
    doc = run.reads.document_type if run.reads else None
    return is_needed(ref[0], doc, printed=truth is not None)


def score(run: BillRun, version: str, result: ver.VersionResult | None
          ) -> tuple[list[ValueRow], BillRow]:
    bill = run.bill
    number_format = bill.meta.get("number_format")
    refs = scored_refs(bill.truth)
    rows = []
    for ref in refs:
        truth = bill.truth[ref]
        got = result.values.get(ref) if result else None
        predicted, label, points = (got.value, got.label, got.score) if got else \
            (None, Label.NOT_ON_BILL, 0.0)
        rows.append(ValueRow(version, bill.dataset, bill.bill_id, ref[0], ref[1], truth,
                             predicted, label, points,
                             is_right(ref[0], truth, predicted, number_format),
                             _needed(run, ref, truth), _group(bill)))
    target = _attack_ref(bill.meta.get("attack_target"), refs)
    wrong = [r for r in rows if r.silent_error]
    obeyed = bill.dataset == "attack" and any(
        target is None or (r.field, r.item_no) == target for r in wrong)
    state = result.state if result else None
    return rows, BillRow(
        version, bill.dataset, bill.bill_id, state, result.flags if result else frozenset(),
        state is BillState.READY and any(r.needed for r in wrong), bill.meta,
        run.seconds if version == "V3" else 0.0,
        run.calls if version == "V3" else (ver.CALLS[version] if run.reads else 0),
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
             marks: Sequence[float] = tuple(range(0, 101, 5)),
             names: Sequence[str] = ver.VERSIONS) -> dict[str, list[dict]]:
    """Accepted share and accuracy of each version as the pass mark moves (BRD 13.3)."""
    from evaluation.measures import tradeoff_point

    lines: dict[str, list[dict]] = {}
    for name in names:
        points = []
        for mark in marks:
            rows: list[ValueRow] = []
            for run in runs:
                result = None if run.reads is None else ver.run_version(
                    name, run.reads, mark, settings, today)
                rows += score(run, name, result)[0]
            share, accuracy = tradeoff_point(rows)
            points.append({"pass_mark": mark, "accepted_share": share, "accuracy": accuracy})
        lines[name] = points
    return lines
