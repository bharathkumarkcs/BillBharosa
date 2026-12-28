"""Builds the Kaggle notebook for the full BRD evaluation (NEXT_STEPS F2, BRD 10.4, 13).

The job list comes from `evaluate.py --backend cache_only --list-missing FILE`: every
Patram call the pipeline needs and has no saved answer for, with the cache key worked out
here and the hash of the image's pixels. Kaggle downloads the public sets itself (the
pinned commits in config/dataset_versions.json; the owner agreed on 2026-12-24, D-078),
rebuilds each page and its bands with this project's own code and the same library
versions, and asks Patram only for an image whose pixels match. So the answers replay here
with cache_only. Bill images never pass through the browser's 10 MB upload limit.

Writes:
  kaggle/eval/eval_payload.json  job list and prompts      } the private Kaggle dataset
  kaggle/eval/bill_code.bin      zip of core/, evaluation/ } "patram-sample-bills"
                                 (.bin: Kaggle unpacks uploaded .zip files)
  kaggle/patram_eval.ipynb       import it into the private notebook "patram_test"

Usage:
  .venv\\Scripts\\python scripts\\make_kaggle_eval.py kaggle\\missing_tune.json
      [--speed-test] [--budget-hours 7.5] [--max-jobs N]
"""

from __future__ import annotations

import argparse
import hashlib
import io
import json
import subprocess
import sys
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from core.prompts import RETRY_SUFFIX, load_prompt  # noqa: E402
from core.readers import CACHE_DIR, CACHE_MODEL  # noqa: E402
from core.schema import ReadName  # noqa: E402
from evaluation import missing  # noqa: E402
from evaluation.loaders import FRESH_SPLIT, TEST_SPLIT, TUNE_SPLIT  # noqa: E402
from evaluation.loaders.base import DATA_DIR  # noqa: E402
from scripts import make_kaggle_notebook as base  # noqa: E402

EVAL_DIR = ROOT / "kaggle" / "eval"
NOTEBOOK = ROOT / "kaggle" / "patram_eval.ipynb"
READ_ORDER = ("read1", "read2", "zoom_header", "zoom_items", "zoom_totals")
# The laptop's exact versions (requirements.lock): the same pixels on Kaggle.
PINS = {"pillow": "13.0.0", "opencv-python-headless": "5.1.0.95", "numpy": "2.5.5",
        "pypdfium2": "5.16.0", "pyarrow": "27.0.0", "pydantic": "2.14.4",
        "PyYAML": "6.0.5", "RapidFuzz": "4.0.1", "httpx": "0.29.0"}
CODE_PARTS = ("core", "evaluation", "config", "samples")  # files git tracks or would track
CODE_FILES = ("scripts/__init__.py", "scripts/get_data.py")
WRONGDOCS = "datasets/wrongdocs"  # made by evaluation/make_wrongdocs.py, git-ignored
CODE_SUFFIXES = {".py", ".txt", ".yaml", ".json", ".jsonl", ".png"}
MAX_UPLOAD_BYTES = 10 * 1000 * 1000  # browser tool limit for one upload


def safe_bill(dataset: str, bill_id: str) -> str:
    """A bill name that is safe in a file name and passes load_kaggle_out.BILL_OK."""
    name = "".join(c if c.isalnum() or c in "_.-" else "_" for c in f"{dataset}__{bill_id}")
    return name[:200]


def loader_kwargs(datasets: set[str], split: str) -> dict[str, dict]:
    table = {"tune": TUNE_SPLIT, "fresh": FRESH_SPLIT}.get(split, TEST_SPLIT)
    return {d: ({"split": table[d]} if table.get(d) else {}) for d in sorted(datasets)}


def download_patterns(jobs: list[dict], kwargs: dict[str, dict],
                      data_dir: Path = DATA_DIR) -> dict[str, list[str]]:
    """Files Kaggle must download. The GST set has 2,000 synthetic images but a part reads
    only one split of them (190 val or 197 test), so only those are fetched; this also keeps
    under Hugging Face's request limit (D-082). Other sets keep their usual patterns."""
    splits = {kwargs.get("gst", {}).get("split")} if any(j["dataset"] == "gst" for j in jobs) \
        else set()
    if any(j["dataset"] == "stress" for j in jobs):
        splits.add("test")  # the stress set is made from clean GST test bills
    if not any(j["dataset"] in ("gst", "attack", "regional", "stress") for j in jobs):
        return {}
    meta = data_dir / "gst" / "synthetic" / "metadata.jsonl"
    rows = (json.loads(line) for line in meta.read_text(encoding="utf-8").splitlines() if line)
    wanted = {j.get("bill_id") for j in jobs if j["dataset"] == "gst"}
    fresh = kwargs.get("gst", {}).get("split") == FRESH_SPLIT["gst"]
    images = sorted(f"synthetic/{r['file_name']}" for r in rows if r.get("split") in splits
                    and (not fresh or r["id"] in wanted))  # fresh: only its own bills
    return {"gst": ["synthetic/metadata.jsonl", "injection/*", "regional/*", *images]}


def jobs_from_calls(calls: list[missing.MissingCall]) -> list[dict]:
    jobs = []
    for c in calls:
        job = {"bill": safe_bill(c.dataset, c.bill_id), "dataset": c.dataset,
               "bill_id": c.bill_id, "read": c.read, "pixels": c.pixels_sha256,
               "max_tokens": c.max_tokens, "key": c.key, "size": c.size, "thumb": c.thumb}
        if c.retry_key:
            job["retry_key"] = c.retry_key
        if c.retry_only:
            job["retry_only"] = True
        jobs.append(job)
    unknown = {j["read"] for j in jobs} - set(READ_ORDER)
    if unknown:
        raise SystemExit(f"unknown reads in the list: {sorted(unknown)}")
    return jobs


def speed_jobs() -> tuple[list[dict], dict[str, dict]]:
    """Read 1 of the 5 sample bills, with run 2's answers (one call at a time) to compare.

    The jobs come from the same recorder over an empty cache, so they carry the same keys
    and pixel hashes as every other job.
    """
    import tempfile
    from datetime import date

    from core import config
    from core.pipeline import read_bill
    from core.readers.cache_only import make_cache_only
    from evaluation.loaders import samples

    settings = config.load_settings()
    with tempfile.TemporaryDirectory() as empty:
        rec = missing.MissingRecorder(make_cache_only(Path(empty), CACHE_MODEL), CACHE_MODEL)
        for bill in samples.load():
            rec.bill = bill
            read_bill(bill.image(), rec, settings=settings, today=date(2026, 12, 31))
    jobs = [j for j in jobs_from_calls(rec.calls) if j["read"] == "read1"]
    expected = {}
    for job in jobs:
        path = CACHE_DIR / job["key"][:2] / f"{job['key']}.json"
        if not path.exists():
            raise SystemExit("run 2's sample answers are not in cache/: load patram_out.zip")
        entry = json.loads(path.read_text(encoding="utf-8"))
        expected[job["key"]] = {"text": entry["text"], "seconds": entry["seconds"]}
    return jobs, expected


def code_files() -> list[Path]:
    """Files git tracks or would track (never ignored ones such as .env or cache/), plus
    the wrong-document pages, which are made by our own script and are git-ignored."""
    listed = subprocess.run(["git", "ls-files", "-z", "--cached", "--others",
                             "--exclude-standard", "--", *CODE_PARTS, *CODE_FILES],
                            cwd=ROOT, capture_output=True, check=True).stdout
    names = sorted({n for n in listed.decode("utf-8").split("\0") if n})
    paths = [ROOT / n for n in names if Path(n).suffix in CODE_SUFFIXES]
    paths += sorted(p for p in (ROOT / WRONGDOCS).glob("*") if p.suffix in CODE_SUFFIXES)
    missing_files = [f for f in CODE_FILES if ROOT / f not in paths]
    if missing_files:
        raise SystemExit(f"not found by git ls-files: {missing_files}")
    return [p for p in paths if p.is_file()]


def code_zip() -> bytes:
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for path in code_files():  # fixed times: the same code gives the same bytes
            info = zipfile.ZipInfo(path.relative_to(ROOT).as_posix(), (2026, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            z.writestr(info, path.read_bytes())
    return out.getvalue()


def part_of(jobs: list[dict], part: tuple[int, int] | None) -> list[dict]:
    """Part K of N: the jobs of the K-th of N near-equal runs of whole bills, in list order."""
    if part is None:
        return jobs
    k, n = part
    if not 1 <= k <= n:
        raise SystemExit(f"part {k}/{n}: K must be between 1 and N")
    bills = list(dict.fromkeys(j["bill"] for j in jobs))
    chosen = set(bills[(k - 1) * len(bills) // n:k * len(bills) // n])
    return [j for j in jobs if j["bill"] in chosen]


def parse_part(text: str | None) -> tuple[int, int] | None:
    if text is None:
        return None
    try:
        k, n = (int(x) for x in text.split("/"))
    except ValueError:
        raise SystemExit(f"--part {text!r}: write it as K/N, for example 2/4") from None
    return k, n


BATCH_SIZES = (1, 2)  # 4 bill images do not fit a T4 (run 7)


def build_payload(list_path: Path, speed_test: bool, budget_hours: float,
                  max_jobs: int | None, part: tuple[int, int] | None = None,
                  batch_size: int = 1) -> dict:
    if batch_size not in BATCH_SIZES:
        raise SystemExit(f"--batch-size must be one of {BATCH_SIZES}")
    data = json.loads(list_path.read_text(encoding="utf-8"))
    calls = missing.read_list(list_path)
    jobs = part_of(jobs_from_calls(calls), part)
    if max_jobs is not None:
        jobs = jobs[:max_jobs]
    if not jobs:
        raise SystemExit("nothing to ask: the list has no jobs (all answers are saved?)")
    prompts = {r.value: load_prompt(r).text for r in ReadName}
    kwargs = loader_kwargs({j["dataset"] for j in jobs}, data["args"]["split"])
    payload = {"cache_model": CACHE_MODEL, "prompts": prompts, "retry_suffix": RETRY_SUFFIX,
               "loader_kwargs": kwargs, "download_patterns": download_patterns(jobs, kwargs),
               "pins": PINS, "budget_hours": budget_hours, "batch_size": batch_size,
               "jobs": jobs,
               "list": {"file": list_path.name, "args": data["args"],
                        "counts": data["counts"], "part": list(part) if part else None}}
    if speed_test:
        payload["speed_jobs"], payload["speed_expected"] = speed_jobs()
    return payload


# --------------------------------------------------------------------------
# Notebook cells (Kaggle side). INSTALL, MODEL and GENERATE come from the sample notebook.
# --------------------------------------------------------------------------

INTRO = """
# Patram 1.5 full evaluation part (BillBharosa, BRD 10.4 and 13)

Reads the jobs in `eval_payload.json` (from `evaluate.py --list-missing`). The public test
sets are downloaded at their pinned commits; each page and band is rebuilt with the
project's own code (`bill_code.bin`) and the laptop's library versions, and Patram is asked
only when the image's pixels match the laptop's. Answers are saved in the BRD cache format
in `/kaggle/working/patram_out.zip`. The Hugging Face token comes from the Kaggle secret
`HF_TOKEN` and is never printed. Settings: GPU T4 x2, Internet on.
"""

INSTALL_LIBS = r'''
pins = PINS_JSON
assert pip(*[f"{k}=={v}" for k, v in pins.items()]) == 0, "could not install the pinned libraries"
'''

SETUP = r'''
import hashlib, io, json, os, shutil, sys, time, zipfile
from pathlib import Path
T_START = time.time()
found = {p.name: p for p in Path("/kaggle/input").rglob("*")
         if p.name in ("eval_payload.json", "bill_code.bin")}
assert len(found) == 2, "attach the private dataset with eval_payload.json and bill_code.bin"
raw = found["eval_payload.json"].read_bytes()
assert hashlib.sha256(raw).hexdigest() == "PAYLOAD_SHA256", \
    "eval_payload.json does not match this notebook: upload the new dataset version"
code = found["bill_code.bin"].read_bytes()
assert hashlib.sha256(code).hexdigest() == "CODE_SHA256", \
    "bill_code.bin does not match this notebook: upload the new dataset version"
PAYLOAD = json.loads(raw)
BILL = Path("/tmp/bill")
shutil.rmtree(BILL, ignore_errors=True)
BILL.mkdir()
with zipfile.ZipFile(io.BytesIO(code)) as z:
    z.extractall(BILL)
sys.path.insert(0, str(BILL))
import PIL, cv2, numpy
got = {"pillow": PIL.__version__, "opencv-python-headless": cv2.__version__,
       "numpy": numpy.__version__}
for name, version in got.items():
    assert PAYLOAD["pins"][name].startswith(version), f"{name} {version} is not the pinned one"
print(len(PAYLOAD["jobs"]), "jobs;", got)
'''

DATA = r'''
from scripts.get_data import download
VERSIONS = json.loads((BILL / "config" / "dataset_versions.json").read_text("utf-8"))
SOURCE_OF = {"gst": "gst", "attack": "gst", "regional": "gst", "stress": "gst",
             "invoicebench": "invoicebench", "sroie": "sroie", "cord": "cord"}
wanted_sets = {j["dataset"] for j in PAYLOAD["jobs"]}
os.environ["HF_TOKEN"] = hf_token()   # public sets; the token only avoids rate limits
RATE_WAITS = (120, 240, 300, 300, 300, 300)   # Hugging Face 429: wait, then resume


def fetch(name):
    """Download one set at its pinned commit. A 429 (too many requests) waits and tries
    again; files already downloaded are kept, so each try goes on where the last stopped."""
    for attempt, wait in enumerate((*RATE_WAITS, None), start=1):
        try:
            download(name, VERSIONS[name]["commit"], BILL / "datasets", max_workers=2,
                     patterns=PAYLOAD.get("download_patterns", {}).get(name))
            return
        except Exception as err:
            if wait is None or "429" not in str(err):
                raise
            print(f"{name}: Hugging Face says too many requests (try {attempt}); "
                  f"waiting {wait} s", flush=True)
            time.sleep(wait)


for name in sorted({SOURCE_OF[d] for d in wanted_sets if d in SOURCE_OF}):
    t0 = time.time()
    fetch(name)
    print(f"downloaded {name} at {VERSIONS[name]['commit'][:10]} in {time.time() - t0:.0f} s")
if "stress" in wanted_sets:   # remade with the laptop's seed; without Tesseract, as there
    from evaluation import make_stress
    counts = make_stress.make(make_stress.clean_test_bills(BILL / "datasets", make_stress.BILLS),
                              BILL / "datasets" / "stress", make_stress.SEED, None)
    print("stress set:", counts)
ENV["data_seconds"] = round(time.time() - T_START, 1)
'''

BILLS = r'''
from PIL import Image
from core import config
from core.bands import bands, page_for_reading
from core.intake import check_file
from evaluation.loaders import load
from evaluation.missing import fingerprint, same_picture
SETTINGS = config.load_settings()
NEAR = set()   # laptop pixel hashes matched by fingerprint, not by exact pixels

def images_of(bill, jobs=()):
    """The page and its three bands, keyed by the hash of their RGB pixels. A job of this
    bill whose exact pixels are not found gets the image with the same fingerprint (same
    size, thumbnail within 2 of 255): OpenCV's fast paths differ between CPUs and move a
    few pixels by 1 (DECISIONS D-081)."""
    intake = check_file(bill.image(), SETTINGS)
    out, prints = {}, []
    for png in (page_for_reading(intake.first_page.png, SETTINGS),
                *bands(intake.first_page.png, SETTINGS)):
        pil = Image.open(io.BytesIO(png)).convert("RGB")
        out[hashlib.sha256(pil.tobytes()).hexdigest()] = pil
        prints.append((fingerprint(png), pil))
    for j in jobs:
        if j["dataset"] != bill.dataset or j["bill_id"] != bill.bill_id or j["pixels"] in out:
            continue
        hits = [pil for fp, pil in prints if same_picture(fp, j)]
        if len(hits) == 1:
            out[j["pixels"]] = hits[0]
            NEAR.add(j["pixels"])
    ENV["near_matches"] = len(NEAR)
    return out

def needed_bills(jobs):
    """(dataset, bill_id) -> bill, from the loaders, in the order of the jobs."""
    want = {}
    for j in jobs:
        want.setdefault(j["dataset"], set()).add(j["bill_id"])
    for dataset, ids in want.items():
        kwargs = PAYLOAD["loader_kwargs"].get(dataset, {})
        for bill in load(dataset, root=BILL / "datasets", **kwargs):
            if bill.bill_id in ids:
                yield dataset, bill

# Fail early when a set's pixels do not match the laptop's.
first_jobs = {}
for j in PAYLOAD["jobs"]:
    first_jobs.setdefault(j["dataset"], j)
CHECK = {}
for dataset, bill in needed_bills(list(first_jobs.values())):
    try:
        CHECK[dataset] = first_jobs[dataset]["pixels"] in images_of(bill, [first_jobs[dataset]])
    except Exception as exc:
        CHECK[dataset] = f"{type(exc).__name__}: {exc}"
print("pixel check of the first bill of each set:", CHECK)
ENV["pixel_check"] = CHECK
assert any(v is True for v in CHECK.values()), "no set's pixels match the laptop's"
'''

BATCH = r'''
EOS = model.generation_config.eos_token_id
EOS = set(EOS if isinstance(EOS, (list, tuple)) else [EOS])
PAD = TOKENIZER.pad_token_id
if hasattr(processor, "tokenizer"):
    processor.tokenizer.padding_side = "left"

def _batch_inputs(imgs, texts):
    chats = [processor.tokenizer.apply_chat_template(
        [{"role": "user", "content": [{"type": "image"}, {"type": "text", "text": t}]}],
        tokenize=False, add_generation_prompt=True) for t in texts]
    try:
        return processor(text=chats, images=imgs, return_tensors="pt", padding=True)
    except Exception:
        return processor(text=chats, images=[[i] for i in imgs], return_tensors="pt",
                         padding=True)

import gc

def free_gpu():
    """Give back GPU memory. Called after leaving an except block: inside it the traceback
    still holds the failed batch's tensors, so nothing could be freed (Kaggle run 7)."""
    gc.collect()
    torch.cuda.empty_cache()

def ask_batch(imgs, texts, max_tokens):
    """Several images at once (left padding). Falls back to one at a time on any error,
    and halves the batch when the GPU runs out of memory."""
    if len(imgs) == 1:
        a, t, s = ask(imgs[0], texts[0], max_tokens)
        return [(a, t, s, 1)]
    failure, inputs, out = None, None, None
    try:
        inputs = _to_device(_batch_inputs(imgs, texts))
        started = time.time()
        with torch.no_grad():
            out = model.generate(**inputs, max_new_tokens=max_tokens, do_sample=False,
                                 output_scores=True, return_dict_in_generate=True)
        seconds = (time.time() - started) / len(imgs)
    except torch.cuda.OutOfMemoryError:
        failure = "oom"
    except Exception as exc:
        failure = f"{type(exc).__name__}: {str(exc)[:300]}"
    if failure is not None:
        inputs = out = None
        free_gpu()
        if failure == "oom":
            ENV.setdefault("batch_oom", []).append(len(imgs))
            half = len(imgs) // 2
            return ask_batch(imgs[:half], texts[:half], max_tokens) + \
                ask_batch(imgs[half:], texts[half:], max_tokens)
        ENV.setdefault("batch_errors", []).append(failure)
        return [(*ask(i, t, max_tokens), 1) for i, t in zip(imgs, texts)]
    start = inputs["input_ids"].shape[1]
    results = []
    for row in range(len(imgs)):
        ids = out.sequences[row, start:].tolist()
        tokens, keep = [], []
        for step, token_id in enumerate(ids):
            if token_id in EOS or (PAD is not None and token_id == PAD and token_id not in EOS):
                break
            prob = torch.softmax(out.scores[step][row].float(), dim=-1)[token_id].item()
            tokens.append([TOKENIZER.decode([token_id], skip_special_tokens=True), prob])
            keep.append(token_id)
        results.append((TOKENIZER.decode(keep, skip_special_tokens=True), tokens, seconds,
                        len(imgs)))
    del out, inputs
    return results
'''

SPEED = r'''
import difflib
BATCH_SIZE = PAYLOAD.get("batch_size", 1)   # a speed test below may change it (D-085)
if PAYLOAD.get("speed_jobs"):
    sjobs = PAYLOAD["speed_jobs"]
    simgs = {}
    for _, bill in needed_bills(sjobs):
        simgs.update(images_of(bill, sjobs))
    missing_px = [j["key"][:8] for j in sjobs if j["pixels"] not in simgs]
    if missing_px:
        print("speed test skipped, sample pixels differ:", missing_px)
        ENV["speed_test"] = {"skipped": f"sample pixels differ: {missing_px}"}
    base = sum(PAYLOAD["speed_expected"][j["key"]]["seconds"] for j in sjobs)
    trials = {}
    for size in (() if missing_px else (2,)):   # 4 bill images do not fit a T4 (run 7)
        t0, sims, errors = time.time(), [], len(ENV.get("batch_errors", []))
        oom_before, failed = len(ENV.get("batch_oom", [])), None
        try:
            for i in range(0, len(sjobs), size):
                part = sjobs[i:i + size]
                answers = ask_batch([simgs[j["pixels"]] for j in part],
                                    [PAYLOAD["prompts"][j["read"]] for j in part],
                                    part[0]["max_tokens"])
                sims += [difflib.SequenceMatcher(
                    None, a[0], PAYLOAD["speed_expected"][j["key"]]["text"]).ratio()
                    for a, j in zip(answers, part)]
        except Exception as exc:   # the speed test must never stop the run
            failed = f"{type(exc).__name__}: {str(exc)[:300]}"
        if failed or len(ENV.get("batch_oom", [])) > oom_before:
            free_gpu()
            trials[size] = {"failed": failed or "out of GPU memory"}
            print(f"batch {size}: {trials[size]}", flush=True)
            continue
        took = time.time() - t0
        trials[size] = {"seconds": round(took, 1), "speedup": round(base / took, 2),
                        "similarity": round(sum(sims) / len(sims), 3),
                        "errors": len(ENV.get("batch_errors", [])) - errors}
        print(f"batch {size}: {trials[size]} (one at a time: {base:.0f} s)", flush=True)
    good = [s for s, t in trials.items() if "failed" not in t and not t["errors"]
            and t["similarity"] >= 0.9 and t["speedup"] >= 1.2]
    BATCH_SIZE = max(good, key=lambda s: trials[s]["speedup"]) if good else 1
    if trials:
        ENV["speed_test"] = {"one_at_a_time_seconds": round(base, 1), "trials": trials}
ENV["batch_size"] = BATCH_SIZE
print("batch size:", BATCH_SIZE)
'''

RUN = r'''
from core.answers import parse_json_answer
from core.pipeline import _has_values
from core.schema import ReadName
CHECKPOINT_SECONDS = 30 * 60
BUDGET = PAYLOAD["budget_hours"] * 3600
JSON_READS = {"read1", "zoom_header", "zoom_items", "zoom_totals"}
records, stopped, fatal = [], False, None
t_jobs = last_checkpoint = time.time()

def parsed_of(text, read):
    """The project's own JSON test (core/answers.py), as the pipeline uses it."""
    try:
        return parse_json_answer(text, None, ReadName(read))
    except Exception as exc:
        ENV.setdefault("parse_errors", []).append(f"{type(exc).__name__}: {exc}"[:200])
        return None

def values_found(parsed, read):
    """core/pipeline._has_values: the zoom band test of _zoom_on_bands (BRD 6.2)."""
    try:
        return parsed is not None and _has_values(parsed, ReadName(read))
    except Exception:
        return False

def save(key, text, tokens, seconds):
    path = OUT_DIR / "cache" / key[:2] / f"{key}.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"text": text, "tokens": tokens, "seconds": seconds,
                                "model_name": PAYLOAD["cache_model"]}, ensure_ascii=False),
                    encoding="utf-8")

def rec_of(job, **extra):
    return {"bill": job["bill"], "read": job["read"], "key": job["key"],
            "exact_pixels": job["pixels"] not in NEAR, **extra}

def write_zip(final):
    """manifest.json and every answer so far, written to a temp file and then moved, so a
    crash or a stop never leaves a broken zip in /kaggle/working."""
    ok = sum(r.get("ok", False) for r in records)
    skipped = sum(bool(r.get("skipped")) for r in records)
    manifest = {"env": ENV, "records": records, "ok": ok, "skipped": skipped,
                "failed": len(records) - ok - skipped, "final": final,
                "stopped_by_budget": stopped, "fatal": fatal, "jobs_total": len(PAYLOAD["jobs"]),
                "list": PAYLOAD["list"], "job_seconds": round(time.time() - t_jobs, 1)}
    (OUT_DIR / "manifest.json").write_text(json.dumps(manifest, indent=1), encoding="utf-8")
    tmp = ZIP_PATH.with_suffix(".tmp")
    with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as z:
        for path in sorted((OUT_DIR / "cache").rglob("*.json")):
            z.write(path, path.relative_to(OUT_DIR).as_posix())
        z.write(OUT_DIR / "manifest.json", "manifest.json")
    os.replace(tmp, ZIP_PATH)
    return manifest

def over_budget():
    return time.time() - T_START > BUDGET

def one_answer(job, imgs, text, tokens, seconds, size):
    """Save one answer; ask the JSON retry when it has none (BRD 6.4). Errors stay here."""
    try:
        save(job["key"], text, tokens, seconds)
    except Exception as exc:
        return rec_of(job, ok=False, error=f"save: {type(exc).__name__}: {exc}"[:500])
    probs = [p for _, p in tokens]
    rec = rec_of(job, ok=True, seconds=round(seconds, 2), batch=size, n_tokens=len(tokens),
                 min_prob=min(probs) if probs else None)
    parsed = parsed_of(text, job["read"]) if job["read"] in JSON_READS else None
    if parsed is None and job["read"] in JSON_READS and "retry_key" in job:
        try:
            rtext, rtokens, rsec = ask(imgs[job["pixels"]],
                                       PAYLOAD["prompts"][job["read"]] + PAYLOAD["retry_suffix"],
                                       job["max_tokens"])
            save(job["retry_key"], rtext, rtokens, rsec)
            parsed = parsed_of(rtext, job["read"])
            rec.update(retry=True, retry_key=job["retry_key"], retry_seconds=round(rsec, 2),
                       retry_has_json=parsed is not None)
        except Exception as exc:
            rec["retry_error"] = f"{type(exc).__name__}: {exc}"[:500]
        if "retry_error" in rec:
            free_gpu()
    rec["has_values"] = values_found(parsed, job["read"])
    return rec

def prompt_of(job):
    text = PAYLOAD["prompts"][job["read"]]
    return text + PAYLOAD["retry_suffix"] if job.get("retry_only") else text

def run_batch(jobs, imgs):
    try:
        answers = ask_batch([imgs[j["pixels"]] for j in jobs], [prompt_of(j) for j in jobs],
                            jobs[0]["max_tokens"])
    except Exception as exc:   # one bad batch must not stop the run (BRD 10.5)
        error = f"{type(exc).__name__}: {exc}"[:500]
    else:
        error = None
    if error is not None:
        free_gpu()
        return [rec_of(j, ok=False, error=error) for j in jobs]
    out = []
    for job, (text, tokens, seconds, size) in zip(jobs, answers):
        if job.get("retry_only"):   # the first answer had no JSON; this is the retry
            try:
                save(job["key"], text, tokens, seconds)
                out.append(rec_of(job, ok=True, retry_only=True, seconds=round(seconds, 2),
                                  batch=size, has_values=values_found(
                                      parsed_of(text, job["read"]), job["read"])))
            except Exception as exc:
                out.append(rec_of(job, ok=False, error=f"save: {exc}"[:500]))
        else:
            out.append(one_answer(job, imgs, text, tokens, seconds, size))
    return out

def run_chunk(chunk):
    """Jobs of a few bills: by read, in batches; zoom bands in order, and the later bands of
    a bill skipped once a band gave values (core/pipeline._zoom_on_bands)."""
    global stopped
    imgs, by_bill = {}, {}
    for bill_jobs, bill in chunk:
        try:
            px = images_of(bill, bill_jobs)
        except Exception as exc:
            records.extend(rec_of(j, ok=False, error=f"image: {type(exc).__name__}: {exc}"[:500])
                           for j in bill_jobs)
            continue
        for j in bill_jobs:
            if j["pixels"] in px:
                imgs[j["pixels"]] = px[j["pixels"]]
                by_bill.setdefault(j["bill"], []).append(j)
            else:
                records.append(rec_of(j, ok=False, error="pixels differ from the laptop's"))
    for read in ("read1", "read2", "zoom_header", "zoom_items", "zoom_totals"):
        groups = {b: [j for j in js if j["read"] == read] for b, js in by_bill.items()}
        groups = {b: g for b, g in groups.items() if g}
        while groups:
            todo = [(b, g.pop(0)) for b, g in groups.items()]
            for i in range(0, len(todo), BATCH_SIZE):
                if over_budget():
                    stopped = True
                    return
                part = todo[i:i + BATCH_SIZE]
                done = run_batch([j for _, j in part], imgs)
                records.extend(done)
                for (b, _), rec in zip(part, done):
                    if rec.get("has_values") and read in ("zoom_items", "zoom_totals"):
                        for j in groups.get(b, []):
                            records.append(rec_of(j, ok=False, skipped=True,
                                                  error="an earlier band gave values"))
                        groups[b] = []
            groups = {b: g for b, g in groups.items() if g}

jobs_of = {}
for j in PAYLOAD["jobs"]:
    jobs_of.setdefault((j["dataset"], j["bill_id"]), []).append(j)
seen_bills, chunk, done_bills = set(), [], 0
try:
    for dataset, bill in needed_bills(PAYLOAD["jobs"]):
        seen_bills.add((dataset, bill.bill_id))
        chunk.append((jobs_of[(dataset, bill.bill_id)], bill))
        if len(chunk) >= max(4, BATCH_SIZE * 2):
            run_chunk(chunk)
            done_bills += 0 if stopped else len(chunk)
            chunk = []
            print(f"{done_bills} bills, {len(records)} records, "
                  f"{(time.time() - T_START) / 3600:.2f} h", flush=True)
            if time.time() - last_checkpoint > CHECKPOINT_SECONDS:
                write_zip(final=False)
                last_checkpoint = time.time()
        if stopped:
            break
    if chunk and not stopped:
        run_chunk(chunk)
        done_bills += 0 if stopped else len(chunk)
except BaseException as exc:   # save what is done, then show the error
    fatal = f"{type(exc).__name__}: {exc}"[:2000]
    raise
finally:
    have = {r["key"] for r in records}
    for j in PAYLOAD["jobs"]:
        if j["key"] not in have:
            found = (j["dataset"], j["bill_id"]) in seen_bills
            records.append(rec_of(j, ok=False, skipped=found or stopped,
                                  error="not reached (time or stop)" if found or stopped
                                  else "bill not found on Kaggle"))
    ENV["bills_done"] = done_bills
    manifest = write_zip(final=True)
    print(f"saved {ZIP_PATH} ({ZIP_PATH.stat().st_size} bytes): {manifest['ok']} ok, "
          f"{manifest['skipped']} skipped, {manifest['failed']} failed; "
          f"stopped by time: {stopped}; fatal: {fatal}")
if manifest["ok"] == 0:
    raise RuntimeError("no Patram call worked; see manifest.json in patram_out.zip")
'''


LAUNCH = r'''
# The evaluation runs as a fresh Python process: the notebook kernel has already loaded
# its own NumPy, so the pinned versions installed above are only seen by a new process.
import os, subprocess, sys
from pathlib import Path
from kaggle_secrets import UserSecretsClient
try:
    os.environ["HF_TOKEN"] = UserSecretsClient().get_secret("HF_TOKEN") or ""
except Exception:
    raise RuntimeError("Kaggle secret HF_TOKEN is missing or not attached to this notebook "
                       "(Add-ons > Secrets)") from None
assert os.environ["HF_TOKEN"], "Kaggle secret HF_TOKEN is empty"
SCRIPT = SCRIPT_TEXT
Path("/tmp/patram_eval.py").write_text(SCRIPT, encoding="utf-8")
proc = subprocess.Popen([sys.executable, "-u", "/tmp/patram_eval.py"], stdout=subprocess.PIPE,
                        stderr=subprocess.STDOUT, text=True)
for line in proc.stdout:
    print(line, end="", flush=True)
assert proc.wait() == 0, f"the evaluation script stopped with exit code {proc.returncode}"
'''

# In the new process the token comes from the environment, set by LAUNCH from the secret.
_SECRET_IMPORT = "from kaggle_secrets import UserSecretsClient\n"
_SECRET_CALL = 'token = UserSecretsClient().get_secret("HF_TOKEN")'


def load_from_env() -> str:
    if _SECRET_IMPORT not in base.LOAD or _SECRET_CALL not in base.LOAD:
        raise SystemExit("make_kaggle_notebook.LOAD changed: update load_from_env()")
    return base.LOAD.replace(_SECRET_IMPORT, "").replace(
        _SECRET_CALL, 'token = os.environ.get("HF_TOKEN")')


def build_script(payload_bytes: bytes, code_bytes: bytes) -> str:
    """Everything after the installs, as one script for a fresh Python process."""
    setup = SETUP.replace("PAYLOAD_SHA256", hashlib.sha256(payload_bytes).hexdigest()) \
                 .replace("CODE_SHA256", hashlib.sha256(code_bytes).hexdigest())
    parts = [setup, load_from_env(), DATA, BILLS, base.MODEL, base.GENERATE, BATCH, SPEED,
             RUN]
    return "\n\n".join(part.strip("\n") for part in parts) + "\n"


def build_notebook(payload_bytes: bytes, code_bytes: bytes) -> dict:
    script = build_script(payload_bytes, code_bytes)
    compile(script, "patram_eval.py", "exec")  # fail here, not on Kaggle
    cells = [base._md(INTRO), base._code(base.INSTALL),
             base._code(INSTALL_LIBS.replace("PINS_JSON", json.dumps(PINS))),
             base._code(LAUNCH.replace("SCRIPT_TEXT", json.dumps(script)))]
    return {"cells": cells, "nbformat": 4, "nbformat_minor": 5,
            "metadata": {"kernelspec": {"display_name": "Python 3", "language": "python",
                                        "name": "python3"},
                         "language_info": {"name": "python"}}}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Build the Kaggle evaluation notebook")
    parser.add_argument("missing_list", type=Path, help="from evaluate.py --list-missing")
    parser.add_argument("--speed-test", action="store_true",
                        help="first time batches of 4 and 2 on the 5 sample bills")
    parser.add_argument("--budget-hours", type=float, default=7.5,
                        help="stop asking Patram after this many hours and save (default 7.5)")
    parser.add_argument("--max-jobs", type=int, default=None)
    parser.add_argument("--batch-size", type=int, default=1,
                        help="Patram images per call, 1 or 2 (D-085; default 1)")
    parser.add_argument("--part", default=None, metavar="K/N",
                        help="only part K of N (whole bills, list order), e.g. 1/4")
    args = parser.parse_args(argv)
    payload = build_payload(args.missing_list, args.speed_test, args.budget_hours,
                            args.max_jobs, parse_part(args.part), args.batch_size)
    payload_bytes = json.dumps(payload, separators=(",", ":")).encode("utf-8")
    code_bytes = code_zip()
    for name, data in (("eval_payload.json", payload_bytes), ("bill_code.bin", code_bytes)):
        if len(data) >= MAX_UPLOAD_BYTES:
            raise SystemExit(f"{name} is {len(data)} bytes, over the 10 MB upload limit")
    EVAL_DIR.mkdir(parents=True, exist_ok=True)
    (EVAL_DIR / "eval_payload.json").write_bytes(payload_bytes)
    (EVAL_DIR / "bill_code.bin").write_bytes(code_bytes)
    text = json.dumps(build_notebook(payload_bytes, code_bytes), indent=1)
    if len(text.encode("utf-8")) >= base.MAX_NOTEBOOK_BYTES:
        raise SystemExit("notebook is over the Kaggle 1 MB limit")
    NOTEBOOK.write_text(text, encoding="utf-8", newline="\n")
    counts: dict[str, int] = {}
    for j in payload["jobs"]:
        counts[j["read"]] = counts.get(j["read"], 0) + 1
    print(f"wrote {EVAL_DIR / 'eval_payload.json'} ({len(payload_bytes) / 1e6:.2f} MB), "
          f"{EVAL_DIR / 'bill_code.bin'} ({len(code_bytes) / 1e6:.2f} MB), {NOTEBOOK}")
    print(f"{len(payload['jobs'])} jobs {counts}; speed test: {args.speed_test}; "
          f"batch size {args.batch_size}; budget {args.budget_hours} h")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
