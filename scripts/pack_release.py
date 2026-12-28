"""Packs the saved Patram answers a cache_only run uses into one zip (BRD 13.6 rule 4).

    python scripts/pack_release.py release/patram_answers_test.zip
    python scripts/pack_release.py out.zip --split tune --sets gst,sroie,cord

It replays the chosen bills with cache_only, notes every saved answer that is read, and
writes those cache files (cache/xx/<key>.json) plus `manifest.json` into the zip. Unzip it
into the repository root and `python evaluate.py --mode full --backend cache_only` repeats
the numbers without a GPU. Nothing is uploaded: publishing the zip is the owner's step.
A call with no saved answer is counted in the manifest, so a partial pack is visible.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from core import config  # noqa: E402
from core.readers import CACHE_DIR, CACHE_MODEL, make_reader  # noqa: E402
from core.readers.base import Prompt, ReaderBackend, ReaderError, ReaderUnavailable  # noqa: E402
from core.readers.cache import cache_key  # noqa: E402
from core.schema import ReaderAnswer  # noqa: E402
from evaluation.loaders import BRD_SETS  # noqa: E402

ZIP_DATE = (2026, 1, 1, 0, 0, 0)
MANIFEST_VERSION = 1


class KeyRecorder(ReaderBackend):
    """cache_only that remembers the key of every saved answer it replays."""

    name = "cache_only"

    def __init__(self, inner: ReaderBackend, model: str) -> None:
        self.inner = inner
        self.model = model
        self.used: set[str] = set()
        self.missing = 0

    def is_reachable(self) -> bool:
        return self.inner.is_reachable()

    def ask(self, image: bytes, prompt: Prompt, max_tokens: int) -> ReaderAnswer:
        key = cache_key(image, prompt, max_tokens, self.model)
        try:
            answer = self.inner.ask(image, prompt, max_tokens)
        except ReaderUnavailable:
            raise
        except ReaderError:
            self.missing += 1
            raise
        self.used.add(key)
        return answer


def write_zip(path: Path, cache_dir: Path, keys: set[str], manifest: dict) -> int:
    """Write the cache files and manifest with fixed dates, so the same answers give the
    same bytes. Returns the number of answers written."""
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as zf:
        for key in sorted(keys):
            name = f"cache/{key[:2]}/{key}.json"
            info = zipfile.ZipInfo(name, ZIP_DATE)
            info.compress_type = zipfile.ZIP_DEFLATED
            zf.writestr(info, (cache_dir / key[:2] / f"{key}.json").read_bytes())
        info = zipfile.ZipInfo("manifest.json", ZIP_DATE)
        info.compress_type = zipfile.ZIP_DEFLATED
        zf.writestr(info, json.dumps(manifest, indent=1, sort_keys=True) + "\n")
    tmp.replace(path)
    return len(keys)


def parse_args(argv: list[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Pack saved Patram answers (BRD 13.6)")
    parser.add_argument("out", type=Path, help="zip file to write")
    parser.add_argument("--sets", default=",".join(BRD_SETS))
    parser.add_argument("--split", choices=("test", "tune"), default="test")
    parser.add_argument("--mode", choices=("full", "quick"), default="full")
    parser.add_argument("--cache-dir", type=Path, default=CACHE_DIR)
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    import evaluate
    from evaluation import runner

    args = parse_args(argv)
    eval_args = evaluate.parse_args(["--backend", "cache_only", "--sets", args.sets,
                                     "--split", args.split, "--mode", args.mode])
    bills = evaluate.Collection(eval_args)
    recorder = KeyRecorder(make_reader("cache_only", args.cache_dir), CACHE_MODEL)
    runs = runner.read_all(bills, recorder, config.load_settings(), config.load_pass_mark(),
                           evaluate.TODAY)
    if not runs:
        print("No bill was loaded. Download the sets first.")
        return evaluate.EXIT_NO_BILLS
    digest = hashlib.sha256("".join(sorted(recorder.used)).encode()).hexdigest()
    manifest = {"version": MANIFEST_VERSION, "model": CACHE_MODEL, "sets": eval_args.sets,
                "split": args.split, "mode": args.mode, "bills": dict(bills.counts),
                "answers": len(recorder.used), "missing_calls": recorder.missing,
                "keys_sha256": digest, "notes": bills.notes}
    count = write_zip(args.out, args.cache_dir, recorder.used, manifest)
    print(f"{len(runs)} bills, {count} saved answers packed into {args.out}; "
          f"{recorder.missing} calls had no saved answer")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
