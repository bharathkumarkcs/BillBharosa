"""Picks the prospective ("fresh") bills once and writes config/fresh_split.json (D-098).

The bills come from parts no Patram call and no rule choice ever used:
- gst:   the "train" part of the synthetic GST set (1,613 bills; test and tune use test/val),
- sroie: the "train" part after its first 50 rows (those 50 are the tune bills),
- cord:  the "validation" part after its first 50 rows (those 50 are the tune bills).
Inside each part the order is fixed by sha256(SALT + bill id), so nobody chooses bills by
hand; GST takes the same number of clean, scan and photo bills. The file is written before
any Patram answer for these bills exists, and the script refuses to overwrite it.

Usage: .venv\\Scripts\\python scripts\\make_fresh_split.py [--gst 90] [--sroie 30] [--cord 20]
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from evaluation.loaders import FRESH_FILE, FRESH_SPLIT, load  # noqa: E402

SALT = "billbharosa-fresh-2026-12-27"
TUNE_ROWS = {"sroie": 50, "cord": 50}  # evaluate.TUNE_BILLS: the first rows of these parts
LEVELS = ("clean", "scan", "photo")


def order(ids: list[str]) -> list[str]:
    return sorted(ids, key=lambda i: hashlib.sha256((SALT + i).encode("utf-8")).hexdigest())


def pick_gst(count: int) -> list[str]:
    per_level = {lvl: [] for lvl in LEVELS}
    for bill in load("gst", split=FRESH_SPLIT["gst"]):
        per_level[bill.meta.get("level", "clean")].append(bill.bill_id)
    share = count // len(LEVELS)
    return sorted(i for lvl in LEVELS for i in order(per_level[lvl])[:share])


def pick_public(name: str, count: int) -> list[str]:
    ids = [bill.bill_id for bill in load(name, split=FRESH_SPLIT[name])]
    return sorted(order(ids[TUNE_ROWS[name]:])[:count])


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--gst", type=int, default=90)
    parser.add_argument("--sroie", type=int, default=30)
    parser.add_argument("--cord", type=int, default=20)
    parser.add_argument("--out", type=Path, default=FRESH_FILE)
    args = parser.parse_args(argv)
    if args.out.exists():
        raise SystemExit(f"{args.out} exists: the prospective split is chosen only once")
    bills = {"gst": pick_gst(args.gst), "sroie": pick_public("sroie", args.sroie),
             "cord": pick_public("cord", args.cord)}
    data = {"made": datetime.now(timezone.utc).isoformat(timespec="seconds"), "salt": SALT,
            "rule": "sha256(salt + id) order; gst equal clean/scan/photo; sroie and cord "
                    "skip their first 50 rows (tune)",
            "parts": FRESH_SPLIT, "bills": bills}
    args.out.write_text(json.dumps(data, indent=1) + "\n", encoding="utf-8", newline="\n")
    print({k: len(v) for k, v in bills.items()}, "->", args.out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
