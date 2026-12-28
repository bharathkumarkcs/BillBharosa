"""The files of one run (BRD 13.6): run_info.json, summary.json, per_value.csv,
failures.csv, tables.md, tradeoff.png and failures/*.png. The summary.json layout is the
contract the results page reads (DECISIONS D-059)."""

from __future__ import annotations

import csv
import json
import os
import shutil
import subprocess
from collections.abc import Iterable, Mapping, Sequence
from datetime import UTC, date, datetime
from importlib import metadata
from pathlib import Path
from typing import Any

from core import config
from core.readers import CACHE_MODEL
from core.schema import APP_VERSION, PROMPTS_VERSION, RULES_VERSION
from evaluation.measures import ValueRow
from evaluation.runner import GROUP_KEYS, BillRun
from evaluation.tables import markdown

FORMULA_START = ("=", "+", "-", "@", "\t", "\r")
PACKAGES = ("pillow", "numpy", "opencv-python-headless", "pypdfium2", "pydantic", "rapidfuzz",
            "matplotlib", "pyarrow", "huggingface-hub")
VALUE_COLUMNS = ("version", "dataset", "bill_id", "field", "item_no", "truth", "predicted",
                 "label", "score", "right", "needed", *GROUP_KEYS)


def safe_cell(cell: Any) -> Any:
    """Text from a bill must not run as a spreadsheet formula."""
    if isinstance(cell, str) and cell.startswith(FORMULA_START):
        try:
            float(cell)
        except ValueError:
            return "'" + cell
    return cell


def _git(*args: str) -> str | None:
    try:
        done = subprocess.run(["git", *args], cwd=config.ROOT, capture_output=True, text=True,
                              timeout=20, check=False)
    except (OSError, subprocess.SubprocessError):
        return None
    return done.stdout.strip() if done.returncode == 0 else None


def gpu_name(backend: str) -> str:
    """The GPU that made the answers. Saved answers do not carry it: set GPU_NAME for them."""
    if os.environ.get("GPU_NAME"):
        return os.environ["GPU_NAME"]
    if backend == "mock":
        return "none (mock reader)"
    if backend == "cache_only":
        return "unknown: saved answers; set GPU_NAME to the GPU that made them"
    if shutil.which("nvidia-smi"):
        try:
            done = subprocess.run(["nvidia-smi", "--query-gpu=name", "--format=csv,noheader"],
                                  capture_output=True, text=True, timeout=20, check=False)
            if done.returncode == 0 and done.stdout.strip():
                return done.stdout.strip().splitlines()[0]
        except (OSError, subprocess.SubprocessError):
            pass
    return "unknown (no nvidia-smi here; the Patram server may have one)"


def _package_versions() -> dict[str, str]:
    out = {}
    for name in PACKAGES:
        try:
            out[name] = metadata.version(name)
        except metadata.PackageNotFoundError:
            out[name] = "not installed"
    return out


def run_info(run_id: str, args: Mapping[str, Any], pass_mark: float, today: date,
             counts: Mapping[str, int], backend: str, models: Iterable[str]) -> dict[str, Any]:
    """BRD 13.6 rule 2: code, model, prompt and dataset versions, pass mark, GPU and date."""
    dirty = _git("status", "--porcelain")
    versions_file = config.ROOT / "config" / "dataset_versions.json"
    return {
        "run_id": run_id, "created_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "code_version": _git("rev-parse", "HEAD") or "unknown",
        "code_changed_since_commit": None if dirty is None else bool(dirty),
        "app_version": APP_VERSION, "rules_version": RULES_VERSION,
        "prompt_version": PROMPTS_VERSION,
        "model": {"answered_by": sorted(set(models)), "cache_name": CACHE_MODEL,
                  "server_name": config.load_env().patram_model, "backend": backend,
                  # The Hugging Face commit of Patram on the GPU server (D-076).
                  "revision": os.environ.get("PATRAM_REVISION") or "not given"},
        "dataset_versions": json.loads(versions_file.read_text(encoding="utf-8"))
        if versions_file.exists() else "not downloaded with scripts/get_data.py",
        "pass_mark": pass_mark, "today": today.isoformat(), "gpu": gpu_name(backend),
        "python_packages": _package_versions(), "arguments": dict(args),
        "bills_per_set": dict(counts),
    }


def write_csv(path: Path, columns: Sequence[str], rows: Iterable[Mapping[str, Any]]) -> None:
    with path.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(columns)
        for row in rows:
            writer.writerow([safe_cell(row.get(c)) for c in columns])


def value_dicts(rows: Iterable[ValueRow]) -> Iterable[dict[str, Any]]:
    for r in rows:
        yield {"version": r.version, "dataset": r.dataset, "bill_id": r.bill_id,
               "field": r.field, "item_no": r.item_no, "truth": r.truth,
               "predicted": r.predicted, "label": r.label.value, "score": r.score,
               "right": r.right, "needed": r.needed, **{k: r.group.get(k) for k in GROUP_KEYS}}


def save_pictures(folder: Path, runs: Sequence[BillRun], failures: Sequence[Mapping[str, Any]]
                  ) -> dict[tuple[str, str], str]:
    """The picture kept for each bill with a V3 silent error (runner.MAX_PICTURES at most)."""
    wanted = set((f["dataset"], f["bill"]) for f in failures)
    out: dict[tuple[str, str], str] = {}
    for n, run in enumerate(runs):
        key = (run.bill.dataset, run.bill.bill_id)
        if run.picture is None or key not in wanted:
            continue
        (folder / "failures").mkdir(exist_ok=True)
        safe = "".join(c if c.isalnum() else "_" for c in key[1])[:60]
        name = f"failures/{n:05d}_{key[0]}_{safe}.png"
        (folder / name).write_bytes(run.picture)
        out[key] = name
    return out


def write_run(folder: Path, info: Mapping[str, Any], summary: dict[str, Any],
              values: Sequence[ValueRow], tables: Mapping[str, list[dict]],
              runs: Sequence[BillRun]) -> Path:
    folder.mkdir(parents=True, exist_ok=True)
    failures = summary["failures"]
    failures_v4 = summary.get("failures_v4", [])
    pictures = save_pictures(folder, runs, [*failures, *failures_v4])
    for f in [*failures, *failures_v4]:
        f["image"] = pictures.get((f["dataset"], f["bill"]))
    (folder / "run_info.json").write_text(json.dumps(info, indent=2, default=str) + "\n",
                                          encoding="utf-8")
    (folder / "summary.json").write_text(json.dumps(summary, indent=2, default=str) + "\n",
                                         encoding="utf-8")
    write_csv(folder / "per_value.csv", VALUE_COLUMNS, value_dicts(values))
    write_csv(folder / "failures.csv", ("bill", "dataset", "field", "predicted", "truth", "image"),
              failures)
    if failures_v4:
        write_csv(folder / "failures_v4.csv",
                  ("bill", "dataset", "field", "predicted", "truth", "image"), failures_v4)
    notes = "".join(f"> {n}\n" for n in summary["notes"])
    body = "\n".join(markdown(name, rows) for name, rows in tables.items())
    (folder / "tables.md").write_text(f"# Results {info['run_id']}\n\n{notes}\n{body}",
                                      encoding="utf-8")
    return folder
