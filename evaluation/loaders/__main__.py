"""Print the first bills of a set with their mapped answers (P5 finish line).

    python -m evaluation.loaders gst [--count 3] [--split test]
    python -m evaluation.loaders all
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from evaluation.loaders import LOADERS, TEST_SPLIT, describe, load
from evaluation.loaders.base import DATA_DIR


def show(name: str, count: int, split: str | None, root: Path = DATA_DIR) -> bool:
    kwargs = {"limit": count, "root": root}
    chosen = split or TEST_SPLIT[name]
    if chosen:
        kwargs["split"] = chosen
    try:
        bills = list(load(name, **kwargs))
    except FileNotFoundError as err:
        print(f"== {name}: {err}")
        return False
    print(f"== {name}: {len(bills)} bill(s)")
    for bill in bills:
        print(describe(bill))
    return bool(bills)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Print bills with mapped answers")
    parser.add_argument("set", choices=[*LOADERS, "all"])
    parser.add_argument("--count", type=int, default=3)
    parser.add_argument("--split", default=None)
    parser.add_argument("--root", type=Path, default=DATA_DIR)
    args = parser.parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):  # Hindi and Kannada names on a Windows pipe
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    names = list(LOADERS) if args.set == "all" else [args.set]
    results = [show(n, args.count, args.split, args.root) for n in names]
    return 0 if all(results) else 1


if __name__ == "__main__":
    sys.exit(main())
