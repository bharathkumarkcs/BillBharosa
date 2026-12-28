"""Download the public test sets of BRD 12 into datasets/ (never committed).

    python scripts/get_data.py                     list files and sizes, download nothing
    python scripts/get_data.py --yes               download every set
    python scripts/get_data.py --sets gst cord --yes

Each set is pinned to the commit seen when it is downloaded; the commits are written to
config/dataset_versions.json so a run can be repeated (BRD 12.5 rule 3, 13.6).
"""

from __future__ import annotations

import argparse
import fnmatch
import json
import sys
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

DATA_DIR = ROOT / "datasets"
VERSIONS_FILE = ROOT / "config" / "dataset_versions.json"


@dataclass(frozen=True)
class Source:
    repo: str
    licence: str
    patterns: tuple[str, ...]


SOURCES: dict[str, Source] = {
    "gst": Source("Divya52/indian-gst-invoices", "CC BY 4.0",
                  ("synthetic/*", "injection/*", "regional/*")),
    "invoicebench": Source("jngb-labs/InvoiceBenchmark", "MIT",
                           ("output/manifest.csv", "output/ground_truth/*", "output/png/*")),
    "sroie": Source("jsdnrs/ICDAR2019-SROIE", "CC BY 4.0", ("*.parquet",)),
    "cord": Source("naver-clova-ix/cord-v2", "CC BY 4.0",
                   ("*validation-*.parquet", "*test-*.parquet")),
}


def wanted(path: str, patterns: tuple[str, ...]) -> bool:
    return any(fnmatch.fnmatch(path, p) for p in patterns)


def plan(name: str, api) -> tuple[str, list[tuple[str, int]]]:
    """The commit and the (file, bytes) list that would be downloaded."""
    source = SOURCES[name]
    info = api.dataset_info(source.repo, files_metadata=True)
    files = [(s.rfilename, s.size or 0) for s in info.siblings
             if wanted(s.rfilename, source.patterns)]
    return info.sha, files


def megabytes(n: int) -> str:
    return f"{n / 1_000_000:,.1f} MB"


def show(name: str, sha: str, files: list[tuple[str, int]]) -> int:
    total = sum(size for _, size in files)
    source = SOURCES[name]
    print(f"{name:13} {source.repo}  commit {sha[:10]}  {source.licence}  "
          f"{len(files)} files  {megabytes(total)}")
    return total


def download(name: str, sha: str, out: Path, max_workers: int = 8,
             patterns: list[str] | None = None) -> None:
    """Download one set at a commit; `patterns` narrows it (the Kaggle notebook asks only for
    the files of the bills it reads)."""
    from huggingface_hub import snapshot_download

    snapshot_download(repo_id=SOURCES[name].repo, repo_type="dataset", revision=sha,
                      allow_patterns=list(patterns or SOURCES[name].patterns),
                      local_dir=out / name, max_workers=max_workers)


def record(versions: dict[str, dict], path: Path | None = None) -> None:
    path = path or VERSIONS_FILE
    old = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
    path.write_text(json.dumps({**old, **versions}, indent=2) + "\n", encoding="utf-8")


def main(argv: list[str] | None = None, api=None) -> int:
    parser = argparse.ArgumentParser(description="Download the BRD 12 datasets")
    parser.add_argument("--sets", nargs="+", choices=list(SOURCES), default=list(SOURCES))
    parser.add_argument("--yes", action="store_true", help="really download")
    parser.add_argument("--out", type=Path, default=DATA_DIR)
    args = parser.parse_args(argv)
    if api is None:
        from huggingface_hub import HfApi
        api = HfApi()
    plans = {name: plan(name, api) for name in args.sets}
    total = sum(show(name, sha, files) for name, (sha, files) in plans.items())
    print(f"{'total':13} {megabytes(total)} into {args.out}")
    if not args.yes:
        print("Nothing downloaded. Run again with --yes to download.")
        return 0
    stamp = datetime.now(UTC).isoformat(timespec="seconds")
    for name, (sha, files) in plans.items():
        download(name, sha, args.out)
        record({name: {"repo": SOURCES[name].repo, "commit": sha, "licence":
                       SOURCES[name].licence, "files": len(files), "downloaded": stamp}})
        print(f"downloaded {name}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
