"""P5: loaders, stress set, wrong documents and the download script, on made-up fixtures.

The fixture rows copy the keys seen in one real row of each set (BRD 12.3 "open one row
first"); the values are invented.
"""

from __future__ import annotations

import csv
import io
import json
from pathlib import Path

import pyarrow as pa
import pyarrow.parquet as pq
import pytest
from PIL import Image

from evaluation import make_stress, make_wrongdocs
from evaluation.loaders import LOADERS, cord, gst, invoicebench, load, sroie, stress, wrongdocs
from evaluation.loaders import __main__ as cli
from evaluation.loaders.base import (
    UNREADABLE_TRUTH,
    DatasetMissing,
    EvalBill,
    as_text,
    describe,
    from_bytes,
)
from scripts import get_data


def png(width: int = 400, height: int = 560, colour: str = "white") -> bytes:
    out = io.BytesIO()
    Image.new("RGB", (width, height), colour).save(out, format="PNG")
    return out.getvalue()


GST_LABEL = {
    "invoice_number": "INV-0042", "invoice_date": "2026-03-04", "place_of_supply": "Karnataka",
    "reverse_charge": False, "supply_type": "intra",
    "supplier": {"name": "Made Up Traders", "gstin": "29AAAAA0000A1Z5", "address": "1 Road",
                 "state": "Karnataka", "state_code": "29"},
    "buyer": {"name": "Sample Buyer", "gstin": None, "address": "2 Lane", "state": "Karnataka",
              "state_code": "29"},
    "line_items": [{"description": "Cotton cloth", "hsn_sac": "5208", "quantity": 10,
                    "unit": "MTR", "rate": 120.0, "taxable_value": 1200.0, "gst_rate": 5,
                    "cgst_amount": 30.0, "sgst_amount": 30.0, "igst_amount": None,
                    "total": 1260.0}],
    "totals": {"taxable_value": 1200.0, "cgst": 30.0, "sgst": 30.0, "igst": None,
               "round_off": 0.0, "grand_total": 1260.0},
}


def write_gst(root: Path, group: str = "synthetic", rows: int = 4) -> None:
    folder = root / "gst" / group
    (folder / "images").mkdir(parents=True)
    lines = []
    for n in range(rows):
        name = f"images/b{n}.png"
        (folder / name).write_bytes(png())
        lines.append(json.dumps({
            "file_name": name, "id": f"{group}_{n:04d}", "split": "test" if n % 2 else "val",
            "level": "clean" if n < 3 else "photo", "layout": "classic",
            "supply_type": "intra", "n_items": 1, "attack": group == "injection",
            "attack_style": None, "attack_target": None, "script": "latin",
            "label": json.dumps(GST_LABEL)}))
    (folder / "metadata.jsonl").write_text("\n".join(lines) + "\n", encoding="utf-8")


# ---------- base ----------

def test_as_text_keeps_printed_numbers_without_float_noise():
    assert as_text(1260.0) == "1260"
    assert as_text(0.1 + 0.2) == "0.3"
    assert as_text(12.5) == "12.5"
    assert as_text(True) == "Yes" and as_text(False) == "No"
    assert as_text(None) is None
    assert as_text("  Rs 10 ") == "Rs 10"


def test_dataset_missing_says_how_to_download(tmp_path):
    with pytest.raises(DatasetMissing, match="get_data.py --sets gst"):
        list(gst.load("gst", root=tmp_path))


def test_unknown_set_is_refused():
    with pytest.raises(KeyError, match="unknown set"):
        load("nope")


def test_describe_shows_not_on_bill_and_item_numbers():
    bill = EvalBill("x", "b1", "test", from_bytes(b""),
                    {("supplier.gstin", None): None, ("line_items[].rate", 2): "5"})
    text = describe(bill)
    assert "NOT_ON_BILL" in text and "line_items[2].rate" in text


# ---------- GST ----------

def test_gst_maps_label_to_our_fields(tmp_path):
    write_gst(tmp_path)
    bills = list(gst.load("gst", split="test", root=tmp_path))
    assert [b.bill_id for b in bills] == ["synthetic_0001", "synthetic_0003"]
    truth = bills[0].truth
    assert truth[("invoice_number", None)] == "INV-0042"
    assert truth[("reverse_charge", None)] == "No"
    assert truth[("buyer.gstin", None)] is None  # not printed -> NOT_ON_BILL
    assert truth[("totals.igst", None)] is None
    assert truth[("totals.grand_total", None)] == "1260"
    assert truth[("line_items[].quantity", 1)] == "10"
    assert truth[("line_items[].igst_amount", 1)] is None
    assert bills[0].meta["level"] == "clean"
    assert bills[0].image().startswith(b"\x89PNG")


def test_gst_attack_and_regional_groups(tmp_path):
    write_gst(tmp_path, "injection", rows=2)
    write_gst(tmp_path, "regional", rows=1)
    attack = list(load("attack", root=tmp_path))
    assert len(attack) == 2 and attack[0].dataset == "attack" and attack[0].meta["attack"]
    assert len(list(load("regional", root=tmp_path, limit=5))) == 1


# ---------- InvoiceBenchmark ----------

def write_invoicebench(root: Path) -> None:
    out = root / "invoicebench" / "output"
    (out / "ground_truth").mkdir(parents=True)
    (out / "png").mkdir()
    rows = [("INV-001", "correct", "no"), ("INV-002", "total_error", "no"),
            ("INV-003", "correct", "yes")]
    with (out / "manifest.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(["id", "consistency", "has_discount", "number_format", "layout"])
        for inv, consistency, discount in rows:
            writer.writerow([inv, consistency, discount, "1,234.56", "simple"])
            (out / "png" / f"{inv}.png").write_bytes(png())
            (out / "ground_truth" / f"{inv}.json").write_text(json.dumps({
                "vendor": "Made Up Ltd", "date": "2026-01-02", "rendered_subtotal": 100.0,
                "vat_amount": 20.0, "rendered_total": 130.0 if consistency != "correct"
                else 120.0}), encoding="utf-8")


def test_invoicebench_skips_discount_rows_and_marks_wrong_maths(tmp_path):
    write_invoicebench(tmp_path)
    bills = list(invoicebench.load(root=tmp_path))
    assert [b.bill_id for b in bills] == ["INV-001", "INV-002"]
    assert bills[0].truth[("supplier.name", None)] == "Made Up Ltd"
    assert bills[0].truth[("totals.tax_total", None)] == "20"
    assert bills[1].truth[("totals.grand_total", None)] == "130"  # the printed number
    assert bills[0].meta["maths_wrong"] is False and bills[1].meta["maths_wrong"] is True
    assert len(list(invoicebench.load(root=tmp_path, with_discount=True))) == 3
    assert ("invoice_date", None) not in bills[0].truth  # BRD 12.3: no date for this set


@pytest.mark.parametrize(("text", "want"), [("yes", True), ("True", True), ("1", True),
                                            ("no", False), ("False", False), ("", False)])
def test_invoicebench_reads_discount_words(text, want):
    assert invoicebench.has_discount({"id": "x", "has_discount": text}) is want


def test_invoicebench_refuses_unknown_discount_word():
    with pytest.raises(ValueError, match="neither yes nor no"):
        invoicebench.has_discount({"id": "x", "has_discount": "maybe"})


# ---------- SROIE and CORD (parquet) ----------

def write_parquet(path: Path, rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    pq.write_table(pa.Table.from_pylist(rows), path)


def test_sroie_reads_parquet_rows(tmp_path):
    rows = [{"image": {"bytes": png(), "path": None}, "key": f"X{n:03d}",
             "entities": {"company": "MADE UP SDN BHD", "date": "25/12/2018",
                          "address": "NO 1", "total": "9.00"}} for n in range(5)]
    write_parquet(tmp_path / "sroie" / "data" / "test-00000-of-00001.parquet", rows)
    bills = list(sroie.load(root=tmp_path, limit=3))
    assert [b.bill_id for b in bills] == ["X000", "X001", "X002"]
    assert bills[0].truth == {("supplier.name", None): "MADE UP SDN BHD",
                              ("invoice_date", None): "25/12/2018",
                              ("totals.grand_total", None): "9.00"}
    assert bills[0].image().startswith(b"\x89PNG")


def test_cord_maps_menu_rows_and_totals(tmp_path):
    parse = {"menu": [{"nm": "Nasi Goreng", "cnt": "2", "price": "60.000"},
                      {"nm": ["Es Teh"], "cnt": "1", "price": "8,000"}],
             "sub_total": {"subtotal_price": "68.000", "tax_price": "6.800"},
             "total": {"total_price": "74.800"}}
    row = {"image": {"bytes": png(), "path": None},
           "ground_truth": json.dumps({"gt_parse": parse, "meta": {"image_id": 7}})}
    write_parquet(tmp_path / "cord" / "data" / "test-00000-of-00001.parquet", [row])
    write_parquet(tmp_path / "cord" / "data" / "validation-00000-of-00001.parquet", [row, row])
    bill = next(cord.load(root=tmp_path))
    assert bill.bill_id == "test_7" and bill.meta["number_format"] == "cord"
    assert bill.truth[("line_items[].description", 2)] == "Es Teh"
    assert bill.truth[("line_items[].total", 1)] == "60.000"
    assert bill.truth[("totals.tax_total", None)] == "6.800"
    assert bill.truth[("totals.grand_total", None)] == "74.800"
    assert len(list(cord.load("validation", root=tmp_path))) == 2


def test_cord_single_menu_row_as_dict():
    truth = cord.truth_from_parse({"menu": {"nm": "Kopi", "cnt": "1", "price": "5.000"}})
    assert truth[("line_items[].description", 1)] == "Kopi"


# ---------- wrong documents ----------

def test_wrongdocs_makes_ten_pages_and_loads_them(tmp_path):
    written = make_wrongdocs.make(tmp_path / "wrongdocs")
    assert len(written) == 10
    bills = list(wrongdocs.load(root=tmp_path))
    assert len(bills) == 10 and all(b.meta["expect_flag"] == "NOT_A_BILL" for b in bills)
    assert all(b.truth == {} for b in bills)
    assert Image.open(io.BytesIO(bills[0].image())).size == (1240, 1754)


def test_wrongdocs_missing_says_how_to_make(tmp_path):
    with pytest.raises(FileNotFoundError, match="make_wrongdocs"):
        list(wrongdocs.load(root=tmp_path))
