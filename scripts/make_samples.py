"""Draws the 5 synthetic sample bills in samples/ with their answers.

The bills are made up by this script (no real company bill, BRD 12.5).
Bill 1 is the sample bill of BRD sections 6.1 and 7.5.
GST numbers with "ZZ" after the state code are invented and pass the check digit.

Run: python scripts/make_samples.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from core.clean import indian_money  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "samples"


def _item(desc, hsn, qty, unit, rate, taxable, gst, cgst=None, sgst=None, igst=None, total=None):
    return {
        "description": desc, "hsn_sac": hsn, "quantity": qty, "unit": unit, "rate": rate,
        "taxable_value": taxable, "gst_rate": gst, "cgst_amount": cgst,
        "sgst_amount": sgst, "igst_amount": igst, "total": total,
    }


def _party(name, gstin, address, state, code):
    return {"name": name, "gstin": gstin, "address": address, "state": state, "state_code": code}


NO_PARTY = _party(None, None, None, None, None)

SAMPLES: dict[str, dict[str, Any]] = {
    "bill_01": {
        "document_type": "gst_invoice", "invoice_number": "733", "invoice_date": "2025-04-05",
        "supplier": _party("Shree Solutions", "19KZYCG1000W1Z1", "12 Park Street, Kolkata",
                           "West Bengal", "19"),
        "buyer": _party("Sri Marketing Private Limited", "27IAVCX4837X1ZE",
                        "44 Linking Road, Mumbai", "Maharashtra", "27"),
        "place_of_supply": "Maharashtra (27)", "reverse_charge": "No",
        "line_items": [
            _item("Split AC 1.5 Ton", "8415", "3", "PCS", "43646.00", "130938.00", "28",
                  igst="36662.64", total="167600.64"),
            _item("Air Cooler 50 L", "8479", "2", "PCS", "6384.57", "12769.14", "18",
                  igst="2298.45", total="15067.59"),
            _item("Voltage Stabilizer", "8504", "2", "PCS", "15961.43", "31922.86", "18",
                  igst="5746.11", total="37668.97"),
        ],
        "totals": {"taxable_value": "175630.00", "cgst": "0.00", "sgst": "0.00",
                   "igst": "44707.20", "tax_total": None, "discount": None,
                   "other_charges": None, "round_off": "-0.20", "grand_total": "220337.00"},
        "amount_in_words": "Two Lakh Twenty Thousand Three Hundred Thirty Seven Rupees Only",
    },
    "bill_02": {
        "document_type": "gst_invoice", "invoice_number": "KT/25-26/0412",
        "invoice_date": "2025-11-14",
        "supplier": _party("Kaveri Traders", "33ZZKCT4821K1Z2", "8 Market Road, Salem",
                           "Tamil Nadu", "33"),
        "buyer": _party("Anbu Stores Private Limited", "33ZZPCA7319A1ZU",
                        "21 Gandhi Street, Erode", "Tamil Nadu", "33"),
        "place_of_supply": "Tamil Nadu (33)", "reverse_charge": "No",
        "line_items": [
            _item("Rice 25 kg bag", "1006", "10", "BAG", "1250.00", "12500.00", "5",
                  cgst="312.50", sgst="312.50", total="13125.00"),
            _item("Steel Almirah", "9403", "1", "PCS", "8400.00", "8400.00", "18",
                  cgst="756.00", sgst="756.00", total="9912.00"),
        ],
        "totals": {"taxable_value": "20900.00", "cgst": "1068.50", "sgst": "1068.50",
                   "igst": None, "tax_total": None, "discount": None,
                   "other_charges": None, "round_off": "0.00", "grand_total": "23037.00"},
        "amount_in_words": "Twenty Three Thousand Thirty Seven Rupees Only",
    },
    "bill_03": {
        "document_type": "receipt", "invoice_number": "R-10293", "invoice_date": "2026-02-03",
        "supplier": _party("Hotel Saravana Tiffin", "29ZZACH5502H1ZO",
                           "5 MG Road, Bengaluru", "Karnataka", "29"),
        "buyer": NO_PARTY,
        "place_of_supply": None, "reverse_charge": None,
        "line_items": [
            _item("Masala Dosa", None, "2", None, "90.00", "180.00", None),
            _item("Filter Coffee", None, "2", None, "30.00", "60.00", None),
        ],
        "totals": {"taxable_value": "240.00", "cgst": "6.00", "sgst": "6.00", "igst": None,
                   "tax_total": None, "discount": None, "other_charges": None,
                   "round_off": None, "grand_total": "252.00"},
        "amount_in_words": None,
    },
    "bill_04": {
        "document_type": "gst_invoice", "invoice_number": "NCS-2025-0187",
        "invoice_date": "2025-07-18",
        "supplier": _party("Nimbus Cloud Services LLP", "29ZZBFN6614N1ZR",
                           "Tower B, Outer Ring Road, Bengaluru", "Karnataka", "29"),
        "buyer": _party("Malabar Exports", "32ZZCFM2087M1Z3", "Willingdon Island, Kochi",
                        "Kerala", "32"),
        "place_of_supply": "Kerala (32)", "reverse_charge": "No",
        "line_items": [
            _item("Website hosting annual plan", "998315", "1", "NOS", "24000.00",
                  "24000.00", "18", igst="4320.00", total="28320.00"),
            _item("Domain renewal", "998319", "2", "NOS", "850.00", "1700.00", "18",
                  igst="306.00", total="2006.00"),
        ],
        "totals": {"taxable_value": "25700.00", "cgst": None, "sgst": None, "igst": "4626.00",
                   "tax_total": None, "discount": None, "other_charges": None,
                   "round_off": None, "grand_total": "30326.00"},
        "amount_in_words": "Thirty Thousand Three Hundred Twenty Six Rupees Only",
    },
    "bill_05": {
        "document_type": "gst_invoice", "invoice_number": "ST/1189", "invoice_date": "2025-08-30",
        "supplier": _party("Sabarmati Textiles", "24ZZCFS3390S1ZI", "Ring Road, Surat",
                           "Gujarat", "24"),
        "buyer": _party("Rann Garments", "24ZZCFR8125R1ZM", "Station Road, Bhuj",
                        "Gujarat", "24"),
        "place_of_supply": "Gujarat (24)", "reverse_charge": "No",
        "line_items": [
            _item("Polyester blend fabric", "5407", "80", "MTR", "212.75", "17020.00", "12",
                  cgst="1021.20", sgst="1021.20", total="19062.40"),
            _item("Cotton thread cones", "5204", "40", "PCS", "96.25", "3850.00", "12",
                  cgst="231.00", sgst="231.00", total="4312.00"),
        ],
        "totals": {"taxable_value": "20870.00", "cgst": "1252.20", "sgst": "1252.20",
                   "igst": None, "tax_total": None, "discount": None,
                   "other_charges": None, "round_off": "-0.40", "grand_total": "23374.00"},
        "amount_in_words": "Twenty Three Thousand Three Hundred Seventy Four Rupees Only",
    },
}


def _date_dmy(iso: str) -> str:
    y, m, d = iso.split("-")
    return f"{d}/{m}/{y}"


INVOICE_WIDTH, INVOICE_HEIGHT = 1240, 1754  # A4 at 150 dpi
RECEIPT_WIDTH, RECEIPT_HEIGHT = 620, 1000
FONT_SIZE = 22
MARGIN = 40  # left and right page margin for text
MIN_GAP = 24  # least space between two table columns (D-062)


def font(size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.load_default(size=size)


def text_width(text: str, fnt: ImageFont.FreeTypeFont) -> float:
    return fnt.getlength(str(text))


def column_positions(rows: list[list[str]], fnt: ImageFont.FreeTypeFont,
                     page_width: int) -> list[int]:
    """Left x of each column, from the widest cell in it, spread over the page.

    Every column ends at least MIN_GAP before the next one starts (D-062). Raises
    ValueError when the table cannot fit, so a bad sample is never drawn.
    """
    widths = [max(text_width(r[i], fnt) for r in rows) for i in range(len(rows[0]))]
    room = page_width - 2 * MARGIN - sum(widths)
    gaps = len(widths) - 1
    if room < MIN_GAP * gaps:
        raise ValueError(f"table needs {sum(widths) + MIN_GAP * gaps:.0f} px, "
                         f"page has {page_width - 2 * MARGIN}")
    gap = room / gaps if gaps else 0
    xs, x = [], float(MARGIN)
    for w in widths:
        xs.append(int(round(x)))
        x += w + gap
    return xs


class _Canvas:
    def __init__(self, width: int, height: int, size: int) -> None:
        self.img = Image.new("RGB", (width, height), "white")
        self.draw = ImageDraw.Draw(self.img)
        self.font = font(size)
        self.bold = font(int(size * 1.4))
        self.y = 40
        self.line = int(size * 1.6)

    def text(self, x: int, s: str, big: bool = False) -> None:
        self.draw.text((x, self.y), s, fill="black", font=self.bold if big else self.font)

    def row(self, cells: list[tuple[int, str]], big: bool = False) -> None:
        for x, s in cells:
            self.text(x, s, big)
        self.y += int(self.line * (1.5 if big else 1))

    def table(self, rows: list[list[str]], rule_after_head: bool = True) -> None:
        xs = column_positions(rows, self.font, self.img.width)
        for n, cells in enumerate(rows):
            self.row(list(zip(xs, cells)))
            if n == 0 and rule_after_head:
                self.rule()

    def rule(self) -> None:
        self.draw.line((30, self.y, self.img.width - 30, self.y), fill="black", width=2)
        self.y += self.line // 2


def invoice_table(a: dict[str, Any]) -> list[list[str]]:
    """Header row and one row per item, as printed on the invoice."""
    inter = a["totals"]["igst"] is not None
    rows = [["#", "Description", "HSN/SAC", "Qty", "Rate", "Taxable", "GST%",
             "IGST" if inter else "CGST+SGST", "Total"]]
    for n, it in enumerate(a["line_items"], start=1):
        tax = it["igst_amount"] if inter else f"{it['cgst_amount']}+{it['sgst_amount']}"
        rows.append([str(n), it["description"], it["hsn_sac"],
                     f"{it['quantity']} {it['unit']}", it["rate"], it["taxable_value"],
                     it["gst_rate"], tax, it["total"]])
    return rows


def receipt_table(a: dict[str, Any]) -> list[list[str]]:
    rows = [["Item", "Qty", "Rate", "Amt"]]
    rows += [[it["description"], it["quantity"], it["rate"], it["taxable_value"]]
             for it in a["line_items"]]
    return rows


def draw_invoice(a: dict[str, Any]) -> Image.Image:
    c = _Canvas(INVOICE_WIDTH, INVOICE_HEIGHT, FONT_SIZE)
    s, b, t = a["supplier"], a["buyer"], a["totals"]
    c.row([(40, "TAX INVOICE")], big=True)
    c.row([(40, s["name"])], big=True)
    c.row([(40, s["address"])])
    c.row([(40, f"GSTIN: {s['gstin']}"), (700, f"State: {s['state']} ({s['state_code']})")])
    c.rule()
    c.row([(40, f"Invoice No: {a['invoice_number']}"),
           (700, f"Date: {_date_dmy(a['invoice_date'])}")])
    c.row([(40, f"Place of Supply: {a['place_of_supply']}"),
           (700, f"Reverse Charge: {a['reverse_charge']}")])
    c.rule()
    c.row([(40, "Bill To:")])
    c.row([(40, b["name"])])
    c.row([(40, b["address"])])
    c.row([(40, f"GSTIN: {b['gstin']}"), (700, f"State: {b['state']} ({b['state_code']})")])
    c.rule()
    c.table(invoice_table(a))
    c.rule()
    lines = [("Taxable Value", t["taxable_value"])]
    if t["igst"] is not None:
        lines.append(("IGST", t["igst"]))
    else:
        lines += [("CGST", t["cgst"]), ("SGST", t["sgst"])]
    if t["round_off"] is not None:
        lines.append(("Round Off", t["round_off"]))
    for label, value in lines:
        c.row([(700, label), (1000, indian_money(value))])
    c.row([(700, "Grand Total"), (1000, "Rs " + indian_money(t["grand_total"]))], big=True)
    c.rule()
    c.row([(40, f"Amount in words: {a['amount_in_words']}")])
    c.y += c.line * 2
    c.row([(40, "This is a computer generated invoice."), (800, "Authorised Signatory")])
    return c.img


def draw_receipt(a: dict[str, Any]) -> Image.Image:
    c = _Canvas(RECEIPT_WIDTH, RECEIPT_HEIGHT, FONT_SIZE)
    s, t = a["supplier"], a["totals"]
    c.row([(40, s["name"])], big=True)
    c.row([(40, s["address"])])
    c.row([(40, f"GSTIN: {s['gstin']}")])
    c.rule()
    c.row([(40, f"Bill: {a['invoice_number']}"), (330, _date_dmy(a["invoice_date"]))])
    c.rule()
    c.table(receipt_table(a), rule_after_head=False)
    c.rule()
    for label, value in (("Sub Total", t["taxable_value"]), ("CGST 2.5%", t["cgst"]),
                         ("SGST 2.5%", t["sgst"])):
        c.row([(40, label), (430, indian_money(value))])
    c.row([(40, "TOTAL"), (400, indian_money(t["grand_total"]))], big=True)
    c.rule()
    c.row([(40, "Thank you. Visit again.")])
    return c.img


def draw(answer: dict[str, Any]) -> Image.Image:
    return draw_receipt(answer) if answer["document_type"] == "receipt" else draw_invoice(answer)


def main() -> int:
    OUT.mkdir(exist_ok=True)
    for name, answer in SAMPLES.items():
        draw(answer).save(OUT / f"{name}.png", optimize=True)
        (OUT / f"{name}.json").write_text(json.dumps(answer, indent=2) + "\n", encoding="utf-8")
        print(f"wrote samples/{name}.png and samples/{name}.json")
    return 0


if __name__ == "__main__":
    sys.exit(main())
