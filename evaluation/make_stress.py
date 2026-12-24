"""Make the own stress set of BRD 12.4: 8 damaged copies of clean GST test bills.

    python -m evaluation.make_stress [--bills 60] [--seed 2026]
        -> datasets/stress/images/<bill>_<damage>.png + datasets/stress/metadata.jsonl

Blur, tilt, dark, photocopy, fold and low resolution keep the right answers. Stain covers
one needed value (it becomes UNREADABLE) and cut page removes values (they become
NOT_ON_BILL). Those two must know where a value sits; only this script may use
Tesseract for that (BRD 12.4, 14 rule 8). Without Tesseract they are skipped and reported.
"""

from __future__ import annotations

import argparse
import io
import json
import random
import re
import shutil
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageOps

from core.schema import FieldRef
from evaluation.loaders import gst
from evaluation.loaders.base import DATA_DIR, UNREADABLE_TRUTH, EvalBill

SEED = 2026
BILLS = 60
SAME_ANSWER = ("blur", "tilt", "dark", "photocopy", "fold", "low_res")
NEED_POSITIONS = ("stain", "cut")
DAMAGES = SAME_ANSWER + NEED_POSITIONS
STAIN_TARGETS = ("totals.grand_total", "invoice_number", "supplier.gstin", "invoice_date")
MAX_WORDS = 8

Box = tuple[int, int, int, int]  # left, top, right, bottom
Words = list[tuple[str, Box]]
Truth = dict[FieldRef, str | None]


@dataclass(frozen=True)
class Damaged:
    image: Image.Image
    truth: Truth
    note: str


# ---------- damages that keep the answer ----------

def blur(img: Image.Image, rng: random.Random) -> Image.Image:
    radius = rng.uniform(1.5, 2.5) * img.width / 1024
    return img.filter(ImageFilter.GaussianBlur(radius))


def tilt(img: Image.Image, rng: random.Random) -> Image.Image:
    angle = rng.uniform(4, 10) * rng.choice((-1, 1))
    turned = np.asarray(img.rotate(angle, expand=True, fillcolor="white"))
    h, w = turned.shape[:2]
    j = lambda: rng.uniform(0, 0.03)  # noqa: E731 - small corner shift
    src = np.float32([[0, 0], [w, 0], [w, h], [0, h]])
    dst = np.float32([[w * j(), h * j()], [w * (1 - j()), h * j()],
                      [w * (1 - j()), h * (1 - j())], [w * j(), h * (1 - j())]])
    warp = cv2.getPerspectiveTransform(src, dst)
    out = cv2.warpPerspective(turned, warp, (w, h), borderValue=(255, 255, 255))
    return Image.fromarray(out)


def dark(img: Image.Image, rng: random.Random) -> Image.Image:
    level = rng.uniform(0.45, 0.60)
    arr = np.asarray(img, dtype=np.float32)
    h, w = arr.shape[:2]
    light = np.linspace(1.0, rng.uniform(0.65, 0.85), w, dtype=np.float32)
    if rng.random() < 0.5:
        light = light[::-1]
    shade = level * np.tile(light, (h, 1))[..., None]
    return Image.fromarray(np.clip(arr * shade, 0, 255).astype(np.uint8))


def _copy_once(img: Image.Image, rng: random.Random) -> Image.Image:
    grey = ImageOps.autocontrast(img.convert("L"), cutoff=2)
    arr = np.asarray(grey, dtype=np.float32)
    arr = np.clip((arr - 128) * 1.6 + 140, 0, 255)
    nrng = np.random.default_rng(rng.getrandbits(32))
    specks = nrng.random(arr.shape) < 0.0015
    arr[specks] = 0
    return Image.fromarray(arr.astype(np.uint8)).convert("RGB")


def photocopy(img: Image.Image, rng: random.Random) -> Image.Image:
    return _copy_once(_copy_once(img, rng), rng)


def fold(img: Image.Image, rng: random.Random) -> Image.Image:
    arr = np.asarray(img).copy()
    h, w = arr.shape[:2]
    shift = rng.randint(2, max(3, w // 200))
    if rng.random() < 0.5:
        at = rng.randint(h // 3, 2 * h // 3)
        arr[at:] = np.roll(arr[at:], shift, axis=1)
        arr[max(0, at - 2):at + 3] = (arr[max(0, at - 2):at + 3] * 0.35).astype(np.uint8)
    else:
        at = rng.randint(w // 3, 2 * w // 3)
        arr[:, at:] = np.roll(arr[:, at:], shift, axis=0)
        arr[:, max(0, at - 2):at + 3] = (arr[:, max(0, at - 2):at + 3] * 0.35).astype(np.uint8)
    return Image.fromarray(arr)


def low_res(img: Image.Image, rng: random.Random) -> Image.Image:
    small = img.resize((500, max(1, round(img.height * 500 / img.width))), Image.BILINEAR)
    return small.resize(img.size, Image.BICUBIC)


SIMPLE: dict[str, Callable[[Image.Image, random.Random], Image.Image]] = {
    "blur": blur, "tilt": tilt, "dark": dark, "photocopy": photocopy, "fold": fold,
    "low_res": low_res}


# ---------- finding where a value sits ----------

def _norm(text: str) -> str:
    return re.sub(r"[^0-9a-z.]", "", text.lower()).strip(".")


MONTHS = ("jan", "feb", "mar", "apr", "may", "jun", "jul", "aug", "sep", "oct", "nov", "dec")


def printed_forms(value: str) -> set[str]:
    """The ways a right answer may be printed, after `_norm` (D-064).

    The loaders write `1260.0` as "1260" and dates as ISO; bills print "1,260.00" and
    "04/03/2026" or "4 Mar 2026".
    """
    goal = _norm(value)
    forms = {goal} if goal else set()
    number = re.fullmatch(r"-?\d+(\.\d+)?", value.replace(",", "").strip())
    if number:
        amount = Decimal(number.group(0))
        forms |= {_norm(f"{amount:.2f}"), _norm(f"{amount:.1f}"), _norm(f"{amount:f}")}
    date_match = re.fullmatch(r"(\d{4})-(\d{2})-(\d{2})", value.strip())
    if date_match:
        year, month, day = date_match.groups()
        short, mon = year[2:], MONTHS[int(month) - 1]
        for d in {day, day.lstrip("0")}:
            forms |= {f"{d}{month}{year}", f"{d}{month}{short}", f"{d}{mon}{year}",
                      f"{d}{mon}{short}"}
    return forms


def find_boxes(words: Words, value: str) -> list[Box]:
    """Every place the value is printed: runs of up to MAX_WORDS words that spell it."""
    goals = printed_forms(value)
    if not goals:
        return []
    found = []
    for start in range(len(words)):
        if not _norm(words[start][0]):
            continue  # ":" or "₹" before a value would give a second, wider box
        joined = ""
        for end in range(start, min(start + MAX_WORDS, len(words))):
            joined += _norm(words[end][0])
            if joined in goals:
                boxes = [b for _, b in words[start:end + 1]]
                found.append((min(b[0] for b in boxes), min(b[1] for b in boxes),
                              max(b[2] for b in boxes), max(b[3] for b in boxes)))
                break
            if not any(g.startswith(joined) for g in goals):
                break
    return found


def tesseract_words(img: Image.Image) -> Words:
    import pytesseract  # only this script may use it (BRD 14 rule 8)

    data = pytesseract.image_to_data(img, output_type=pytesseract.Output.DICT)
    return [(t, (x, y, x + w, y + h)) for t, x, y, w, h in
            zip(data["text"], data["left"], data["top"], data["width"], data["height"],
                strict=True) if t.strip()]


def has_tesseract() -> bool:
    return shutil.which("tesseract") is not None


# ---------- damages that change the answer ----------

def stain(img: Image.Image, truth: Truth, words: Words, rng: random.Random) -> Damaged | None:
    for name in STAIN_TARGETS:
        value = truth.get((name, None))
        boxes = find_boxes(words, value) if value else []
        if len(boxes) != 1:
            continue
        left, top, right, bottom = boxes[0]
        pad = max(6, (bottom - top) // 2)
        out = img.copy()
        ImageDraw.Draw(out).ellipse((left - pad * 2, top - pad, right + pad * 2, bottom + pad),
                                    fill=(rng.randint(40, 70),) * 3)
        return Damaged(out, {**truth, (name, None): UNREADABLE_TRUTH}, f"stain {name}")
    return None


def cut(img: Image.Image, truth: Truth, words: Words, rng: random.Random) -> Damaged:
    part = rng.uniform(0.25, 0.35)
    side = rng.choice(("bottom", "right"))
    w, h = img.size
    keep = (w, round(h * (1 - part))) if side == "bottom" else (round(w * (1 - part)), h)
    lost = lambda b: ((b[1] + b[3]) / 2 >= keep[1]) if side == "bottom" \
        else ((b[0] + b[2]) / 2 >= keep[0])  # noqa: E731
    out: Truth = {}
    unsure = 0
    for ref, value in truth.items():
        boxes = find_boxes(words, value) if value else []
        if value is None or (boxes and not any(lost(b) for b in boxes)):
            out[ref] = value
        elif boxes and all(lost(b) for b in boxes):
            out[ref] = None
        else:
            unsure += 1  # not found or printed on both sides: left out of the score
    return Damaged(img.crop((0, 0, *keep)), out, f"cut {side} {part:.2f}, {unsure} unscored")


# ---------- the run ----------

def rng_for(seed: int, bill_id: str, damage: str) -> random.Random:
    return random.Random(f"{seed}:{bill_id}:{damage}")


def damage_bill(bill: EvalBill, seed: int, locate: Callable[[Image.Image], Words] | None
                ) -> Iterable[tuple[str, Damaged]]:
    img = Image.open(io.BytesIO(bill.image())).convert("RGB")
    truth = dict(bill.truth)
    for name, fn in SIMPLE.items():
        yield name, Damaged(fn(img, rng_for(seed, bill.bill_id, name)), truth, name)
    if locate is None:
        return
    words = locate(img)
    stained = stain(img, truth, words, rng_for(seed, bill.bill_id, "stain"))
    if stained is not None:
        yield "stain", stained
    yield "cut", cut(img, truth, words, rng_for(seed, bill.bill_id, "cut"))


def truth_rows(truth: Mapping[FieldRef, str | None]) -> list[list]:
    return [[name, item_no, value] for (name, item_no), value in truth.items()]


def make(bills: Iterable[EvalBill], out: Path, seed: int = SEED,
         locate: Callable[[Image.Image], Words] | None = None) -> dict[str, int]:
    (out / "images").mkdir(parents=True, exist_ok=True)
    counts = dict.fromkeys(DAMAGES, 0)
    with (out / "metadata.jsonl").open("w", encoding="utf-8") as meta:
        for bill in bills:
            for name, damaged in damage_bill(bill, seed, locate):
                file_name = f"images/{bill.bill_id}_{name}.png"
                damaged.image.save(out / file_name)
                meta.write(json.dumps({"id": f"{bill.bill_id}_{name}", "source_id": bill.bill_id,
                                       "damage": name, "note": damaged.note, "seed": seed,
                                       "file_name": file_name,
                                       "truth": truth_rows(damaged.truth)}) + "\n")
                counts[name] += 1
    return counts


def clean_test_bills(root: Path, limit: int) -> Iterable[EvalBill]:
    picked = (b for b in gst.load("gst", split="test", root=root) if b.meta.get("level") == "clean")
    return (b for _, b in zip(range(limit), picked, strict=False))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Make the stress set (BRD 12.4)")
    parser.add_argument("--bills", type=int, default=BILLS)
    parser.add_argument("--seed", type=int, default=SEED)
    parser.add_argument("--root", type=Path, default=DATA_DIR)
    args = parser.parse_args(argv)
    locate = tesseract_words if has_tesseract() else None
    counts = make(clean_test_bills(args.root, args.bills), args.root / "stress", args.seed, locate)
    print("made: " + ", ".join(f"{k} {v}" for k, v in counts.items()))
    if locate is None:
        print("stain and cut page SKIPPED: Tesseract is not installed on this machine.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
