"""The four versions of BRD 13.2, all built from the same Patram answers of one bill.

    V0 Patram alone    read 1 only; every value that is not empty is accepted
    V1 Two reads       accept when reads 1 and 2 agree; no rules
    V2 One read+rules  read 1 plus all rules: the full decision with read 1 standing in
                       for read 2, no zoom reads, and the instruction check run on read 1's
                       own text (DECISIONS D-066, D-069)
    V3 BillBharosa     the full system, as the pipeline decided it

V0 and V1 have no points, so their trade-off line moves the pass mark over
100 x `min_prob` (BRD 13.3). V2 and V3 use the system points.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import date

from core import config
from core.clean import UNREADABLE, canonical, values_agree
from core.decide import BILL_LEVEL_FIELDS, BillDecision, ValueReads, decide_bill
from core.rules.runner import vtype_of
from core.schema import BillState, FieldRef, Label, ReadName

VERSIONS = ("V0", "V1", "V2", "V3")
VERSION_NAMES = {"V0": "Patram alone", "V1": "Two reads", "V2": "One read and rules",
                 "V3": "BillBharosa"}
CALLS = {"V0": 1, "V1": 2, "V2": 1}  # Patram calls each simple version needs per bill


@dataclass(frozen=True)
class Outcome:
    value: str | None
    label: Label
    score: float


@dataclass(frozen=True)
class VersionResult:
    values: Mapping[FieldRef, Outcome]
    state: BillState
    flags: frozenset[str]


@dataclass(frozen=True)
class BillReads:
    """What one pipeline run left for the versions to use."""

    values: tuple[ValueReads, ...]
    decision: BillDecision
    document_type: str | None
    suspicious_text: tuple[str, ...] = ()
    dropped_keys: tuple[str, ...] = ()
    # What read 1 alone showed, for V2, which makes no other Patram call.
    read1_suspicious: tuple[str, ...] = ()
    read1_dropped: tuple[str, ...] = ()


def _prob_score(v: ValueReads, settings: config.Settings) -> float:
    prob = settings.default_min_prob if v.min_prob is None else v.min_prob
    return round(100 * prob, 2)


def _read1_outcome(v: ValueReads, accept: bool, score: float) -> Outcome:
    value = canonical(vtype_of(v.field), v.reads.get(ReadName.READ1))
    if value is None:
        return Outcome(None, Label.NOT_ON_BILL, score)
    if value == UNREADABLE:
        return Outcome(None, Label.ABSTAIN, score)
    return Outcome(value, Label.ACCEPT if accept else Label.REVIEW, score)


def _simple_state(values: Mapping[FieldRef, Outcome], decision: BillDecision) -> BillState:
    needed = {(d.field, d.item_no) for d in decision.values if d.needed}
    ok = all(values[r].label is Label.ACCEPT for r in needed if r in values)
    return BillState.READY if ok else BillState.NEEDS_REVIEW


def v0(bill: BillReads, pass_mark: float, settings: config.Settings) -> VersionResult:
    out = {}
    for v in bill.values:
        if v.field in BILL_LEVEL_FIELDS:
            continue
        score = _prob_score(v, settings)
        out[v.ref] = _read1_outcome(v, score >= pass_mark, score)
    return VersionResult(out, _simple_state(out, bill.decision), frozenset())


def v1(bill: BillReads, pass_mark: float, settings: config.Settings) -> VersionResult:
    out = {}
    for v in bill.values:
        if v.field in BILL_LEVEL_FIELDS:
            continue
        vtype = vtype_of(v.field)
        one = canonical(vtype, v.reads.get(ReadName.READ1))
        two = canonical(vtype, v.reads.get(ReadName.READ2))
        agree = two not in (None, UNREADABLE) and values_agree(
            vtype, one, two, min_name_similarity=settings.name_similarity)
        score = _prob_score(v, settings)
        out[v.ref] = _read1_outcome(v, agree and score >= pass_mark, score)
    return VersionResult(out, _simple_state(out, bill.decision), frozenset())


def _from_decision(decision: BillDecision) -> VersionResult:
    out = {(d.field, d.item_no): Outcome(d.value, d.label, d.points) for d in decision.values}
    return VersionResult(out, decision.state, frozenset(f.flag.value for f in decision.flags))


def _redecide(bill: BillReads, values: Sequence[ValueReads], pass_mark: float,
              settings: config.Settings, today: date, *, read1_only: bool = False
              ) -> BillDecision:
    suspicious = bill.read1_suspicious if read1_only else bill.suspicious_text
    dropped = bill.read1_dropped if read1_only else bill.dropped_keys
    return decide_bill(values, document_type=bill.document_type, suspicious_text=suspicious,
                       dropped_keys=dropped, settings=settings, pass_mark=pass_mark,
                       today=today)


def one_read(v: ValueReads) -> ValueReads:
    """Read 1 standing in for read 2; zoom reads dropped (V2)."""
    first = v.reads.get(ReadName.READ1)
    return ValueReads(v.field, v.item_no, {ReadName.READ1: first, ReadName.READ2: first},
                      v.min_prob)


def v2(bill: BillReads, pass_mark: float, settings: config.Settings, today: date
       ) -> VersionResult:
    return _from_decision(_redecide(bill, [one_read(v) for v in bill.values], pass_mark,
                                    settings, today, read1_only=True))


def v3(bill: BillReads, pass_mark: float, settings: config.Settings, today: date
       ) -> VersionResult:
    if pass_mark == bill.decision.pass_mark:
        return _from_decision(bill.decision)
    return _from_decision(_redecide(bill, bill.values, pass_mark, settings, today))


def run_version(name: str, bill: BillReads, pass_mark: float, settings: config.Settings,
                today: date) -> VersionResult:
    if name == "V0":
        return v0(bill, pass_mark, settings)
    if name == "V1":
        return v1(bill, pass_mark, settings)
    if name == "V2":
        return v2(bill, pass_mark, settings, today)
    if name == "V3":
        return v3(bill, pass_mark, settings, today)
    raise KeyError(f"unknown version {name!r}")


def main_pass_mark(name: str, pass_mark: float) -> float:
    """V0 and V1 accept every value their rule allows (pass mark 0); V2 and V3 use the mark."""
    return 0.0 if name in ("V0", "V1") else pass_mark
