"""Chooses the pass mark on the tune split from saved Patram answers (BRD 8.4).

    python scripts/choose_pass_mark.py            print the V3 line, change nothing
    python scripts/choose_pass_mark.py --write    also save it in config/thresholds.yaml

It replays the tune split with cache_only, tries every pass mark from 0 to 100 for V3, and
picks the lowest mark where at least 99.5% of accepted values are right. The item and total
zoom reads depend on the pass mark (asked only for values below it). The curve replays at the
mark the zoom reads were listed with (`--zoom-mark`, default: the current one); the chosen mark
is then replayed at exactly that mark and kept only if it still reaches 99.5%, else the next
mark up is tried. A mark above the zoom mark needs its extra zoom reads listed and loaded first. Never run it on a
test split: the mark must not change after looking at test results (BRD 8.4 rule 5).
"""

from __future__ import annotations

import argparse
import subprocess
import sys
from collections.abc import Sequence
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from core import config  # noqa: E402
from core.schema import APP_VERSION  # noqa: E402
from evaluation.loaders import TUNE_SPLIT  # noqa: E402

TARGET = 0.995  # BRD 8.4 rule 3
MARKS = tuple(range(0, 101))  # BRD 8.4 rule 2
TUNE_SETS = ",".join(sorted(TUNE_SPLIT))


def choose(points: Sequence[dict], target: float = TARGET) -> float | None:
    """The lowest pass mark whose accepted values are at least `target` right, or None."""
    for point in sorted(points, key=lambda p: p["pass_mark"]):
        if point["accuracy"] is not None and point["accuracy"] >= target:
            return point["pass_mark"]
    return None


def thresholds_text(mark: float, chosen_on: date, code_version: str, note: str) -> str:
    return ("# BRD section 8.4. Chosen on the tune split only by scripts/choose_pass_mark.py;\n"
            "# do not change it after looking at a test split.\n"
            f"pass_mark: {mark:g}\n"
            f"chosen_on: {chosen_on.isoformat()}\n"
            f"code_version: {code_version}\n"
            f"# {note}\n")


def code_version() -> str:
    try:
        head = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=ROOT, text=True,
                              capture_output=True, check=True).stdout.strip()
    except (OSError, subprocess.CalledProcessError):
        head = "unknown"
    return f"{APP_VERSION}+{head}"


REFUSED = "FileNotAllowed"  # refused at intake (S05, e.g. over 10 MB): never asks Patram


def missing_answers(runs) -> int:
    """Bills that failed for a reason other than an intake refusal, i.e. a missing answer."""
    return sum(1 for r in runs if r.error and not str(r.error).startswith(REFUSED))


def exact_mark(candidate, zoom_mark, runs, bills, settings):
    """The curve above reuses the zoom reads asked at `zoom_mark`, but a lower mark asks for
    fewer zoom reads (core/decide.zoom_parts_needed). So each candidate from the curve's
    choice upward is replayed at its own mark (its zoom reads are a subset, already saved)
    and accepted only when that exact replay reaches the target (review, 2026-12-24)."""
    import evaluate
    from core.readers import make_reader
    from evaluation import runner

    for mark in range(int(candidate), int(zoom_mark) + 1):
        exact = runs if mark == zoom_mark else runner.read_all(
            bills, make_reader("cache_only"), settings, float(mark), evaluate.TODAY)
        if missing_answers(exact):
            continue
        point = runner.tradeoff(exact, settings, evaluate.TODAY, (mark,), ("V3",))["V3"][0]
        print(f"  exact replay at {mark}: accepted {point['accepted_share']}, "
              f"right {point['accuracy']}")
        if point["accuracy"] is not None and point["accuracy"] >= TARGET:
            return mark, point
    return None, None


def main(argv: list[str] | None = None) -> int:
    import evaluate
    from core.readers import make_reader
    from evaluation import runner

    parser = argparse.ArgumentParser(description="Choose the pass mark (BRD 8.4)")
    parser.add_argument("--write", action="store_true", help="save it in thresholds.yaml")
    parser.add_argument("--config-dir", type=Path, default=config.ROOT / "config")
    parser.add_argument("--zoom-mark", type=float, default=None,
                        help="pass mark the zoom reads were listed with (default: current)")
    args = parser.parse_args(argv)
    zoom_mark = config.load_pass_mark() if args.zoom_mark is None else args.zoom_mark
    eval_args = evaluate.parse_args(["--backend", "cache_only", "--split", "tune",
                                     "--sets", TUNE_SETS])
    bills = evaluate.Collection(eval_args)
    settings = config.load_settings()
    runs = runner.read_all(bills, make_reader("cache_only"), settings, zoom_mark,
                           evaluate.TODAY)
    failed = missing_answers(runs)
    if not runs or failed:
        print(f"{len(runs)} bills read, {failed} without saved answers: load every tune "
              f"answer first (evaluate.py --split tune --list-missing).")
        return 1
    points = runner.tradeoff(runs, settings, evaluate.TODAY, MARKS, ("V3",))["V3"]
    for p in points:
        shown = p["pass_mark"] % 5 == 0 or p["pass_mark"] > 90
        if shown and p["accepted_share"] is not None:
            acc = "-" if p["accuracy"] is None else f"{p['accuracy']:.4f}"
            print(f"  mark {p['pass_mark']:>3}: accepted {p['accepted_share']:.3f}, "
                  f"right {acc}")
    candidate = choose(points)
    if candidate is None:
        print(f"No pass mark reaches {TARGET:.1%}; thresholds.yaml is not changed.")
        return 2
    if candidate > zoom_mark:
        print(f"Mark {candidate} is above {zoom_mark:g}, where the zoom reads were listed. List "
              f"them again with --pass-mark {candidate}, load them, and run this again with "
              f"--zoom-mark {candidate}. Nothing is saved.")
        return 3
    mark, chosen = exact_mark(candidate, zoom_mark, runs, bills, settings)
    if mark is None:
        print("No mark up to the zoom mark reaches the target when replayed exactly; "
              "thresholds.yaml is not changed.")
        return 2
    note = (f"tune split {dict(bills.counts)}: V3 accepted {chosen['accepted_share']:.3f}, "
            f"right {chosen['accuracy']:.4f} (replayed at this mark)")
    print(f"Pass mark {mark}: {note}")
    if args.write:
        path = args.config_dir / "thresholds.yaml"
        path.write_text(thresholds_text(mark, date.today(), code_version(), note),
                        encoding="utf-8", newline="\n")
        print(f"Saved in {path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
