"""Locks the rules before a prospective score: writes docs/FROZEN.sha256 (DECISIONS D-098).

Hashes every file that can change a decision or a score: the code in core/ and
evaluation/, the prompts, config/*.yaml, the prospective bill list and this script.
`--check` recomputes them and fails if any differs, so a reader can see that the fresh
split was scored with exactly the locked rules.

Usage: .venv\\Scripts\\python scripts\\freeze.py [--check]
"""

from __future__ import annotations

import argparse
import hashlib
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "docs" / "FROZEN.sha256"
PATTERNS = ("core/**/*.py", "core/**/*.txt", "core/**/*.md", "evaluation/**/*.py",
            "config/*.yaml", "config/*.txt", "config/fresh_split.json",
            "config/dataset_versions.json", "evaluate.py", "scripts/freeze.py",
            "scripts/make_fresh_split.py")


def files() -> list[Path]:
    found = {p for pattern in PATTERNS for p in ROOT.glob(pattern) if p.is_file()}
    return sorted((p for p in found if "__pycache__" not in p.parts),
                  key=lambda p: p.relative_to(ROOT).as_posix())


def digest(path: Path) -> str:
    # Line endings do not change the hash: the repository uses LF, a Windows checkout CRLF.
    return hashlib.sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def lines() -> list[str]:
    return [f"{digest(p)}  {p.relative_to(ROOT).as_posix()}" for p in files()]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args(argv)
    now = lines()
    if args.check:
        saved = [ln for ln in OUT.read_text(encoding="utf-8").splitlines()
                 if ln and not ln.startswith("#")]
        changed = sorted(set(saved) ^ set(now))
        for ln in changed:
            print("differs:", ln)
        print("frozen files match" if not changed else f"{len(changed)} line(s) differ")
        return 0 if not changed else 1
    stamp = datetime.now(timezone.utc).isoformat(timespec="seconds")
    OUT.write_text(f"# Rules locked {stamp} before the prospective score (D-098)\n"
                   + "\n".join(now) + "\n", encoding="utf-8", newline="\n")
    print(f"{len(now)} files -> {OUT}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
