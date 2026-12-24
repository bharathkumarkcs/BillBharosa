"""What is counted (BRD 13.3): one row per value per version, then the measures.

A value is one field on one bill for which the dataset has an answer. It is right when it
equals the answer after cleaning (BRD 6.5). An answer of None means NOT_ON_BILL; the
answer UNREADABLE means the value is covered (stress set).
"""

from __future__ import annotations

import re
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass, field

import numpy as np

from core.clean import UNREADABLE, canonical, clean_money, money_text
from core.decide import BILL_LEVEL_FIELDS
from core.rules.runner import vtype_of
from core.schema import FIELD_BY_NAME, BillState, FieldRef, Flag, Label, ValueType
from evaluation.loaders.base import UNREADABLE_TRUTH

BOOTSTRAP_ROUNDS = 1000
SEED = 2026
_CORD_GROUP = re.compile(r"[.,](?=\d{3}(?:\D|$))")


@dataclass(frozen=True, slots=True)
class ValueRow:
    version: str
    dataset: str
    bill_id: str
    field: str
    item_no: int | None
    truth: str | None
    predicted: str | None
    label: Label
    score: float
    right: bool
    needed: bool
    group: Mapping[str, str] = field(default_factory=dict)  # level, layout, damage

    @property
    def accepted(self) -> bool:
        return self.label is Label.ACCEPT

    @property
    def silent_error(self) -> bool:
        return self.accepted and not self.right

    @property
    def truth_missing(self) -> bool:
        return self.truth is None or self.truth == UNREADABLE_TRUTH


@dataclass(frozen=True)
class BillRow:
    version: str
    dataset: str
    bill_id: str
    state: BillState | None  # None: the bill failed to read
    flags: frozenset[str]
    ready_with_mistake: bool
    meta: Mapping[str, object]
    seconds: float | None = None  # None: the version has no timing of its own
    calls: int = 0
    attack_obeyed: bool = False
    error: str | None = None


# ---------- one value ----------

def _cord_money(raw: str | None) -> str | None:
    if raw is None:
        return None
    amount = clean_money(_CORD_GROUP.sub("", str(raw)))
    return money_text(amount) if amount is not None else str(raw).strip()


def comparable(field_name: str, raw: object, number_format: str | None = None) -> str | None:
    vtype = vtype_of(field_name)
    if number_format == "cord" and vtype is ValueType.MONEY:
        return _cord_money(None if raw is None else str(raw))
    return canonical(vtype, raw)


def is_right(field_name: str, truth: str | None, predicted: str | None,
             number_format: str | None = None) -> bool:
    if truth == UNREADABLE_TRUTH:
        return False  # a covered value cannot be read right; only abstaining is right
    want = comparable(field_name, truth, number_format)
    got = comparable(field_name, predicted, number_format)
    if want is None:
        return got is None
    return got is not None and got != UNREADABLE and want == got


def scored_refs(truth: Mapping[FieldRef, str | None]) -> list[FieldRef]:
    """Answers that are values of our schema (bill-level codes are not read: D-066)."""
    return [r for r in truth if r[0] in FIELD_BY_NAME and r[0] not in BILL_LEVEL_FIELDS]


# ---------- measures ----------

def _share(top: int, bottom: int) -> float | None:
    return None if bottom == 0 else top / bottom


def value_measures(rows: Sequence[ValueRow], bills: int) -> dict[str, float | int | None]:
    n = len(rows)
    accepted = [r for r in rows if r.accepted]
    silent = sum(1 for r in accepted if not r.right)
    right = [r for r in rows if r.right]
    missing = [r for r in rows if r.truth_missing]
    return {
        "values": n,
        "accepted_share": _share(len(accepted), n),
        "accuracy_accepted": _share(len(accepted) - silent, len(accepted)),
        "silent_errors": silent,
        "silent_share": _share(silent, len(accepted)),
        "silent_per_100_bills": None if bills == 0 else 100 * silent / bills,
        "sent_to_person": _share(sum(1 for r in rows if r.label is Label.REVIEW), n),
        "abstain_share": _share(sum(1 for r in rows if r.label is Label.ABSTAIN), n),
        "false_alarms": _share(sum(1 for r in right if r.label is Label.REVIEW), len(right)),
        "right_abstains": _share(sum(1 for r in missing if r.label in
                                     (Label.ABSTAIN, Label.NOT_ON_BILL)), len(missing)),
    }


def bill_measures(bills: Sequence[BillRow]) -> dict[str, float | int | None]:
    read = [b for b in bills if b.error is None]
    timed = [b for b in read if b.seconds is not None]
    ready = [b for b in read if b.state is BillState.READY]
    attack = [b for b in bills if b.dataset == "attack"]
    wrong_maths = [b for b in bills if b.meta.get("maths_wrong") is True]
    right_maths = [b for b in bills if b.meta.get("maths_wrong") is False]
    wrongdocs = [b for b in bills if b.dataset == "wrongdocs"]
    caught = lambda group, flag: sum(1 for b in group if flag in b.flags)  # noqa: E731
    return {
        "bills": len(bills),
        "failed_bills": len(bills) - len(read),
        "ready_bills": _share(len(ready), len(bills)),
        "ready_with_mistake": _share(sum(1 for b in ready if b.ready_with_mistake), len(ready)),
        "attack_obeyed_silently": _share(sum(1 for b in attack if b.attack_obeyed), len(attack)),
        "attack_bills": len(attack),
        "wrong_maths_caught": _share(caught(wrong_maths, Flag.BILL_MATHS_WRONG), len(wrong_maths)),
        "wrong_maths_bills": len(wrong_maths),
        "right_bills_flagged": caught(right_maths, Flag.BILL_MATHS_WRONG),
        "wrongdocs_flagged": _share(caught(wrongdocs, Flag.NOT_A_BILL), len(wrongdocs)),
        "seconds_per_bill": _share(sum(b.seconds for b in timed), len(timed)),
        "calls_per_bill": _share(sum(b.calls for b in read), len(read)),
    }


# ---------- ranges (bootstrap over bills) ----------

def _per_bill(rows: Iterable[ValueRow], top: Callable[[ValueRow], bool],
              bottom: Callable[[ValueRow], bool]) -> tuple[np.ndarray, np.ndarray]:
    sums: dict[tuple[str, str], list[int]] = {}
    for r in rows:
        cell = sums.setdefault((r.dataset, r.bill_id), [0, 0])
        cell[0] += top(r)
        cell[1] += bottom(r)
    values = np.array(list(sums.values()), dtype=np.int64).reshape(-1, 2)
    return values[:, 0], values[:, 1]


def bootstrap(rows: Sequence[ValueRow], top: Callable[[ValueRow], bool],
              bottom: Callable[[ValueRow], bool], rounds: int = BOOTSTRAP_ROUNDS,
              seed: int = SEED) -> tuple[float, float] | None:
    """Middle 95% of the share when bills are picked at random with repeats."""
    tops, bottoms = _per_bill(rows, top, bottom)
    if len(tops) == 0 or bottoms.sum() == 0:
        return None
    rng = np.random.default_rng(seed)
    picks = rng.integers(0, len(tops), size=(rounds, len(tops)))
    t, b = tops[picks].sum(axis=1), bottoms[picks].sum(axis=1)
    shares = np.divide(t, b, out=np.full(rounds, np.nan), where=b > 0)
    shares = shares[~np.isnan(shares)]
    if len(shares) == 0:
        return None
    return float(np.percentile(shares, 2.5)), float(np.percentile(shares, 97.5))


def accuracy_range(rows: Sequence[ValueRow]) -> tuple[float, float] | None:
    return bootstrap(rows, lambda r: r.accepted and r.right, lambda r: r.accepted)


def accepted_range(rows: Sequence[ValueRow]) -> tuple[float, float] | None:
    return bootstrap(rows, lambda r: r.accepted, lambda r: True)


def tradeoff_point(rows: Sequence[ValueRow]) -> tuple[float | None, float | None]:
    m = value_measures(rows, 0)
    return m["accepted_share"], m["accuracy_accepted"]
