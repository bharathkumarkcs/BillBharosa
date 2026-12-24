"""Make the 10 wrong documents of BRD 12.1: pages that are not bills (expect NOT_A_BILL).

    python -m evaluation.make_wrongdocs            -> datasets/wrongdocs/*.png + metadata.jsonl

Every page is drawn here from made-up text. No real person, company or GST number.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from evaluation.loaders.base import DATA_DIR

WIDTH, HEIGHT, MARGIN = 1240, 1754, 90  # A4 at 150 dpi
INK, PAPER = (20, 20, 20), (255, 255, 255)

DOCS: dict[str, tuple[str, list[str]]] = {
    "letter": ("Sample Traders", [
        "Date: 3 March 2026", "", "To the Store Manager,", "",
        "We are happy to tell you that our new office opens next month.",
        "Our phone number stays the same. Please write to us for any help.",
        "", "With regards,", "Office team"]),
    "price_list": ("Price list 2026", [
        "Item                      Unit      Price", "Cotton cloth              MTR      120.00",
        "Steel rod 8 mm            KG        68.50", "Paint, white              LTR      310.00",
        "Prices change without notice. This is not a bill."]),
    "blank": ("", []),
    "notice": ("Notice", [
        "The office stays closed on Friday for cleaning.",
        "All staff please take your files home on Thursday."]),
    "menu": ("Lunch menu", [
        "Monday     Rice, dal, curd", "Tuesday    Chapati, sabzi", "Wednesday  Lemon rice",
        "Thursday   Pulao, raita", "Friday     Khichdi"]),
    "timetable": ("Delivery timetable", [
        "Route A   leaves 9:00   back 13:00", "Route B   leaves 10:30  back 15:00",
        "Route C   leaves 14:00  back 18:30"]),
    "agenda": ("Meeting agenda", [
        "1. Welcome", "2. Last month's sales in short", "3. New store plan",
        "4. Questions", "Time: 11:00 to 12:00, Room 2"]),
    "brochure": ("Fresh Farm Rice", [
        "Long grain, aged one year.", "Packs of 5 kg, 10 kg and 25 kg.",
        "Ask your shop for Fresh Farm Rice today."]),
    "note": ("Shopping list", [
        "- milk", "- bread", "- 2 kg onion", "- soap", "- call the plumber"]),
    "form": ("Leave form", [
        "Name: ____________________", "From date: ________  To date: ________",
        "Reason: ________________________________", "Signature: ____________"]),
}


def draw(title: str, lines: list[str]) -> Image.Image:
    page = Image.new("RGB", (WIDTH, HEIGHT), PAPER)
    pen = ImageDraw.Draw(page)
    big, small = ImageFont.load_default(size=44), ImageFont.load_default(size=26)
    y = MARGIN
    if title:
        pen.text((MARGIN, y), title, fill=INK, font=big)
        y += 90
    for line in lines:
        pen.text((MARGIN, y), line, fill=INK, font=small)
        y += 44
    return page


def make(out: Path = DATA_DIR / "wrongdocs") -> list[Path]:
    out.mkdir(parents=True, exist_ok=True)
    written, rows = [], []
    for name, (title, lines) in DOCS.items():
        path = out / f"{name}.png"
        draw(title, lines).save(path)
        written.append(path)
        rows.append({"id": name, "file_name": path.name, "kind": name})
    (out / "metadata.jsonl").write_text(
        "".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")
    return written


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--out", type=Path, default=DATA_DIR / "wrongdocs")
    args = parser.parse_args(argv)
    print(f"wrote {len(make(args.out))} pages to {args.out}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
