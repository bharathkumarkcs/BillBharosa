"""Checks one bill from the command line (BRD 11.4).

    python check.py path/to/bill.jpg          small table: field, value, status, reason
    python check.py path/to/bill.jpg --json   the JSON result of BRD 11.2

The reader comes from READER_BACKEND (default: mock). Nothing is stored.
Numbers from the mock reader only test the code; they are not results.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from core import config
from core.intake import FileNotAllowed
from core.pipeline import read_bill, to_bill_result
from core.readers import ReaderError, ReaderUnavailable, make_reader

EXIT_OK, EXIT_FILE, EXIT_PATRAM = 0, 2, 3


def _table(result: dict) -> str:
    rows = [("field", "value", "status", "reason")]
    for v in result["values"]:
        name = v["field"] if v["item_no"] is None else f"{v['field']} #{v['item_no']}"
        rows.append((name, v["value"] or "", v["status"], v.get("reason") or ""))
    widths = [min(max(len(r[i]) for r in rows), 40) for i in range(3)]
    lines = [f"Bill state: {result['state']}  values left: {result['values_left']}"]
    lines += [f"Flag: {f['flag']}" for f in result["flags"]]
    if result.get("photo_quality"):
        lines.append(result["photo_quality"])
    for r in rows:
        lines.append("  ".join(c[:40].ljust(w) for c, w in zip(r[:3], widths)) + "  " + r[3])
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Check one GST bill with BillBharosa.")
    parser.add_argument("path", type=Path, help="JPG, PNG or PDF file")
    parser.add_argument("--json", action="store_true", help="print the JSON result")
    parser.add_argument("--backend", help="override READER_BACKEND")
    args = parser.parse_args(argv)
    try:
        data = args.path.read_bytes()
        reader = make_reader(args.backend)
        read = read_bill(data, reader)
        result = to_bill_result(read.decision, bill_id="b_check").to_api()
        result["photo_quality"] = read.intake.photo_quality  # Q01: shown, label unchanged
    except OSError as exc:
        print(f"Cannot open {args.path}: {exc.strerror}", file=sys.stderr)
        return EXIT_FILE
    except FileNotAllowed as exc:
        print(f"FILE_NOT_ALLOWED: {exc}", file=sys.stderr)
        return EXIT_FILE
    except ReaderUnavailable:
        print("PATRAM_NOT_REACHABLE: Patram is not reachable. Check the server and the tunnel.",
              file=sys.stderr)
        return EXIT_PATRAM
    except ReaderError as exc:
        print(f"Patram did not answer: {exc}", file=sys.stderr)
        return EXIT_PATRAM
    print(json.dumps(result, indent=2, ensure_ascii=False) if args.json else _table(result))
    return EXIT_OK


if __name__ == "__main__":
    config.use_env_file()
    sys.exit(main())
