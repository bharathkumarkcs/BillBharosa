"""Loads patram_out.zip from the Kaggle notebook into cache/ and compares with the answers.

1. Checks every file name in the zip (only manifest.json, raw/*.txt and
   cache/xx/<64 hex>.json are accepted) and every cache entry's shape.
2. Copies the cache entries into cache/ (BRD 10.2), so cache_only replays them.
3. For each sample bill compares read 1, read 2 and the header zoom with samples/*.json
   using the project's own cleaning and agreement rules (BRD 6.5, 6.6).
4. Runs the full pipeline with cache_only where the saved reads are enough.

Usage: .venv\\Scripts\\python scripts\\load_kaggle_out.py patram_out.zip [--no-compare]
Writes results/kaggle_patram/{manifest.json,raw/,compare.json,compare.md}. With
--no-compare (dataset parts of the full evaluation, NEXT_STEPS F2) only steps 1 and 2 run,
and the manifest and raw answers go to results/kaggle_patram/<zip name>/.
"""

from __future__ import annotations

import json
import re
import shutil
import sys
import zipfile
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from core.answers import parse_json_answer  # noqa: E402
from core.clean import canonical, values_agree  # noqa: E402
from core.markdown_match import match_read2  # noqa: E402
from core.readers import CACHE_DIR, make_reader  # noqa: E402
from core.readers.base import ReaderError  # noqa: E402
from core.schema import (  # noqa: E402
    FIELD_BY_NAME,
    ZOOM_HEADER_FIELDS,
    Extraction,
    ReadName,
    TokenProb,
    flatten_extraction,
)

SAMPLES = ROOT / "samples"
OUT_DIR = ROOT / "results" / "kaggle_patram"
BILL_OK = re.compile(r"[A-Za-z0-9_][\w.-]{0,199}")  # sample "bill_01" or "<set>__<id>"
KEY_OK = re.compile(r"[0-9a-f]{64}")
READS_OK = {"read1", "read2", "zoom_header", "zoom_items", "zoom_totals"}
NAME_OK = re.compile(r"^(manifest\.json|raw/[\w.-]+\.txt|cache/[0-9a-f]{2}/[0-9a-f]{64}\.json)$")
MAX_MEMBER_BYTES = 5 * 1024 * 1024
VTYPES = {name: spec.vtype for name, spec in FIELD_BY_NAME.items()}


class BadZip(Exception):
    """The zip holds something this script does not accept."""


def _check_entry(data: object) -> None:
    if not isinstance(data, dict) or not isinstance(data.get("text"), str):
        raise BadZip("cache entry without text")
    tokens = data.get("tokens")
    if tokens is not None and not all(
            isinstance(t, list) and len(t) == 2 and isinstance(t[0], str)
            and isinstance(t[1], (int, float)) for t in tokens):
        raise BadZip("cache entry with malformed tokens")


def _check_manifest(manifest: object) -> None:
    """Every value used to build a path must be a known bill name or a 64-hex key."""
    if not isinstance(manifest, dict) or not isinstance(manifest.get("records"), list):
        raise BadZip("manifest.json has no records list")
    for rec in manifest["records"]:
        if not isinstance(rec, dict) or not BILL_OK.fullmatch(str(rec.get("bill"))) \
                or rec.get("read") not in READS_OK:
            raise BadZip(f"bad manifest record: {str(rec)[:100]}")
        for name in ("key", "retry_key"):
            if name in rec and not KEY_OK.fullmatch(str(rec[name])):
                raise BadZip(f"bad cache key in manifest: {str(rec[name])[:80]}")


def load_zip(zip_path: Path, cache_dir: Path = CACHE_DIR, out_dir: Path = OUT_DIR) -> dict:
    """Validate the whole zip first; then copy cache entries into cache_dir and keep
    the manifest and raw answers. Nothing is written when any part is refused."""
    files: dict[str, bytes] = {}
    with zipfile.ZipFile(zip_path) as z:
        for m in z.infolist():
            if m.is_dir():
                continue
            if not NAME_OK.fullmatch(m.filename) or m.file_size > MAX_MEMBER_BYTES:
                raise BadZip(f"unexpected file in zip: {m.filename!r}")
            files[m.filename] = z.read(m)
    if "manifest.json" not in files:
        raise BadZip("manifest.json is missing")
    try:
        manifest = json.loads(files["manifest.json"].decode("utf-8"))
        for name, data in files.items():
            if name.startswith("cache/"):
                _check_entry(json.loads(data.decode("utf-8")))
    except ValueError as exc:  # bad UTF-8 or bad JSON
        raise BadZip(f"unreadable JSON in zip: {exc.__class__.__name__}") from None
    _check_manifest(manifest)
    shutil.rmtree(out_dir, ignore_errors=True)
    (out_dir / "raw").mkdir(parents=True)
    copied = replaced = 0
    for name, data in files.items():
        if name.startswith("cache/"):
            target = cache_dir / name[len("cache/"):]
            target.parent.mkdir(parents=True, exist_ok=True)
            replaced += target.exists() and target.read_bytes() != data
            target.write_bytes(data)
            copied += 1
        else:
            (out_dir / name).write_bytes(data)
    manifest["copied_cache_entries"] = copied
    manifest["replaced_cache_entries"] = replaced
    return manifest


# --------------------------------------------------------------------------
# Comparison
# --------------------------------------------------------------------------


@dataclass(frozen=True)
class Check:
    bill: str
    read: str
    field: str
    truth: str | None
    got: str | None
    right: bool


def _entry(cache_dir: Path, key: str) -> dict | None:
    path = cache_dir / key[:2] / f"{key}.json"
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else None


def _parsed(cache_dir: Path, rec: dict, read: ReadName):
    """The JSON the pipeline would use: the first answer, or the retry when it had none."""
    for key in (rec.get("key"), rec.get("retry_key")):
        entry = _entry(cache_dir, key) if key else None
        if entry is None:
            continue
        tokens = [TokenProb(t, float(p)) for t, p in entry["tokens"] or []]
        parsed = parse_json_answer(entry["text"], tokens, read)
        if parsed is not None:
            return parsed
    return None


def _truth(bill: str) -> dict[tuple[str, int | None], str | None]:
    data = json.loads((SAMPLES / f"{bill}.json").read_text(encoding="utf-8"))
    ext = Extraction.model_validate(data)
    return {(v.field, v.item_no): canonical(VTYPES[v.field], v.raw)
            for v in flatten_extraction(ext)}


def _label(ref: tuple[str, int | None]) -> str:
    field, item = ref
    return field if item is None else field.replace("line_items[]", f"line_items[{item}]")


def _compare_values(bill: str, read: str, truth: dict, got: dict) -> list[Check]:
    out = []
    for ref in list(truth) + [r for r in got if r not in truth]:
        t, g = truth.get(ref), got.get(ref)
        if t is None and g is None:
            continue
        vtype = VTYPES[ref[0]]
        out.append(Check(bill, read, _label(ref), t, g, values_agree(vtype, t, g)))
    return out


def compare_bill(bill: str, records: dict[str, dict], cache_dir: Path) -> tuple[list[Check],
                                                                                 list[str]]:
    truth = _truth(bill)
    checks: list[Check] = []
    notes: list[str] = []
    rec1 = records.get("read1")
    if rec1 and rec1.get("ok"):
        parsed = _parsed(cache_dir, rec1, ReadName.READ1)
        if parsed is None:
            notes.append("read 1: no JSON object in the answer")
        else:
            try:
                ext = Extraction.model_validate(parsed.data)
                got = {(v.field, v.item_no): canonical(VTYPES[v.field], v.raw)
                       for v in flatten_extraction(ext)}
                checks += _compare_values(bill, "read1", truth, got)
            except ValueError as exc:
                notes.append(f"read 1: JSON does not fit the schema ({exc.__class__.__name__})")
            if parsed.dropped:
                notes.append(f"read 1: dropped unknown keys (S03): {', '.join(parsed.dropped)}")
    elif rec1:
        notes.append(f"read 1 failed: {rec1.get('error', '')[:200]}")
    rec2 = records.get("read2")
    if rec2 and rec2.get("ok"):
        entry = _entry(cache_dir, rec2["key"])
        page_values = {r: v for r, v in truth.items() if r[0] != "document_type"}
        found = match_read2(entry["text"] if entry else "", page_values, VTYPES)
        checks += _compare_values(bill, "read2", {r: v for r, v in page_values.items()
                                                  if v is not None},
                                  {r: v for r, v in found.items() if v is not None})
    elif rec2:
        notes.append(f"read 2 failed: {rec2.get('error', '')[:200]}")
    rec3 = records.get("zoom_header")
    if rec3 and rec3.get("ok"):
        parsed = _parsed(cache_dir, rec3, ReadName.ZOOM_HEADER)
        if parsed is None:
            notes.append("header zoom: no JSON object in the answer")
        else:
            fields = set(ZOOM_HEADER_FIELDS.values())
            got = {(ZOOM_HEADER_FIELDS[k], None): canonical(VTYPES[ZOOM_HEADER_FIELDS[k]],
                                                            v if isinstance(v, str) or v is None
                                                            else str(v))
                   for k, v in parsed.data.items() if k in ZOOM_HEADER_FIELDS}
            checks += _compare_values(bill, "zoom_header",
                                      {r: v for r, v in truth.items() if r[0] in fields}, got)
    elif rec3:
        notes.append(f"header zoom failed: {rec3.get('error', '')[:200]}")
    return checks, notes


def run_pipeline(bill: str) -> str:
    """The bill's label with cache_only, or why the saved reads were not enough."""
    from core.pipeline import read_bill

    try:
        result = read_bill((SAMPLES / f"{bill}.png").read_bytes(), make_reader("cache_only"))
    except ReaderError as exc:
        return f"not finished: {exc}"
    d = result.decision
    return f"state {d.state.value}, values left {d.values_left}, calls {result.calls}"


def report(manifest: dict, cache_dir: Path = CACHE_DIR) -> dict:
    by_bill: dict[str, dict[str, dict]] = {}
    for rec in manifest["records"]:
        by_bill.setdefault(rec["bill"], {}).setdefault(rec["read"], rec)  # first band
    bills = {}
    for bill, records in sorted(by_bill.items()):
        checks, notes = compare_bill(bill, records, cache_dir)
        bills[bill] = {"checks": [c.__dict__ for c in checks], "notes": notes,
                       "pipeline": run_pipeline(bill),
                       "seconds": {r: rec.get("seconds") for r, rec in records.items()}}
    return {"env": manifest.get("env"), "ok": manifest.get("ok"),
            "failed": manifest.get("failed"), "bills": bills}


def to_markdown(rep: dict) -> str:
    lines = ["# Patram 1.5 on Kaggle: 5 sample bills", "",
             f"Environment: {json.dumps(rep['env'])}", "",
             f"Calls: {rep['ok']} ok, {rep['failed']} failed", "",
             "| Bill | Read | Right | Wrong | Seconds |", "| --- | --- | --- | --- | --- |"]
    wrong_lines = []
    for bill, b in rep["bills"].items():
        for read in ("read1", "read2", "zoom_header"):
            cs = [c for c in b["checks"] if c["read"] == read]
            right = sum(c["right"] for c in cs)
            lines.append(f"| {bill} | {read} | {right} | {len(cs) - right} | "
                         f"{b['seconds'].get(read)} |")
            wrong_lines += [f"| {bill} | {read} | {c['field']} | {c['truth']} | {c['got']} |"
                            for c in cs if not c["right"]]
    lines += ["", "## Wrong or missing values", "",
              "| Bill | Read | Field | Right answer | Patram |", "| --- | --- | --- | --- | --- |",
              *wrong_lines, "", "## Notes and pipeline (cache_only)", ""]
    for bill, b in rep["bills"].items():
        lines.append(f"- {bill}: pipeline {b['pipeline']}")
        lines += [f"  - {n}" for n in b["notes"]]
    return "\n".join(lines) + "\n"


def main() -> None:
    args = sys.argv[1:]
    no_compare = "--no-compare" in args
    paths = [a for a in args if a != "--no-compare"]
    if len(paths) != 1 or any(a.startswith("--") for a in paths):
        raise SystemExit("usage: load_kaggle_out.py patram_out.zip [--no-compare]")
    zip_path = Path(paths[0])
    if no_compare:
        part = re.sub(r"[^\w.-]", "_", zip_path.stem)
        if not part or part.startswith(".") or part == "patram_out":
            raise SystemExit("name each part's zip uniquely, e.g. patram_out_tune1.zip")
        out_dir = OUT_DIR / part
        if out_dir.exists():
            raise SystemExit(f"{out_dir} exists: this part was loaded already "
                             f"(remove the folder to load it again)")
        manifest = load_zip(zip_path, out_dir=out_dir)
        print(f"{zip_path.name}: {manifest.get('ok')} calls ok, {manifest.get('failed')} "
              f"failed; {manifest['copied_cache_entries']} cache entries copied "
              f"({manifest['replaced_cache_entries']} replaced). Manifest in {out_dir}")
        return
    manifest = load_zip(zip_path)
    rep = report(manifest)
    (OUT_DIR / "compare.json").write_text(json.dumps(rep, indent=2, ensure_ascii=False),
                                          encoding="utf-8")
    md = to_markdown(rep)
    (OUT_DIR / "compare.md").write_text(md, encoding="utf-8")
    print(md)


if __name__ == "__main__":
    main()
