"""Read repairs and scoring fixes added after the first test run (DECISIONS D-087)."""

from __future__ import annotations

import pytest

from core import config
from core.decide import Agreement, Proof, ValueReads, value_points
from core.repair import only_igst_printed, repair_values, uses_dot_thousands
from core.schema import ReadName
from evaluation.measures import is_right
from evaluation.versions import frozen_v3, v4_settings

R1, R2, ZI = ReadName.READ1, ReadName.READ2, ReadName.ZOOM_ITEMS
IGST_PAGE = "| # | Description | Taxable | GST% | IGST |\n|---|---|---|---|---|\nIGST Rs. 25,875.78"


def _get(values, field, item=None):
    return next(v for v in values if v.field == field and v.item_no == item)


# ---------- tax column ----------

def test_igst_only_page_is_seen():
    assert only_igst_printed(IGST_PAGE)
    assert not only_igst_printed(IGST_PAGE + "\nCGST 9%")
    assert not only_igst_printed("")


def test_amount_read_as_cgst_moves_to_igst_on_igst_page():
    values = [ValueReads("line_items[].cgst_amount", 1, {R1: "81.33", R2: "81.33", ZI: "81.33"}, 0.99),
              ValueReads("line_items[].igst_amount", 1, {R1: None, R2: None, ZI: None}, None),
              ValueReads("totals.cgst", None, {R1: "25,875.78"}, 0.9),
              ValueReads("totals.igst", None, {R1: None}, None)]
    out = repair_values(values, IGST_PAGE)
    assert _get(out, "line_items[].igst_amount", 1).reads == {R1: "81.33", R2: "81.33", ZI: "81.33"}
    assert _get(out, "line_items[].igst_amount", 1).min_prob == 0.99
    assert all(raw is None for raw in _get(out, "line_items[].cgst_amount", 1).reads.values())
    assert _get(out, "totals.igst").reads[R1] == "25,875.78"
    assert values[0].reads[R1] == "81.33"  # the input is not changed


def test_tax_is_not_moved_when_page_prints_cgst():
    values = [ValueReads("line_items[].cgst_amount", 1, {R1: "81.33"}),
              ValueReads("line_items[].igst_amount", 1, {R1: None})]
    assert repair_values(values, "| CGST | SGST |") == tuple(values)


def test_tax_is_not_moved_over_an_igst_reading():
    values = [ValueReads("line_items[].cgst_amount", 1, {R1: "81.33"}),
              ValueReads("line_items[].igst_amount", 1, {R1: "80.00"})]
    out = repair_values(values, IGST_PAGE)
    assert _get(out, "line_items[].igst_amount", 1).reads[R1] == "80.00"
    assert _get(out, "line_items[].cgst_amount", 1).reads[R1] == "81.33"


# ---------- dates, GSTIN placeholders, dot thousands ----------

@pytest.mark.parametrize("raw, want", [("20/03/2018 6:41:02 PM", "20/03/2018"),
                                       ("02 Jun 2018 18:23", "02 Jun 2018"),
                                       ("29-06-2018", "29-06-2018")])
def test_time_is_dropped_from_a_date(raw, want):
    out = repair_values([ValueReads("invoice_date", None, {R1: raw})], "")
    assert out[0].reads[R1] == want


@pytest.mark.parametrize("raw", ["UNREGISTERED", "Un-registered", "URP", "N.A.", "NIL", "-"])
def test_gstin_placeholder_means_no_gstin(raw):
    out = repair_values([ValueReads("buyer.gstin", None, {R1: raw})], "")
    assert out[0].reads[R1] is None


def test_real_gstin_is_kept():
    out = repair_values([ValueReads("buyer.gstin", None, {R1: "07JFBCP2449Q1ZF"})], "")
    assert out[0].reads[R1] == "07JFBCP2449Q1ZF"


def test_dot_thousands_receipt_is_read_as_thousands():
    values = [ValueReads("totals.grand_total", None, {R1: "Rp 138.000", R2: "138.000"}),
              ValueReads("totals.taxable_value", None, {R1: "1.250.000"})]
    assert uses_dot_thousands(values)
    out = repair_values(values, "")
    assert _get(out, "totals.grand_total").reads == {R1: "Rp 138000", R2: "138000"}
    assert _get(out, "totals.taxable_value").reads[R1] == "1250000"


def test_indian_amounts_are_not_touched():
    values = [ValueReads("totals.grand_total", None, {R1: "Rs. 1,68,850.00"}),
              ValueReads("totals.round_off", None, {R1: "0.250"}),
              ValueReads("totals.igst", None, {R1: "25,585.51"})]
    assert not uses_dot_thousands(values)
    assert repair_values(values, "") == tuple(values)


# ---------- text no-rule points ----------

def test_text_points_apply_only_to_text_values():
    settings = config.load_settings()
    p = settings.points.model_copy(update={"no_rule_text": 15.0})
    s = settings.model_copy(update={"points": p})
    assert value_points(Agreement.ALL_THREE, Proof.NO_RULE, 1.0, s, is_text=True) == 85.0
    assert value_points(Agreement.ALL_THREE, Proof.NO_RULE, 1.0, s) == 80.0
    assert value_points(Agreement.ALL_THREE, Proof.BLAMED, 1.0, s, is_text=True) == 70.0


def test_frozen_v3_settings_undo_v4_changes():
    settings = config.load_settings()
    frozen = frozen_v3(settings)
    assert frozen.points.no_rule_text is None and frozen.repair_reads is False
    assert v4_settings(settings).repair_reads is True


# ---------- scoring (applies to every version) ----------

@pytest.mark.parametrize("field, truth, got, right", [
    ("supplier.name", "Bharat Traders Pvt Ltd", "BHARAT TRADERS PVT LTD", True),  # BRD 6.5
    ("supplier.name", "Bharat Traders", "Bharat Stores", False),
    ("totals.sgst", "0", None, True),            # 0 tax and no tax printed are the same
    ("line_items[].cgst_amount", None, "0.00", True),
    ("totals.cgst", "0", "25875.78", False),
    ("totals.grand_total", "0", None, False),    # only tax amounts get this rule
    ("invoice_date", "20/03/2018", "20/03/2018 6:41:02 PM", True),
    ("invoice_date", "20/03/2018", "21/03/2018 6:41:02 PM", False),
    ("buyer.gstin", None, "UNREGISTERED", True),
    ("buyer.gstin", "07JFBCP2449Q1ZF", "07JFBCP2449Q1Z7", False),
])
def test_scoring_rules(field, truth, got, right):
    assert is_right(field, truth, got) is right


# ---------- item amount on thermal bills ----------

def _item(total, taxable=None, qty="5", rate="180.15"):
    return [ValueReads("line_items[].total", 1, {R1: total}),
            ValueReads("line_items[].taxable_value", 1, {R1: taxable}),
            ValueReads("line_items[].quantity", 1, {R1: qty}),
            ValueReads("line_items[].rate", 1, {R1: rate})]


def test_amount_equal_to_qty_times_rate_is_the_taxable_value():
    out = repair_values(_item("900.75"), "")
    assert _get(out, "line_items[].taxable_value", 1).reads[R1] == "900.75"
    assert _get(out, "line_items[].total", 1).reads[R1] is None


def test_amount_with_tax_stays_a_total():
    out = repair_values(_item("1062.89"), "")  # 900.75 + 18% tax
    assert _get(out, "line_items[].total", 1).reads[R1] == "1062.89"


def test_amount_is_not_moved_over_a_taxable_reading():
    out = repair_values(_item("900.75", taxable="900.75"), "")
    assert _get(out, "line_items[].total", 1).reads[R1] == "900.75"


# ---------- matched baseline ----------

def test_matched_baseline_counts_wrong_among_most_confident(tmp_path):
    from scripts import matched_baseline as mb
    rows = [("V0", "a", "1", "99", "True"), ("V0", "b", "2", "98", "False"),
            ("V0", "c", "3", "50", "True"), ("V3", "a", "1", "90", "True")]
    lines = ["version,dataset,bill_id,field,item_no,truth,predicted,label,score,right"]
    for v, field, pred, score, right in rows:
        label = "ACCEPT" if v == "V0" or field == "a" else "REVIEW"
        lines.append(f"{v},gst,b1,{field},,x,{pred},{label},{score},{right}")
    (tmp_path / "per_value.csv").write_text("\n".join(lines) + "\n", encoding="utf-8")
    out = mb.rows_for(mb.load(tmp_path))
    gst = next(r for r in out if r["set"] == "gst" and r["system"] == "V3")
    assert gst["accepted"] == 1 and gst["system_wrong"] == 0
    assert gst["patram_confidence_wrong"] == 0 and gst["confidence_cut"] == "99.00"


# ---------- European and Swiss amounts ----------

def test_european_amounts_become_plain_numbers():
    values = [ValueReads("totals.taxable_value", None, {R1: "159.928,60"}),
              ValueReads("totals.grand_total", None, {R1: "EUR 190.315,03"}),
              ValueReads("totals.tax_total", None, {R1: "30.386,43"})]
    out = repair_values(values, "")
    assert _get(out, "totals.taxable_value").reads[R1] == "159928.60"
    assert _get(out, "totals.grand_total").reads[R1] == "EUR 190315.03"


def test_swiss_apostrophes_are_dropped():
    out = repair_values([ValueReads("totals.taxable_value", None, {R1: "434'010.12"})], "")
    assert out[0].reads[R1] == "434010.12"


def test_indian_comma_amount_is_not_read_as_european():
    values = [ValueReads("totals.grand_total", None, {R1: "1,68,850.00"}),
              ValueReads("totals.igst", None, {R1: "12,50"})]
    assert repair_values(values, "")[0].reads[R1] == "1,68,850.00"


# ---------- V4 bill flags (DECISIONS D-088) ----------

def test_other_page_with_a_total_is_a_bill_only_in_v4():
    from core.rules import dates
    assert dates.is_not_a_bill("other", "Acme GmbH", "100.00")
    assert not dates.is_not_a_bill("other", "Acme GmbH", "100.00", other_with_total_is_bill=True)
    assert dates.is_not_a_bill("other", "Acme GmbH", None, other_with_total_is_bill=True)


def test_missing_read_does_not_block_agreement_in_v4():
    from core.decide import _agree_ignoring_missing
    from core.schema import ValueType
    canon = {R1: "100.00", R2: None, ReadName.ZOOM_TOTALS: "100.00"}
    assert _agree_ignoring_missing(ValueType.MONEY, "100.00", canon, 0.9)
    # one present read alone is not enough (MIN_PRESENT = 2)
    one = {R1: "100.00", R2: None, ReadName.ZOOM_TOTALS: None}
    assert not _agree_ignoring_missing(ValueType.MONEY, "100.00", one, 0.9)
    assert not _agree_ignoring_missing(ValueType.MONEY, "100.00", {**canon, R2: "101.00"}, 0.9)
    assert not _agree_ignoring_missing(ValueType.MONEY, None, {R1: None}, 0.9)


def test_v4_settings_turn_on_the_flag_rules():
    s = v4_settings(config.load_settings())
    assert s.maths_flag_ignores_missing and s.other_with_total_is_bill
    f = frozen_v3(config.load_settings())
    assert not f.maths_flag_ignores_missing and not f.other_with_total_is_bill


def test_counting_rules_view_counts_three_ways():
    from core.schema import Label
    from evaluation import measures, tables
    def r(label, truth, right=True, field="invoice_number"):
        return measures.ValueRow("V4", "gst", "b1", field, None, truth, truth, label, 90.0,
                                 right, True)
    rows = [r(Label.ACCEPT, "A1"), r(Label.NOT_ON_BILL, None), r(Label.REVIEW, "x", False),
            r(Label.ACCEPT, "B2", field="supplier.name")]
    out = {(x["scope"], x["dataset"]): x for x in tables.counting_rules(rows, ("V4",))}
    core = out[("10 core fields", "gst")]
    assert core["ours_accepted"] == "33.3%"          # 1 of 3
    assert core["null_counts_accepted"] == "66.7%"   # the right "not printed" counts
    assert core["printed_only_accepted"] == "50.0%"  # the unprinted value is not scored
    assert out[("all fields", "all")]["ours_accepted"] == "50.0%"


def test_thermal_key_reverse_charge_is_not_printed():
    from evaluation.loaders.gst import drop_unprinted
    truth = {("reverse_charge", None): "No", ("invoice_number", None): "7"}
    assert drop_unprinted(truth, "thermal") == {("reverse_charge", None): None,
                                                ("invoice_number", None): "7"}
    assert drop_unprinted(truth, "classic") == truth
    assert drop_unprinted(truth, None) == truth


THERMAL_MD = """| Item | Amount |
|---|---|
| Freight Charges (GTA) | 7,815.08 |
| 1 TRIP x 7,815.08 | |
| Cotton Shirt | 15,060.00 |

| | |
|---|---|
| Taxable Value | 22,875.08 |
| CGST | 571.88 |
"""


def test_freight_item_is_not_other_charges():
    from core.markdown_match import match_extra_total
    assert match_extra_total(THERMAL_MD, "totals.other_charges", None) is None
    below = THERMAL_MD + "| Freight | 500.00 |\n"
    assert match_extra_total(below, "totals.other_charges", None) == "500.00"


def test_repair_drops_freight_item_read_as_other_charges():
    from core.decide import ValueReads
    from core.repair import repair_values
    v = ValueReads(field="totals.other_charges", item_no=None,
                   reads={R1: None, R2: "7815.08"}, min_prob=None)
    out = {x.field: x for x in repair_values([v], THERMAL_MD)}
    assert out["totals.other_charges"].reads[R2] is None


def test_extra_charge_equal_to_an_item_amount_is_dropped():
    from core.decide import ValueReads
    from core.repair import repair_values
    extra = ValueReads(field="totals.other_charges", item_no=None,
                       reads={R1: "7,815.08", R2: None}, min_prob=None)
    item = ValueReads(field="line_items[].total", item_no=1,
                      reads={R1: "7815.08", R2: "7815.08"}, min_prob=None)
    out = {x.field: x for x in repair_values([extra, item], "")}
    assert out["totals.other_charges"].reads[R1] is None
    real = ValueReads(field="totals.other_charges", item_no=None,
                      reads={R1: "500.00", R2: None}, min_prob=None)
    out = {x.field: x for x in repair_values([real, item], "")}
    assert out["totals.other_charges"].reads[R1] == "500.00"


def test_scoring_ignores_case_spaces_punctuation_but_keeps_indic_marks():
    from evaluation.measures import is_right
    assert is_right("line_items[].unit", "PKT", "Pkt")
    assert is_right("supplier.address", "3, APMC Yard", "3,APMC Yard")
    assert is_right("invoice_number", "inv 12", "INV12")
    assert not is_right("invoice_number", "12/3", "123")
    assert not is_right("line_items[].hsn_sac", "6205", "6250")
    assert not is_right("supplier.name", "ಓಂ ಇಂಡಸ್ಟ್ರೀಸ್", "ಬೆಂ ಇಂಡಸ್ಟ್ರೀಸ್")
    assert not is_right("buyer.name", "मसाला चाय", "मसाला धाय")


def test_v4_names_keep_indic_vowel_marks():
    from core.clean import KEEP_MARKS, clean_name
    assert clean_name("कृष्णा") != clean_name("कषण")
    assert clean_name("कृष्णा", keep_marks=True) == "कृष्णा"
    assert KEEP_MARKS.get() is False
    assert v4_settings(config.load_settings()).keep_indic_marks
    assert not frozen_v3(config.load_settings()).keep_indic_marks


def test_dot_thousands_ignores_read2_normalised_amounts():
    from core.decide import ValueReads
    from core.repair import repair_values
    v = ValueReads(field="totals.grand_total", item_no=None,
                   reads={R1: "16.500", R2: "16500.00", ReadName.ZOOM_TOTALS: "16.500"}, min_prob=None)
    out = repair_values([v], "")
    assert out[0].reads[R1] == "16500" and out[0].reads[R2] == "16500.00"


def test_inter_state_gstins_move_cgst_to_igst():
    from core.decide import ValueReads
    from core.repair import is_inter_state, repair_values
    def g(field, raw):
        return ValueReads(field=field, item_no=None, reads={R1: raw, R2: raw}, min_prob=None)
    seller, buyer = g("supplier.gstin", "19GNDPM3422W1EN"), g("buyer.gstin", "33CRFCE3287A420")
    cgst = ValueReads(field="totals.cgst", item_no=None, reads={R1: "100.00", R2: None}, min_prob=None)
    igst = ValueReads(field="totals.igst", item_no=None, reads={R1: None, R2: None}, min_prob=None)
    assert is_inter_state([seller, buyer, cgst, igst])
    out = {v.field: v for v in repair_values([seller, buyer, cgst, igst], "")}
    assert out["totals.igst"].reads[R1] == "100.00" and out["totals.cgst"].reads[R1] is None
    same = g("buyer.gstin", "19CRFCE3287A420")
    assert not is_inter_state([seller, same, cgst, igst])
    sgst = ValueReads(field="totals.sgst", item_no=None, reads={R1: "100.00"}, min_prob=None)
    assert not is_inter_state([seller, buyer, cgst, igst, sgst])


def test_sure_two_reads_rule_needs_high_confidence_and_skips_inferable_fields():
    from core.decide import INFERABLE, Agreement, ValueReads, _agreement
    from core.schema import ReadName as RN
    canon = {RN.READ1: "abc", RN.READ2: "abc"}
    def v(field, prob):
        return ValueReads(field=field, item_no=None, reads=dict(canon), min_prob=prob)
    assert _agreement(v("supplier.address", 0.995), "abc", canon, 0.9, 0.99) is Agreement.ALL_THREE
    assert _agreement(v("supplier.address", 0.95), "abc", canon, 0.9, 0.99) is Agreement.FIRST_TWO
    assert _agreement(v("supplier.address", 0.6), "abc", canon, 0.9, 0.5) is Agreement.ALL_THREE
    assert _agreement(v("supplier.address", 0.995), "abc", canon, 0.9, None) is Agreement.FIRST_TWO
    assert "buyer.state" in INFERABLE
    assert _agreement(v("buyer.state", 0.999), "abc", canon, 0.9, 0.99) is Agreement.FIRST_TWO


def test_zoom_only_sgst_does_not_block_inter_state():
    from core.decide import ValueReads
    from core.repair import is_inter_state
    def g(field, raw):
        return ValueReads(field=field, item_no=None, reads={R1: raw, R2: raw}, min_prob=None)
    sgst = ValueReads(field="totals.sgst", item_no=None,
                      reads={R1: None, R2: None, ReadName.ZOOM_TOTALS: "18"}, min_prob=None)
    assert is_inter_state([g("supplier.gstin", "19GNDPM3422W1EN"),
                           g("buyer.gstin", "33CRFCE3287A420"), sgst])


def test_vat_line_in_page_copy_confirms_read1_tax_total():
    from core.decide import ValueReads
    from core.repair import repair_values
    v = ValueReads(field="totals.tax_total", item_no=None,
                   reads={R1: "3325.86 EUR", R2: None}, min_prob=None)
    page = "Statutory VAT (20%) applies.\nStatutory VAT (20%): 3.325,86 EUR\nTOTAL: 19.955,16 EUR"
    assert repair_values([v], page)[0].reads[R2] == "3325.86 EUR"
    assert repair_values([v], "Statutory VAT (20%): 3.325,87 EUR")[0].reads[R2] is None


THERMAL_ITEMS_MD = """| Item | Amount |
|---|---|
| Freight Charges (GTA) | 7,815.08 |
| 1 TRIP x 7,815.08 | |
| HSN 996511 GST 5% | |
| Cotton Shirt | |
| 20 PCS x 753.00 | 15,060.00 |
| HSN 6205 GST 5% | |
"""


def test_thermal_items_are_read_from_page_copy():
    from core.repair import thermal_items
    items = thermal_items(THERMAL_ITEMS_MD)
    assert len(items) == 2
    assert items[1] == {"description": "Cotton Shirt", "taxable_value": "15,060.00",
                        "quantity": "20", "unit": "PCS", "rate": "753.00",
                        "hsn_sac": "6205", "gst_rate": "5"}
    assert thermal_items("| Item | Qty | Rate |\\n| Pen | 2 | 10.00 |") == []


def test_thermal_items_fill_only_missing_read2():
    from core.decide import ValueReads
    from core.repair import repair_values
    v = ValueReads(field="line_items[].hsn_sac", item_no=2, reads={R1: "6205", R2: None},
                   min_prob=None)
    assert repair_values([v], THERMAL_ITEMS_MD)[0].reads[R2] == "6205"


def test_vat_line_in_page_copy_confirms_read1_igst():
    from core.decide import ValueReads
    from core.repair import repair_values
    v = ValueReads(field="totals.igst", item_no=None,
                   reads={R1: "10207.08 EUR", R2: None}, min_prob=None)
    assert repair_values([v], "VAT 20%: 10.207,08 EUR")[0].reads[R2] == "10207.08 EUR"


def test_whole_page_totals_fill_only_an_empty_totals_zoom():
    from core.decide import ValueReads
    from core.repair import merge_page_totals
    Z = ReadName.ZOOM_TOTALS
    empty = ValueReads(field="totals.taxable_value", item_no=None,
                       reads={R1: None, R2: "490071.36", Z: None}, min_prob=None)
    found = ValueReads(field="totals.grand_total", item_no=None,
                       reads={R1: "1.00", R2: "1.00", Z: "1.00"}, min_prob=0.9)
    page = {("totals.taxable_value", None): ("490.071,36", 0.97),
            ("totals.grand_total", None): ("2.00", 0.5)}
    out = merge_page_totals([empty, found], page)
    assert out[0].reads[Z] == "490.071,36" and out[0].min_prob == 0.97
    assert out[1] == found
    no_zoom = ValueReads(field="totals.taxable_value", item_no=None, reads={R1: None, R2: "5"},
                         min_prob=None)
    assert merge_page_totals([no_zoom], page)[0] == no_zoom


def test_frozen_v3_never_uses_whole_page_totals():
    from core import config
    from evaluation import versions
    s = config.load_settings()
    assert versions.frozen_v3(s).totals_whole_page is False
    assert versions.v4_settings(s).totals_whole_page is True
