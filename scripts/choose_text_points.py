"""Chooses the V4 no-rule points for text values on the tune split (DECISIONS D-087).

    python scripts/choose_text_points.py            print the V4 line, change nothing
    python scripts/choose_text_points.py --write    also save it in config/settings.yaml

It replays the tune split with cache_only at the current pass mark and tries text no-rule
points from 10 (V3) to 30. More points accept more text values, so it keeps the highest
number whose V4 accepted values are at least 99.5% right (the BRD 8.4 target). Never run it
on a test split.
"""

from __future__ import annotations

import argparse
import re
import sys
from collections.abc import Sequence
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from core import config  # noqa: E402
from scripts.choose_pass_mark import TARGET, TUNE_SETS, missing_answers  # noqa: E402

CANDIDATES = tuple(range(10, 31))


def with_text_points(settings: config.Settings, points: float) -> config.Settings:
    new_points = settings.points.model_copy(update={"no_rule_text": float(points)})
    return settings.model_copy(update={"points": new_points})


def choose(lines: Sequence[tuple[int, dict]], target: float = TARGET) -> tuple[int, dict] | None:
    """The highest points whose accuracy reaches the target, or None."""
    good = [(p, pt) for p, pt in lines if pt["accuracy"] is not None and pt["accuracy"] >= target]
    return max(good, key=lambda x: x[0]) if good else None


def write_points(path: Path, points: int, note: str) -> None:
    text = path.read_text(encoding="utf-8")
    entry = f"no_rule_text: {points}"
    text, n = re.subn(r"no_rule_text: [0-9.]+", entry, text)
    if n == 0:
        text = text.replace("confidence: 20}", f"confidence: 20, {entry}}}", 1)
    text = re.sub(r"\n# V4 text points:.*", "", text)
    text = text.rstrip("\n") + f"\n# V4 text points: {note}\n"
    path.write_text(text, encoding="utf-8", newline="\n")


def main(argv: list[str] | None = None) -> int:
    import evaluate
    from core.readers import make_reader
    from evaluation import runner

    parser = argparse.ArgumentParser(description="Choose the V4 text no-rule points")
    parser.add_argument("--write", action="store_true", help="save it in settings.yaml")
    args = parser.parse_args(argv)
    mark = config.load_pass_mark()
    bills = evaluate.Collection(evaluate.parse_args(
        ["--backend", "cache_only", "--split", "tune", "--sets", TUNE_SETS]))
    settings = config.load_settings()
    runs = runner.read_all(bills, make_reader("cache_only"), settings, mark, evaluate.TODAY)
    if not runs or missing_answers(runs):
        print("Some tune bills have no saved answers; nothing is chosen.")
        return 1
    lines = []
    for points in CANDIDATES:
        line = runner.tradeoff(runs, with_text_points(settings, points), evaluate.TODAY,
                               (mark,), ("V4",))["V4"][0]
        lines.append((points, line))
        print(f"  text points {points:>2}: accepted {line['accepted_share']:.4f}, "
              f"right {line['accuracy']:.4f}")
    best = choose(lines)
    if best is None:
        print(f"No value reaches {TARGET:.1%}; nothing is saved.")
        return 2
    points, line = best
    note = (f"chosen on tune split {dict(bills.counts)} by scripts/choose_text_points.py: "
            f"V4 accepted {line['accepted_share']:.3f}, right {line['accuracy']:.4f}")
    print(f"Text points {points}: {note}")
    if args.write:
        write_points(config.ROOT / "config" / "settings.yaml", points, note)
        print("Saved in config/settings.yaml.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
