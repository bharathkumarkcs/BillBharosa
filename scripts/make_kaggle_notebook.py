"""Builds kaggle/patram_test.ipynb: the first real Patram test on Kaggle (BRD 10.4).

The notebook is self-contained. This script runs the project's own intake and band code
on the 5 sample bills, so the notebook sends Patram exactly the image bytes and prompt
text that core/pipeline.py sends. Each call's cache key is worked out here with
core.readers.cache.cache_key, so the answers saved on Kaggle replay here with cache_only.

Usage: .venv\\Scripts\\python scripts\\make_kaggle_notebook.py
"""

from __future__ import annotations

import base64
import hashlib
import io
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from PIL import Image  # noqa: E402

from core import config  # noqa: E402
from core.bands import bands, page_for_reading  # noqa: E402
from core.intake import check_file  # noqa: E402
from core.prompts import load_prompt, retry_prompt  # noqa: E402
from core.readers import CACHE_MODEL  # noqa: E402
from core.readers.cache import cache_key  # noqa: E402
from core.schema import ReadName  # noqa: E402

OUT = ROOT / "kaggle" / "patram_test.ipynb"
PAYLOAD_OUT = ROOT / "kaggle" / "dataset" / "patram_payload.json"  # private Kaggle dataset
SAMPLES = ROOT / "samples"
MAX_NOTEBOOK_BYTES = 1000 * 1000  # Kaggle: kernel source under 1 MB
JSON_READS = (ReadName.READ1, ReadName.ZOOM_HEADER, ReadName.ZOOM_ITEMS, ReadName.ZOOM_TOTALS)


def _job(bill: str, image_name: str, image: bytes, read: ReadName, max_tokens: int) -> dict:
    prompt = load_prompt(read)
    job = {"bill": bill, "read": read.value, "image": image_name, "max_tokens": max_tokens,
           "prompt": prompt.text, "key": cache_key(image, prompt, max_tokens, CACHE_MODEL)}
    if read in JSON_READS:  # BRD 6.4: ask once more when the answer is not valid JSON
        retry = retry_prompt(prompt)
        job["retry_prompt"] = retry.text
        job["retry_key"] = cache_key(image, retry, max_tokens, CACHE_MODEL)
    return job


def _lossless_webp(png: bytes) -> dict:
    """Kaggle allows under 1 MB of notebook source, so images travel as lossless WebP.

    Patram sees pixels, so the pixels must be identical; the cache key stays the one
    worked out here from the PNG bytes the pipeline sends.
    """
    with Image.open(io.BytesIO(png)) as img:
        rgb = img.convert("RGB")
    out = io.BytesIO()
    rgb.save(out, "WEBP", lossless=True, quality=100, method=6)
    with Image.open(io.BytesIO(out.getvalue())) as back:
        if back.convert("RGB").tobytes() != rgb.tobytes():
            raise SystemExit("lossless WebP changed the pixels")
    return {"pixels_sha256": hashlib.sha256(rgb.tobytes()).hexdigest(),
            "webp_b64": base64.b64encode(out.getvalue()).decode("ascii")}


def build_payload() -> dict:
    settings = config.load_settings()
    images: dict[str, dict] = {}
    jobs: list[dict] = []
    for png_path in sorted(SAMPLES.glob("bill_*.png")):
        bill = png_path.stem
        intake = check_file(png_path.read_bytes(), settings)
        page = page_for_reading(intake.first_page.png, settings)
        parts = bands(intake.first_page.png, settings)
        named = [(f"{bill}_page", page)] + [(f"{bill}_band{i}", b) for i, b in enumerate(parts)]
        for name, data in named:
            images[name] = _lossless_webp(data)
        full, zoom = settings.patram.max_tokens_full, settings.patram.max_tokens_zoom
        jobs += [_job(bill, f"{bill}_page", page, ReadName.READ1, full),
                 _job(bill, f"{bill}_page", page, ReadName.READ2, full),
                 _job(bill, f"{bill}_band0", parts[0], ReadName.ZOOM_HEADER, zoom)]
        # Items and totals try all three bands (BRD 6.2), so cache_only can replay them.
        for read in (ReadName.ZOOM_ITEMS, ReadName.ZOOM_TOTALS):
            jobs += [_job(bill, f"{bill}_band{i}", b, read, zoom) for i, b in enumerate(parts)]
    return {"cache_model": CACHE_MODEL, "images": images, "jobs": jobs}


def _code(src: str) -> dict:
    return {"cell_type": "code", "execution_count": None, "metadata": {}, "outputs": [],
            "source": src.strip("\n").splitlines(keepends=True)}


def _md(src: str) -> dict:
    return {"cell_type": "markdown", "metadata": {}, "source": src.strip("\n").splitlines(True)}


INTRO = """
# Patram 1.5 first real test (BillBharosa, BRD 10.4)

Reads the 5 public sample bills with `bharatgenai/Patram1.5-7B`: read 1 (JSON), read 2
(Markdown) and the header zoom (BRD 6). The model is split over two T4 GPUs in float16 and
decoded greedily. Every answer is saved in the BRD cache format and zipped as
`/kaggle/working/patram_out.zip`. The Hugging Face token comes from the Kaggle secret
`HF_TOKEN` and is never printed. Settings: GPU T4 x2, Internet on.
"""

INSTALL = r'''
import subprocess, sys, time

def pip(*args):
    cmd = [sys.executable, "-m", "pip", "install", "-q", *args]
    print("pip install", " ".join(a for a in args if not a.startswith("--index")), flush=True)
    return subprocess.run(cmd).returncode

t0 = time.time()
# torch 2.10.0 built for CUDA 12.6 (works with the Kaggle driver and T4, sm_75)
if pip("torch==2.10.0", "torchvision==0.25.0", "--index-url",
       "https://download.pytorch.org/whl/cu126") != 0:
    assert pip("torch==2.10.0", "torchvision==0.25.0") == 0, "could not install torch 2.10.0"
assert pip("transformers==4.57.6", "accelerate", "einops", "pillow", "huggingface_hub") == 0
print(f"install took {time.time() - t0:.0f} s")
'''

LOAD = r'''
import base64, hashlib, json, os, shutil, time, traceback, zipfile
from pathlib import Path

import torch, transformers
from huggingface_hub import snapshot_download
from kaggle_secrets import UserSecretsClient

print("torch", torch.__version__, "| transformers", transformers.__version__)
assert torch.__version__.startswith("2.10.0"), torch.__version__
assert transformers.__version__ == "4.57.6", transformers.__version__
GPUS = [torch.cuda.get_device_name(i) for i in range(torch.cuda.device_count())]
print("GPUs:", GPUS)
assert len(GPUS) == 2, "choose GPU T4 x2 in the notebook settings"

MODEL_DIR = Path("/tmp/patram15")          # outside /kaggle/working: not saved as output
OUT_DIR = Path("/tmp/patram_out")          # zipped into /kaggle/working at the end
ZIP_PATH = Path("/kaggle/working/patram_out.zip")
shutil.rmtree(OUT_DIR, ignore_errors=True)
(OUT_DIR / "cache").mkdir(parents=True)
(OUT_DIR / "raw").mkdir()
ENV = {"torch": torch.__version__, "transformers": transformers.__version__, "gpus": GPUS}

def hf_token():
    try:
        token = UserSecretsClient().get_secret("HF_TOKEN")
    except Exception as exc:
        raise RuntimeError("Kaggle secret HF_TOKEN is missing or not attached to this "
                           "notebook (Add-ons > Secrets)") from None
    if not token:
        raise RuntimeError("Kaggle secret HF_TOKEN is empty")
    return token

t0 = time.time()
snapshot_download("bharatgenai/Patram1.5-7B", local_dir=str(MODEL_DIR), token=hf_token())
ENV["download_seconds"] = round(time.time() - t0, 1)
print(f"model downloaded in {ENV['download_seconds']} s")
for name in ("examples/inference_hf.py", "examples/hf_examples.py"):
    path = MODEL_DIR / name    # shown in the log: the model's own call format, for fixes
    if path.exists():
        print(f"===== {name} =====")
        print(path.read_text(encoding="utf-8", errors="replace")[:6000])
'''

MODEL = r'''
from transformers import AutoModelForImageTextToText, AutoProcessor

t0 = time.time()
processor = AutoProcessor.from_pretrained(str(MODEL_DIR), trust_remote_code=True)
model = AutoModelForImageTextToText.from_pretrained(
    str(MODEL_DIR), trust_remote_code=True, torch_dtype=torch.float16, device_map="auto",
    max_memory={0: "13GiB", 1: "14GiB"}).eval()
ENV["load_seconds"] = round(time.time() - t0, 1)
ENV["model_class"] = type(model).__name__
ENV["processor_class"] = type(processor).__name__
ENV["device_map"] = sorted({str(d) for d in getattr(model, "hf_device_map", {}).values()})
print(ENV)
'''

GENERATE = r'''
import io
from PIL import Image

TOKENIZER = getattr(processor, "tokenizer", processor)
FIRST_DEVICE = model.get_input_embeddings().weight.device

def _inputs_official(img, text):
    """The format of examples/inference_hf.py in the model repo."""
    content = [{"type": "image"}, {"type": "text", "text": text}]
    chat = processor.tokenizer.apply_chat_template(
        [{"role": "user", "content": content}], tokenize=False, add_generation_prompt=True)
    return processor(text=chat, images=[img], return_tensors="pt")

def _inputs_chat_dict(img, text):
    messages = [{"role": "user", "content": [{"type": "image", "image": img},
                                             {"type": "text", "text": text}]}]
    return processor.apply_chat_template(messages, add_generation_prompt=True, tokenize=True,
                                         return_dict=True, return_tensors="pt")

def _inputs_chat_text(img, text):
    messages = [{"role": "user", "content": [{"type": "image"},
                                             {"type": "text", "text": text}]}]
    chat = processor.apply_chat_template(messages, add_generation_prompt=True, tokenize=False)
    return processor(images=[img], text=[chat], return_tensors="pt")

STRATEGIES = {"official": _inputs_official, "chat_dict": _inputs_chat_dict,
              "chat_text": _inputs_chat_text}
CHOSEN = []          # the first strategy that works is kept for every later call

def _to_device(inputs):
    out = {}
    for k, v in dict(inputs).items():
        if torch.is_tensor(v):
            v = v.to(FIRST_DEVICE)
            if v.is_floating_point():
                v = v.to(torch.float16)
        out[k] = v
    return out

def ask(img, text, max_tokens):
    """Greedy answer, token pieces with probabilities, and seconds (BRD 6.4, 10.2)."""
    names = CHOSEN or list(STRATEGIES)
    errors = []
    for name in names:
        try:
            inputs = _to_device(STRATEGIES[name](img, text))
        except Exception as exc:
            errors.append(f"{name}: {type(exc).__name__}: {exc}")
            continue
        started = time.time()
        with torch.no_grad():
            out = model.generate(**inputs, max_new_tokens=max_tokens, do_sample=False,
                                 output_scores=True, return_dict_in_generate=True)
        seconds = time.time() - started
        new_ids = out.sequences[0, inputs["input_ids"].shape[1]:]
        tokens = []
        for step, token_id in enumerate(new_ids.tolist()):
            prob = torch.softmax(out.scores[step][0].float(), dim=-1)[token_id].item()
            piece = TOKENIZER.decode([token_id], skip_special_tokens=True)
            tokens.append([piece, prob])
        answer = TOKENIZER.decode(new_ids, skip_special_tokens=True)
        if not CHOSEN:
            CHOSEN.append(name)
            ENV["input_strategy"] = name
        del out, inputs
        return answer, tokens, seconds
    raise RuntimeError("no input format worked: " + " | ".join(errors))
'''

RUN = r'''
import re
FENCE = re.compile(r"```(?:json)?", re.IGNORECASE)
DECODER = json.JSONDecoder()

def has_json_object(text):
    """Same test as core/answers.extract_json: is there a JSON object in the answer?"""
    cleaned = FENCE.sub(lambda m: " " * len(m.group()), text)
    for m in re.finditer(r"\{", cleaned):
        try:
            obj, _ = DECODER.raw_decode(cleaned, m.start())
        except (ValueError, RecursionError):
            continue
        if isinstance(obj, dict):
            return True
    return False

def save(key, text, tokens, seconds):
    path = OUT_DIR / "cache" / key[:2] / f"{key}.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"text": text, "tokens": tokens, "seconds": seconds,
                                "model_name": PAYLOAD["cache_model"]}, ensure_ascii=False),
                    encoding="utf-8")

IMAGES = {}
for name, img in PAYLOAD["images"].items():
    pil = Image.open(io.BytesIO(base64.b64decode(img["webp_b64"]))).convert("RGB")
    assert hashlib.sha256(pil.tobytes()).hexdigest() == img["pixels_sha256"], name
    IMAGES[name] = pil

records = []
for job in PAYLOAD["jobs"]:
    rec = {k: job[k] for k in ("bill", "read", "image", "max_tokens", "key")}
    stem = f"{job['bill']}_{job['read']}_{job['image'].rsplit('_', 1)[-1]}"
    print(f"{job['bill']} {job['read']} {job['image']} ...", flush=True)
    try:
        text, tokens, seconds = ask(IMAGES[job["image"]], job["prompt"], job["max_tokens"])
        save(job["key"], text, tokens, seconds)
        (OUT_DIR / "raw" / f"{stem}.txt").write_text(text, "utf-8")
        probs = [p for _, p in tokens]
        rec.update(ok=True, seconds=round(seconds, 2), n_tokens=len(tokens),
                   min_prob=min(probs) if probs else None, chars=len(text))
        if "retry_prompt" in job and not has_json_object(text):
            rtext, rtokens, rsec = ask(IMAGES[job["image"]], job["retry_prompt"],
                                       job["max_tokens"])
            save(job["retry_key"], rtext, rtokens, rsec)
            (OUT_DIR / "raw" / f"{stem}_retry.txt").write_text(rtext,
                                                                                   "utf-8")
            rec.update(retry=True, retry_key=job["retry_key"], retry_seconds=round(rsec, 2),
                       retry_has_json=has_json_object(rtext))
        print(f"   ok {rec['seconds']} s, {rec['n_tokens']} tokens, "
              f"json={has_json_object(text) if 'retry_prompt' in job else '-'}", flush=True)
    except Exception as exc:   # one bad bill must not stop the others (BRD 10.5)
        rec.update(ok=False, error=f"{type(exc).__name__}: {exc}",
                   traceback=traceback.format_exc()[-4000:])
        print("   FAILED:", rec["error"][:500], flush=True)
        torch.cuda.empty_cache()
    records.append(rec)

manifest = {"env": ENV, "records": records,
            "ok": sum(r["ok"] for r in records), "failed": sum(not r["ok"] for r in records)}
(OUT_DIR / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
with zipfile.ZipFile(ZIP_PATH, "w", zipfile.ZIP_DEFLATED) as z:
    for path in sorted(OUT_DIR.rglob("*")):
        if path.is_file():
            z.write(path, path.relative_to(OUT_DIR).as_posix())
print(f"saved {ZIP_PATH} ({ZIP_PATH.stat().st_size} bytes): "
      f"{manifest['ok']} ok, {manifest['failed']} failed")
if manifest["ok"] == 0:
    raise RuntimeError("every Patram call failed; see manifest.json in patram_out.zip")
'''


DATA = r'''
# The images and jobs come from the private dataset holding patram_payload.json, because
# Kaggle allows under 1 MB of notebook source (D-061, D-062).
found = sorted(Path("/kaggle/input").rglob("patram_payload.json"))
assert found, "attach the private dataset with patram_payload.json (Add Input)"
raw = found[0].read_bytes()
assert hashlib.sha256(raw).hexdigest() == "PAYLOAD_SHA256", \
    "patram_payload.json does not match this notebook: upload the new dataset version"
PAYLOAD = json.loads(raw)
print(len(PAYLOAD["jobs"]), "jobs,", len(PAYLOAD["images"]), "images from", found[0])
'''


def _payload_bytes(payload: dict) -> bytes:
    return json.dumps(payload, separators=(",", ":")).encode("utf-8")


def build_notebook(payload: dict) -> dict:
    data_cell = DATA.replace("PAYLOAD_SHA256", hashlib.sha256(_payload_bytes(payload))
                             .hexdigest())
    cells = [_md(INTRO), _code(INSTALL), _code(LOAD), _code(MODEL), _code(GENERATE),
             _code(data_cell), _code(RUN)]
    return {"cells": cells, "nbformat": 4, "nbformat_minor": 5,
            "metadata": {"kernelspec": {"display_name": "Python 3", "language": "python",
                                        "name": "python3"},
                         "language_info": {"name": "python"}}}


def main() -> None:
    payload = build_payload()
    PAYLOAD_OUT.parent.mkdir(parents=True, exist_ok=True)
    PAYLOAD_OUT.write_bytes(_payload_bytes(payload))
    print(f"wrote {PAYLOAD_OUT} ({PAYLOAD_OUT.stat().st_size / 1e6:.2f} MB)")
    text = json.dumps(build_notebook(payload), indent=1)
    if len(text.encode("utf-8")) >= MAX_NOTEBOOK_BYTES:
        raise SystemExit(f"notebook is {len(text)} bytes, over the Kaggle 1 MB limit")
    OUT.parent.mkdir(exist_ok=True)
    OUT.write_bytes(text.encode("utf-8"))
    print(f"wrote {OUT} ({len(text.encode('utf-8')) / 1e6:.2f} MB, "
          f"{len(payload['jobs'])} jobs)")


if __name__ == "__main__":
    main()
