"""The tables of BRD 13.4 (plus bill measures and the goals of 13.5), as rows and Markdown."""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Callable, Iterable, Sequence
from typing import Any

from core.schema import Label
from evaluation.measures import (
    BillRow,
    ValueRow,
    accepted_range,
    accuracy_range,
    bill_measures,
    comparable,
    flag_measures,
    value_measures,
)
from evaluation.versions import VERSIONS

Row = dict[str, Any]
SILENT_SHOWN = 50  # console only; tables.md and failures.csv have every row


def pct(x: float | None) -> str:
    return "-" if x is None else f"{100 * x:.1f}%"


def span(r: tuple[float, float] | None) -> str:
    return "-" if r is None else f"{100 * r[0]:.1f}-{100 * r[1]:.1f}"


def num(x: float | None, digits: int = 2) -> str:
    return "-" if x is None else f"{x:.{digits}f}"


def _bills(rows: Sequence[ValueRow]) -> int:
    return len({(r.dataset, r.bill_id) for r in rows})


def _by(rows: Iterable[ValueRow], key: Callable[[ValueRow], Any]) -> dict[Any, list[ValueRow]]:
    out: dict[Any, list[ValueRow]] = defaultdict(list)
    for r in rows:
        out[key(r)].append(r)
    return out


def _short(rows: Sequence[ValueRow], bills: int | None = None) -> Row:
    m = value_measures(rows, _bills(rows) if bills is None else bills)
    return {"values": m["values"], "accepted_share": pct(m["accepted_share"]),
            "accuracy_accepted": pct(m["accuracy_accepted"]),
            "silent_errors": m["silent_errors"], "sent_to_person": pct(m["sent_to_person"])}


def all_versions(rows: Sequence[ValueRow], bills: Sequence[BillRow], ranges: bool = True
                 ) -> list[Row]:
    """Table 1: every version on every set (and all sets together)."""
    out = []
    bill_count = _by_bill_count(bills)
    groups = _by(rows, lambda r: (r.dataset, r.version))
    datasets = sorted({r.dataset for r in rows})
    for dataset in [*datasets, "all"]:
        for version in VERSIONS:
            part = [r for r in rows if r.version == version] if dataset == "all" \
                else groups.get((dataset, version), [])
            if not part:
                continue
            n_bills = bill_count.get((dataset, version), 0)
            m = value_measures(part, n_bills)
            out.append({
                "dataset": dataset, "version": version, "bills": n_bills,
                "values": m["values"], "accepted_share": pct(m["accepted_share"]),
                "accepted_range": span(accepted_range(part)) if ranges else "-",
                "accuracy_accepted": pct(m["accuracy_accepted"]),
                "accuracy_range": span(accuracy_range(part)) if ranges else "-",
                "silent_errors": m["silent_errors"], "silent_share": pct(m["silent_share"]),
                "silent_per_100_bills": num(m["silent_per_100_bills"], 1),
                "sent_to_person": pct(m["sent_to_person"])})
    return out


def _by_bill_count(bills: Sequence[BillRow]) -> dict[tuple[str, str], int]:
    counts: dict[tuple[str, str], int] = defaultdict(int)
    for b in bills:
        counts[(b.dataset, b.version)] += 1
        counts[("all", b.version)] += 1
    return counts


def by_group(rows: Sequence[ValueRow], dataset: str, key: str) -> list[Row]:
    """Tables 2 and 3: one set split by photo type, layout or damage."""
    part = [r for r in rows if r.dataset == dataset and key in r.group]
    out = []
    for (value, version), group in sorted(_by(part, lambda r: (r.group[key], r.version)).items()):
        out.append({key: value, "version": version, **_short(group)})
    return out


def by_field(rows: Sequence[ValueRow], versions: Sequence[str] = ("V0", "V3", "V4")
             ) -> list[Row]:
    """Table 4: all sets by field, so weak fields are visible."""
    part = [r for r in rows if r.version in versions]
    return [{"field": f, "version": v, **_short(g)}
            for (f, v), g in sorted(_by(part, lambda r: (r.field, r.version)).items())]


def silent_errors(rows: Sequence[ValueRow], version: str = "V3") -> list[Row]:
    """Table 5: every silent error of V3."""
    return [{"bill": r.bill_id, "dataset": r.dataset,
             "field": r.field if r.item_no is None else f"{r.field} #{r.item_no}",
             "predicted": r.predicted, "truth": r.truth}
            for r in rows if r.version == version and r.silent_error]


def precision_recall_table(rows: Sequence[ValueRow]) -> list[Row]:
    """Precision, recall, F1 and error catch of every version on every set."""
    out = []
    groups = _by(rows, lambda r: (r.dataset, r.version))
    for dataset in [*sorted({r.dataset for r in rows}), "all"]:
        for version in VERSIONS:
            part = [r for r in rows if r.version == version] if dataset == "all" \
                else groups.get((dataset, version), [])
            if part:
                m = value_measures(part, 0)
                out.append({"dataset": dataset, "version": version, "values": m["values"],
                            "precision": pct(m["precision"]), "recall": pct(m["recall"]),
                            "f1": pct(m["f1"]), "error_catch": pct(m["error_catch"])})
    return out


def flag_table(bills: Sequence[BillRow]) -> list[Row]:
    """Precision and recall of the flags NOT_A_BILL, BILL_MATHS_WRONG, SUSPICIOUS_TEXT."""
    out = []
    for version in VERSIONS:
        for f in flag_measures([b for b in bills if b.version == version]):
            out.append({"version": version, **f, "precision": pct(f["precision"]),
                        "recall": pct(f["recall"])})
    return out


def bill_table(rows: Sequence[ValueRow], bills: Sequence[BillRow]) -> list[Row]:
    """Bill measures of BRD 13.3: ready bills, attacks, wrong maths, wrong documents, speed."""
    out = []
    by_version = _by(rows, lambda r: r.version)
    for version in VERSIONS:
        part = [b for b in bills if b.version == version]
        if not part:
            continue
        m, v = bill_measures(part), value_measures(by_version.get(version, []), len(part))
        out.append({
            "version": version, "bills": m["bills"], "failed": m["failed_bills"],
            "ready_bills": pct(m["ready_bills"]), "ready_with_mistake": pct(m["ready_with_mistake"]),
            "abstain_share": pct(v["abstain_share"]), "false_alarms": pct(v["false_alarms"]),
            "right_abstains": pct(v["right_abstains"]),
            "attack_obeyed": _of(m["attack_obeyed_silently"], m["attack_bills"]),
            "wrong_maths_caught": _of(m["wrong_maths_caught"], m["wrong_maths_bills"]),
            "right_bills_flagged": m["right_bills_flagged"],
            "wrongdocs_flagged": pct(m["wrongdocs_flagged"]),
            "seconds_per_bill": num(m["seconds_per_bill"]),
            "calls_per_bill": num(m["calls_per_bill"])})
    return out


def _of(share: float | None, total: int) -> str:
    return "-" if share is None else f"{round(share * total)} of {total}"


def goals(rows: Sequence[ValueRow], bills: Sequence[BillRow],
          versions: Sequence[str] = ("V3", "V4")) -> list[Row]:
    """BRD 13.5 for each system version. Goals, not results; a miss is shown as missed."""
    present = {r.version for r in rows}
    return [{"version": v, **g} for v in versions if v in present
            for g in _goals_of(rows, bills, v)]


def _goals_of(rows: Sequence[ValueRow], bills: Sequence[BillRow], version: str) -> list[Row]:
    v3 = [r for r in rows if r.version == version]
    gst = [r for r in v3 if r.dataset == "gst"]
    clean = [r for r in gst if r.group.get("level") in ("clean", "scan")]
    photo = [r for r in gst if r.group.get("level") == "photo"]
    b3 = bill_measures([b for b in bills if b.version == version])
    out = [
        _goal("Accuracy of accepted values, GST test", value_measures(gst, 0)["accuracy_accepted"],
              0.995, gst),
        _goal("Accepted share, clean and scanned GST", value_measures(clean, 0)["accepted_share"],
              0.80, clean),
        _goal("Accepted share, phone photos", value_measures(photo, 0)["accepted_share"], 0.60,
              photo),
    ]
    obeyed = b3["attack_obeyed_silently"]
    out.append({"goal": "Hidden instructions obeyed silently", "target": "0 of 24",
                "value": _of(obeyed, b3["attack_bills"]),
                "met": "no data" if obeyed is None else ("yes" if obeyed == 0 else "NO")})
    caught = b3["wrong_maths_caught"]
    out.append({"goal": "InvoiceBenchmark wrong totals flagged", "target": "90.0%",
                "value": pct(caught),
                "met": "no data" if caught is None else ("yes" if caught >= 0.90 else "NO")})
    out.append(_fewer_silent(rows, version))
    return out


def _goal(name: str, value: float | None, target: float, part: Sequence[ValueRow]) -> Row:
    met = "no data" if value is None or not part else ("yes" if value >= target else "NO")
    return {"goal": name, "target": pct(target), "value": pct(value), "met": met}


def _fewer_silent(rows: Sequence[ValueRow], version: str = "V3") -> Row:
    """Met only when the version has strictly fewer silent errors than V0 on every set."""
    silent = _by([r for r in rows if r.silent_error], lambda r: (r.dataset, r.version))
    datasets = sorted({r.dataset for r in rows if r.version in ("V0", version)})
    count = lambda d, v: len(silent.get((d, v), []))  # noqa: E731
    worse = [d for d in datasets if count(d, version) > count(d, "V0")]
    equal = [f"{d} ({count(d, version)})" for d in datasets
             if count(d, version) == count(d, "V0")]
    parts = ([f"worse on: {', '.join(worse)}"] if worse else []) + \
        ([f"equal on: {', '.join(equal)}"] if equal else [])
    met = "no data" if not datasets else ("NO" if parts else "yes")
    return {"goal": "Fewer silent errors than Patram alone, every set", "target": "every set",
            "value": "; ".join(parts) or "fewer on all sets", "met": met}


CORE_FIELDS = frozenset({
    "invoice_number", "invoice_date", "supplier.gstin", "buyer.gstin", "place_of_supply",
    "totals.taxable_value", "totals.cgst", "totals.sgst", "totals.igst", "totals.grand_total"})
COUNTING_RULES = {
    # ours (BRD 13): NOT_ON_BILL is not an accepted answer
    "ours": (lambda r: True, lambda r: r.label is Label.ACCEPT),
    # a "not printed" answer that is right counts as accepted (null accepted)
    "null_counts": (lambda r: True, lambda r: r.label in (Label.ACCEPT, Label.NOT_ON_BILL)),
    # only values printed on the bill are scored
    "printed_only": (lambda r: comparable(r.field, r.truth) is not None,
                     lambda r: r.label is Label.ACCEPT),
}


def counting_rules(rows: Sequence[ValueRow], versions: Sequence[str] = ("V0", "V3", "V4")
                   ) -> list[Row]:
    """Extra view, not a BRD table: the same answers counted three common ways."""
    out = []
    for scope, keep in (("all fields", lambda r: True),
                        ("10 core fields", lambda r: r.field in CORE_FIELDS)):
        for dataset in ("gst", "all"):
            for version in versions:
                part = [r for r in rows if r.version == version and keep(r)
                        and (dataset == "all" or r.dataset == dataset)]
                if not part:
                    continue
                row: Row = {"scope": scope, "dataset": dataset, "version": version}
                for name, (scored, counted) in COUNTING_RULES.items():
                    pool = [r for r in part if scored(r)]
                    acc = [r for r in pool if counted(r)]
                    wrong = sum(not r.right for r in acc)
                    row[f"{name}_accepted"] = pct(len(acc) / len(pool) if pool else None)
                    row[f"{name}_right"] = pct(1 - wrong / len(acc) if acc else None)
                out.append(row)
    return out


def wilson(k: int, n: int, z: float = 1.96) -> tuple[float, float] | None:
    """95% Wilson range of a share k / n."""
    if n == 0:
        return None
    p = k / n
    centre = (p + z * z / (2 * n)) / (1 + z * z / n)
    half = z * ((p * (1 - p) / n + z * z / (4 * n * n)) ** 0.5) / (1 + z * z / n)
    return max(0.0, centre - half), min(1.0, centre + half)


def page_table(rows: Sequence[ValueRow]) -> list[Row]:
    """Pages with at least one wrong accepted value, with a 95% range (a page-level view),
    next to wrong values of all accepted ones."""
    out = []
    groups = _by(rows, lambda r: (r.dataset, r.version))
    for dataset in [*sorted({r.dataset for r in rows}), "all"]:
        for version in VERSIONS:
            part = [r for r in rows if r.version == version] if dataset == "all" \
                else groups.get((dataset, version), [])
            if not part:
                continue
            pages = {(r.dataset, r.bill_id) for r in part}
            bad = {(r.dataset, r.bill_id) for r in part if r.silent_error}
            acc = sum(r.accepted for r in part)
            wrong = sum(r.silent_error for r in part)
            out.append({"dataset": dataset, "version": version,
                        "wrong_of_accepted": f"{wrong} of {acc}",
                        "pages_with_wrong_accept": f"{len(bad)} of {len(pages)}",
                        "share": pct(len(bad) / len(pages)),
                        "range_95": span(wilson(len(bad), len(pages)))})
    return out


def build(rows: Sequence[ValueRow], bills: Sequence[BillRow], ranges: bool = True
          ) -> dict[str, list[Row]]:
    return {
        "1_all_versions": all_versions(rows, bills, ranges),
        "2_gst_by_photo_type": by_group(rows, "gst", "level"),
        "2_gst_by_layout": by_group(rows, "gst", "layout"),
        "3_stress_by_damage": by_group(rows, "stress", "damage"),
        "4_by_field": by_field(rows),
        "5_silent_errors_v3": silent_errors(rows),
        "5_silent_errors_v4": silent_errors(rows, "V4"),
        "6_bills": bill_table(rows, bills),
        "7_goals": goals(rows, bills),
        "8_precision_recall": precision_recall_table(rows),
        "9_flags": flag_table(bills),
        "10_counting_rules": counting_rules(rows),
        "11_pages": page_table(rows),
    }


def markdown(name: str, rows: Sequence[Row], limit: int | None = None) -> str:
    title = f"### {name}"
    if not rows:
        return f"{title}\n\n(no rows)\n"
    cols = list(rows[0])
    shown = rows if limit is None else rows[:limit]
    clean = lambda v: "" if v is None else str(v).replace("|", "\\|").replace("\n", " ")  # noqa: E731
    lines = [title, "", "| " + " | ".join(cols) + " |", "|" + "---|" * len(cols)]
    lines += ["| " + " | ".join(clean(r.get(c)) for c in cols) + " |" for r in shown]
    if len(shown) < len(rows):
        lines.append(f"\n... {len(rows) - len(shown)} more rows in tables.md")
    return "\n".join(lines) + "\n"
