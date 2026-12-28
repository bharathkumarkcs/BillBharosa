"""Patram's own confidence at the same accepted share as BillBharosa (matched baseline).

    python scripts/matched_baseline.py results/final_v4

For each set and for V3 and V4 it takes V0 (Patram read once), keeps the values with the
highest token confidence (`score` = 100 x lowest token probability) until it has accepted
as many values as the system did, and counts the wrong ones among them. This answers:
"could a confidence cut on one Patram read do as well?" It reads per_value.csv only and
writes matched.md next to it. Ties at the cut are broken by file order.
"""

from __future__ import annotations

import argparse
import csv
import sys
from collections import defaultdict
from pathlib import Path

SYSTEMS = ("V3", "V4")


def load(folder: Path) -> dict[str, list[dict]]:
    by_version: dict[str, list[dict]] = defaultdict(list)
    with (folder / "per_value.csv").open(encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f):
            by_version[row["version"]].append(row)
    return by_version


def matched(v0: list[dict], accepted: int) -> tuple[int, float | None]:
    """Wrong values among the `accepted` most confident V0 readings, and the cut score."""
    readable = [r for r in v0 if r["predicted"] and r["score"]]
    readable.sort(key=lambda r: -float(r["score"]))
    top = readable[:accepted]
    wrong = sum(1 for r in top if r["right"] != "True")
    return wrong, (float(top[-1]["score"]) if top else None)


def rows_for(by_version: dict[str, list[dict]]) -> list[dict]:
    datasets = sorted({r["dataset"] for r in by_version["V0"]}) + ["all"]
    out = []
    for system in SYSTEMS:
        if system not in by_version:
            continue
        for ds in datasets:
            pick = (lambda r: True) if ds == "all" else (lambda r, d=ds: r["dataset"] == d)
            sys_rows = [r for r in by_version[system] if pick(r)]
            v0 = [r for r in by_version["V0"] if pick(r)]
            acc = [r for r in sys_rows if r["label"] == "ACCEPT"]
            if not acc:
                continue
            wrong_sys = sum(1 for r in acc if r["right"] != "True")
            wrong_v0, cut = matched(v0, len(acc))
            out.append({"set": ds, "system": system, "values": len(sys_rows),
                        "accepted": len(acc), "accepted_share": f"{len(acc) / len(sys_rows):.1%}",
                        "system_wrong": wrong_sys, "patram_confidence_wrong": wrong_v0,
                        "confidence_cut": "-" if cut is None else f"{cut:.2f}"})
    return out


def markdown(rows: list[dict]) -> str:
    cols = list(rows[0]) if rows else []
    lines = ["# Matched baseline: Patram's own confidence at the same accepted share", "",
             "Same values, same number accepted. Fewer wrong is better.", "",
             "| " + " | ".join(cols) + " |", "|" + "---|" * len(cols)]
    lines += ["| " + " | ".join(str(r[c]) for c in cols) + " |" for r in rows]
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("folder", type=Path)
    args = parser.parse_args(argv)
    if not (args.folder / "per_value.csv").exists():
        print(f"{args.folder / 'per_value.csv'} not found", file=sys.stderr)
        return 1
    text = markdown(rows_for(load(args.folder)))
    (args.folder / "matched.md").write_text(text, encoding="utf-8", newline="\n")
    print(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
