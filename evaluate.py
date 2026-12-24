"""Runs the tests of BRD 13, prints the tables and saves them under results/<run>/.

    python evaluate.py --mode full
    python evaluate.py --mode quick
    python evaluate.py --mode full --backend cache_only
    python evaluate.py --sets gst,attack,invoicebench,sroie,cord,stress,wrongdocs
    python evaluate.py --mode quick --backend cache_only --sets samples

`quick` uses 5 bills from each set. `cache_only` repeats the numbers from saved Patram
answers without a GPU. `--split tune` uses the tuning parts of BRD 12.2 (P7 only).
Numbers from the mock reader only test the code; they are never results.
"""

from __future__ import annotations

import argparse
import sys
from datetime import UTC, date, datetime
from pathlib import Path

from core import config
from core.readers import BACKENDS, ReaderUnavailable, make_reader
from core.schema import APP_VERSION, PROMPTS_VERSION, RULES_VERSION
from evaluation import charts, output, runner, tables
from evaluation.loaders import BRD_SETS, LOADERS, TEST_SPLIT, TUNE_SPLIT, EvalBill, load
from evaluation.loaders.base import DATA_DIR

TODAY = date(2026, 12, 31)  # BRD 13.6 rule 5
QUICK_BILLS = 5
TUNE_BILLS = {"gst": 200, "sroie": 50, "cord": 50}  # BRD 12.2
EXIT_OK, EXIT_PATRAM = 0, 3
MOCK_NOTE = "Mock reader: these numbers only test the code. They are not results."


def parse_args(argv: list[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run the BillBharosa tests (BRD 13)")
    parser.add_argument("--mode", choices=("full", "quick"), default="full")
    parser.add_argument("--backend", choices=BACKENDS, default=None,
                        help="default: READER_BACKEND from .env")
    parser.add_argument("--sets", default=",".join(BRD_SETS),
                        help=f"comma list from: {', '.join(LOADERS)}")
    parser.add_argument("--split", choices=("test", "tune"), default="test")
    parser.add_argument("--pass-mark", type=float, default=None)
    parser.add_argument("--run-name", default=None)
    parser.add_argument("--data-dir", type=Path, default=DATA_DIR)
    parser.add_argument("--results-dir", type=Path, default=config.ROOT / "results")
    args = parser.parse_args(argv)
    args.sets = [s.strip() for s in args.sets.split(",") if s.strip()]
    unknown = [s for s in args.sets if s not in LOADERS]
    if unknown:
        parser.error(f"unknown set(s): {', '.join(unknown)}")
    return args


def collect(args: argparse.Namespace) -> tuple[list[EvalBill], dict[str, int], list[str]]:
    bills: list[EvalBill] = []
    counts: dict[str, int] = {}
    notes: list[str] = []
    for name in args.sets:
        split = (TUNE_SPLIT if args.split == "tune" else TEST_SPLIT).get(name)
        if args.split == "tune" and split is None:
            notes.append(f"{name}: skipped, it is never used for tuning (BRD 12.2).")
            continue
        limit = QUICK_BILLS if args.mode == "quick" else \
            TUNE_BILLS.get(name) if args.split == "tune" else None
        kwargs = {"root": args.data_dir, "limit": limit, **({"split": split} if split else {})}
        try:
            part = list(load(name, **kwargs))
        except FileNotFoundError as err:
            notes.append(f"{name}: skipped. {err}")
            continue
        counts[name] = len(part)
        bills += part
    return bills, counts, notes


def _progress(total: int):
    def show(n: int, run: runner.BillRun) -> None:
        state = run.error or (run.reads.decision.state.value if run.reads else "?")
        print(f"  [{n}/{total}] {run.bill.dataset} {run.bill.bill_id}: {state} "
              f"({run.seconds:.1f} s, {run.calls} calls)", flush=True)
    return show


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    settings = config.load_settings()
    pass_mark = config.load_pass_mark() if args.pass_mark is None else args.pass_mark
    backend = args.backend or config.load_env().reader_backend
    stamp = datetime.now(UTC)
    run_id = args.run_name or f"{stamp:%Y-%m-%d_%H%M%S}_{args.mode}_{backend}"
    bills, counts, notes = collect(args)
    if backend == "mock":
        notes.insert(0, MOCK_NOTE)
    print(f"Run {run_id}: {len(bills)} bills, backend {backend}, pass mark {pass_mark}")
    for note in notes:
        print(f"  note: {note}")
    try:
        runs = runner.read_all(bills, make_reader(backend), settings, pass_mark, TODAY,
                               _progress(len(bills)))
    except ReaderUnavailable as err:
        print(f"Stopped: {err}")
        return EXIT_PATRAM
    failed = [r for r in runs if r.error]
    if failed:
        notes.append(f"{len(failed)} bill(s) could not be read and count as nothing accepted; "
                     f"first: {failed[0].bill.bill_id}: {failed[0].error}")
    values, bill_rows = runner.score_all(runs, pass_mark, settings, TODAY)
    built = tables.build(values, bill_rows)
    folder = args.results_dir / run_id
    folder.mkdir(parents=True, exist_ok=True)
    lines = runner.tradeoff(runs, settings, TODAY)
    charts.tradeoff_chart(lines, folder / "tradeoff.png", f"Trade-off, run {run_id}",
                          MOCK_NOTE if backend == "mock" else "")
    summary = {
        "run_id": run_id, "created_at": stamp.isoformat(timespec="seconds"), "mode": args.mode,
        "backend": backend, "versions": {"app": APP_VERSION, "prompts": PROMPTS_VERSION,
                                         "rules": RULES_VERSION, "pass_mark": pass_mark},
        "notes": notes, "tradeoff_chart": "tradeoff.png", "tables": built,
        "tradeoff": lines, "failures": [dict(r) for r in built["5_silent_errors_v3"]],
    }
    info = output.run_info(run_id, vars(args), pass_mark, TODAY, counts)
    output.write_run(folder, info, summary, values, built, runs)
    for name, rows in built.items():
        limit = tables.SILENT_SHOWN if name.startswith("5_") else None
        print("\n" + tables.markdown(name, rows, limit))
    for note in notes:
        print(f"note: {note}")
    print(f"Saved in {folder}")
    return EXIT_OK


if __name__ == "__main__":
    raise SystemExit(main())
