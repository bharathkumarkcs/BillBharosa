"""Runs the tests of BRD 13, prints the tables and saves them under results/<run>/.

    python evaluate.py --mode full
    python evaluate.py --mode quick
    python evaluate.py --mode full --backend cache_only
    python evaluate.py --sets gst,attack,invoicebench,sroie,cord,stress,wrongdocs
    python evaluate.py --mode quick --backend cache_only --sets samples
    python evaluate.py --backend cache_only --list-missing kaggle/missing.json

`quick` uses 5 bills from each set. `cache_only` repeats the numbers from saved Patram
answers without a GPU. `--split tune` uses the tuning parts of BRD 12.2 (P7 only).
Numbers from the mock reader only test the code; they are never results.
"""

from __future__ import annotations

import argparse
import pickle
import sys
from datetime import UTC, date, datetime
from collections.abc import Iterator
from pathlib import Path

from core import config
from core.readers import BACKENDS, ReaderUnavailable, make_reader
from core.schema import APP_VERSION, PROMPTS_VERSION, RULES_VERSION
from evaluation import charts, missing, output, runner, tables
from evaluation.loaders import (BRD_SETS, FRESH_SPLIT, LOADERS, TEST_SPLIT, TUNE_SPLIT, EvalBill,
                                fresh_ids, load)
from evaluation.loaders.base import DATA_DIR

TODAY = date(2026, 12, 31)  # BRD 13.6 rule 5
QUICK_BILLS = 5
TUNE_BILLS = {"gst": 200, "sroie": 50, "cord": 50}  # BRD 12.2
EXIT_OK, EXIT_PATRAM, EXIT_NO_BILLS = 0, 3, 4  # 2 is argparse's usage error
MOCK_NOTE = "Mock reader: these numbers only test the code. They are not results."
PARTIAL_NOTE = ("Run without the item and total zoom reads: V0, V1 and V2 are complete; "
                "V3 is partial (not the full system).")


def parse_args(argv: list[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Run the BillBharosa tests (BRD 13)")
    parser.add_argument("--mode", choices=("full", "quick"), default="full")
    parser.add_argument("--backend", choices=BACKENDS, default=None,
                        help="default: READER_BACKEND from .env")
    parser.add_argument("--sets", default=",".join(BRD_SETS),
                        help=f"comma list from: {', '.join(LOADERS)}")
    parser.add_argument("--split", choices=("test", "tune", "fresh"), default="test",
                        help="fresh: the prospective bills in config/fresh_split.json (D-098)")
    parser.add_argument("--pass-mark", type=float, default=None)
    parser.add_argument("--no-zoom-parts", action="store_true",
                        help="skip the item and total zoom reads (to replay saved answers "
                             "that lack them); V3 is then partial")
    parser.add_argument("--run-name", default=None)
    parser.add_argument("--list-missing", type=Path, default=None, metavar="FILE",
                        help="with cache_only: write the Patram calls that have no saved "
                             "answer to FILE (for the Kaggle notebook) and save no results")
    parser.add_argument("--save-runs", type=Path, default=None, metavar="FILE",
                        help="also save every bill's reads (pickle) so the versions can be "
                             "scored again without the images")
    parser.add_argument("--data-dir", type=Path, default=DATA_DIR)
    parser.add_argument("--results-dir", type=Path, default=config.ROOT / "results")
    args = parser.parse_args(argv)
    args.sets = [s.strip() for s in args.sets.split(",") if s.strip()]
    if args.list_missing and args.backend != "cache_only":
        parser.error("--list-missing needs --backend cache_only")
    unknown = [s for s in args.sets if s not in LOADERS]
    if unknown:
        parser.error(f"unknown set(s): {', '.join(unknown)}")
    return args


class Collection:
    """The bills of the chosen sets, streamed one at a time (images are not all held)."""

    def __init__(self, args: argparse.Namespace) -> None:
        self.args = args
        self.counts: dict[str, int] = {}
        self.notes: list[str] = []
        self.fresh = fresh_ids() if args.split == "fresh" else {}

    def _plan(self, name: str) -> dict | None:
        args = self.args
        if args.split == "fresh":
            if name not in FRESH_SPLIT or name not in self.fresh:
                self.notes.append(f"{name}: skipped, it has no prospective bills (D-098).")
                return None
            limit = QUICK_BILLS if args.mode == "quick" else None
            return {"root": args.data_dir, "limit": None, "split": FRESH_SPLIT[name],
                    "only": self.fresh[name], "quick": limit}
        split = (TUNE_SPLIT if args.split == "tune" else TEST_SPLIT).get(name)
        if args.split == "tune" and split is None:
            self.notes.append(f"{name}: skipped, it is never used for tuning (BRD 12.2).")
            return None
        limit = QUICK_BILLS if args.mode == "quick" else \
            TUNE_BILLS.get(name) if args.split == "tune" else None
        return {"root": args.data_dir, "limit": limit, **({"split": split} if split else {})}

    def __iter__(self) -> Iterator[EvalBill]:
        for name in self.args.sets:
            kwargs = self._plan(name)
            if kwargs is None:
                continue
            only = kwargs.pop("only", None)
            quick = kwargs.pop("quick", None)
            try:
                for bill in load(name, **kwargs):
                    if only is not None and bill.bill_id not in only:
                        continue
                    if quick is not None and self.counts.get(name, 0) >= quick:
                        break
                    self.counts[name] = self.counts.get(name, 0) + 1
                    yield bill
            except (OSError, ValueError, KeyError) as err:
                # A bad row must not lose the bills already read by Patram.
                done = self.counts.get(name, 0)
                self.notes.append(f"{name}: skipped. {err}" if not done else
                                  f"{name}: stopped after {done} bills (partial set). "
                                  f"{type(err).__name__}: {err}")


def _progress(n: int, run: runner.BillRun) -> None:
    state = run.error or (run.reads.decision.state.value if run.reads else "?")
    print(f"  [{n}] {run.bill.dataset} {run.bill.bill_id}: {state} "
          f"({run.seconds:.1f} s, {run.calls} calls)", flush=True)


def finish(args: argparse.Namespace, run_id: str, stamp: datetime, backend: str,
           pass_mark: float, runs: list[runner.BillRun], bills: Collection) -> Path:
    """Count, build the tables and chart, save every file and print the tables."""
    settings = config.load_settings()
    notes = ([MOCK_NOTE] if backend == "mock" else []) + \
        ([PARTIAL_NOTE] if args.no_zoom_parts else []) + bills.notes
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
        "failures_v4": [dict(r) for r in built.get("5_silent_errors_v4", [])],
    }
    info = output.run_info(run_id, vars(args), pass_mark, TODAY, bills.counts, backend,
                           (m for r in runs for m in r.models))
    output.write_run(folder, info, summary, values, built, runs)
    for name, rows in built.items():
        limit = tables.SILENT_SHOWN if name.startswith("5_") else None
        print("\n" + tables.markdown(name, rows, limit))
    for note in notes:
        print(f"note: {note}")
    return folder


def list_missing(args: argparse.Namespace, bills: Collection, pass_mark: float) -> int:
    """Run the pipeline on saved answers, note every missing call, save no results."""
    from core.readers import CACHE_MODEL

    recorder = missing.MissingRecorder(make_reader("cache_only"), CACHE_MODEL)

    def tracked() -> Iterator[EvalBill]:
        for bill in bills:
            recorder.bill = bill
            yield bill

    runs = runner.read_all(tracked(), recorder, config.load_settings(), pass_mark, TODAY,
                           zoom_parts=not args.no_zoom_parts)
    for note in bills.notes:
        print(f"note: {note}")
    if not runs:
        print("No bill was loaded, so nothing was listed. Download the sets first.")
        return EXIT_NO_BILLS
    run_args = {"sets": args.sets, "split": args.split, "mode": args.mode,
                "pass_mark": pass_mark, "zoom_parts": not args.no_zoom_parts}
    data = missing.write_list(args.list_missing, recorder, run_args)
    print(f"{len(runs)} bills, {data['bills']} with missing answers, "
          f"{len(data['calls'])} calls: {data['counts']}")
    print(f"Saved the list in {args.list_missing}")
    return EXIT_OK


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    pass_mark = config.load_pass_mark() if args.pass_mark is None else args.pass_mark
    backend = args.backend or config.load_env().reader_backend
    stamp = datetime.now(UTC)
    run_id = args.run_name or f"{stamp:%Y-%m-%d_%H%M%S}_{args.mode}_{backend}"
    bills = Collection(args)
    if args.list_missing:
        return list_missing(args, bills, pass_mark)
    print(f"Run {run_id}: sets {', '.join(args.sets)}, backend {backend}, pass mark {pass_mark}")
    if backend == "mock":
        print(f"  note: {MOCK_NOTE}")
    try:
        runs = runner.read_all(bills, make_reader(backend), config.load_settings(), pass_mark,
                               TODAY, _progress, zoom_parts=not args.no_zoom_parts)
    except ReaderUnavailable as err:
        print(f"Stopped: {err}")
        return EXIT_PATRAM
    if not runs:
        for note in bills.notes:
            print(f"note: {note}")
        print("No bill was loaded, so nothing was saved. Download the sets first.")
        return EXIT_NO_BILLS
    if args.save_runs:
        args.save_runs.parent.mkdir(parents=True, exist_ok=True)
        with args.save_runs.open("wb") as fh:
            pickle.dump(runs, fh, protocol=pickle.HIGHEST_PROTOCOL)
        print(f"Saved the reads of {len(runs)} bills in {args.save_runs}")
    folder = finish(args, run_id, stamp, backend, pass_mark, runs, bills)
    print(f"Saved in {folder}")
    return EXIT_OK


if __name__ == "__main__":
    config.use_env_file()
    raise SystemExit(main())
