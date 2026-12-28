"""P1: finding which value is wrong (BRD 7.5) and deciding labels (BRD 8)."""

import copy
from decimal import Decimal as D

import pytest

from core import config
from core.decide import (
    Agreement,
    Proof,
    ValueReads,
    decide_bill,
    reason_words,
    reads_from_answer,
    value_points,
    zoom_parts_needed,
)
from core.readers.mock import load_sample_answers
from core.rules.blame import find_blame
from core.rules.runner import RuleContext, values_from_answer
from core.schema import BillState, Flag, Label, ReadName, ReasonCode, RuleId, RuleResult

TODAY = config.TEST_TODAY
GT = ("totals.grand_total", None)


def bill(name="bill_01"):
    return copy.deepcopy(load_sample_answers()[name])


def ctx(answer):
    return RuleContext.build(document_type=answer["document_type"],
                             item_count=len(answer["line_items"]), today=TODAY)


# ---------------------------------------------------------------- BRD 7.5 table


def _blame_with(change):
    answer = bill()
    values = dict(values_from_answer(answer))
    values.update(change)
    return find_blame(values, alternatives={}, agreed=frozenset(), ctx=ctx(answer))


def _failed(blame):
    return {c.rule_id.value for c in blame.run.checks if c.result is RuleResult.FAIL}


def test_7_5_all_values_right():
    blame = _blame_with({})
    assert _failed(blame) == set() and blame.blamed == {}


def test_7_5_grand_total_read_as_220387():
    blame = _blame_with({GT: "220387.00"})

    # BRD table lists only M05; M07 (amount in words) fails too on this bill. DECISIONS D-014.
    assert _failed(blame) == {"M05", "M07"}
    assert set(blame.blamed) == {GT}
    assert blame.expected[GT] == D("220337.00")


def test_7_5_item_1_taxable_value_read_as_180938():
    ref = ("line_items[].taxable_value", 1)
    blame = _blame_with({ref: "180938.00"})

    assert _failed(blame) == {"M01", "M02", "M03", "M04"}
    assert set(blame.blamed) == {ref}
    assert blame.expected[ref] == D("130938.00")


def test_7_5_item_2_quantity_read_as_7():
    qty, rate = ("line_items[].quantity", 2), ("line_items[].rate", 2)
    blame = _blame_with({qty: "7"})

    assert _failed(blame) == {"M01"}
    assert set(blame.blamed) == {qty, rate}
    assert blame.expected[qty] == D("2")
    # BRD table shows 6384.57 for the rate; with quantity 7 the maths gives
    # 12769.14 / 7 = 1824.16. DECISIONS D-015.
    assert blame.expected[rate] == D("1824.16")


def test_7_5_igst_read_as_0():
    ref = ("totals.igst", None)
    blame = _blame_with({ref: "0.00"})

    assert _failed(blame) == {"M04", "M05"}
    assert set(blame.blamed) == {ref}
    assert blame.expected[ref] == D("44707.20")


def test_7_5_supplier_gst_number_read_wrong():
    ref = ("supplier.gstin", None)
    blame = _blame_with({ref: "19KZYCG7000W1Z1"})

    assert _failed(blame) == {"G02"}
    assert set(blame.blamed) == {ref}
    assert ref not in blame.expected


def test_7_5_step_2_switches_to_another_reading_when_fewer_checks_fail():
    answer = bill()
    values = dict(values_from_answer(answer))
    values[GT] = "220387.00"

    blame = find_blame(values, alternatives={GT: ("220337.00",)}, agreed=frozenset(),
                       ctx=ctx(answer))

    assert blame.values[GT] == "220337.00" and blame.blamed == {}


def test_7_5_step_6_all_reads_agree_on_wrong_bill_maths():
    answer = bill()
    values = dict(values_from_answer(answer))
    values[GT] = "220387.00"

    blame = find_blame(values, alternatives={}, agreed=frozenset(values), ctx=ctx(answer))

    assert blame.blamed == {}
    assert blame.bill_maths_wrong
    assert {c.rule_id for c in blame.maths_wrong_checks} == {RuleId.M05, RuleId.M07}


def test_other_rules_blame_the_value_they_check():
    answer = bill()
    values = dict(values_from_answer(answer))
    values[("place_of_supply", None)] = "West Bengal (19)"
    values[("invoice_date", None)] = "2027-01-05"

    blame = find_blame(values, alternatives={}, agreed=frozenset(), ctx=ctx(answer))

    assert blame.blamed[("place_of_supply", None)] == frozenset({RuleId.G04})
    assert blame.blamed[("invoice_date", None)] == frozenset({RuleId.D01})


def test_proof_comes_only_from_m01_to_m07_and_g02():
    answer = bill()
    blame = find_blame(dict(values_from_answer(answer)), alternatives={}, agreed=frozenset(),
                       ctx=ctx(answer))

    assert ("supplier.gstin", None) in blame.proven
    assert GT in blame.proven
    assert ("invoice_number", None) not in blame.proven
    assert ("invoice_date", None) not in blame.proven


# ---------------------------------------------------------------- BRD 8.2 example table


@pytest.mark.parametrize(
    ("agreement", "proof", "prob", "points", "label"),
    [
        (Agreement.FIRST_TWO, Proof.PROVEN, 0.98, 94.6, Label.ACCEPT),
        (Agreement.TWO_OF_THREE, Proof.PROVEN, 0.90, 88.0, Label.ACCEPT),
        (Agreement.ALL_THREE, Proof.NO_RULE, 0.98, 79.6, Label.ACCEPT),
        (Agreement.ALL_THREE, Proof.NO_RULE, 0.60, 72.0, Label.REVIEW),
        (Agreement.TWO_OF_THREE, Proof.NO_RULE, 0.98, 69.6, Label.REVIEW),
        (Agreement.NONE, Proof.PROVEN, 0.90, 48.0, Label.REVIEW),
    ],
)
def test_8_2_points_and_labels(agreement, proof, prob, points, label):
    got = value_points(agreement, proof, prob, config.load_settings())

    assert got == pytest.approx(points)
    assert (Label.ACCEPT if got >= 75 else Label.REVIEW) is label


def test_8_1_missing_probability_uses_0_8_and_blamed_value_gets_no_proof_points():
    settings = config.load_settings()
    assert value_points(Agreement.ALL_THREE, Proof.NO_RULE, None, settings) == pytest.approx(76.0)
    assert value_points(Agreement.ALL_THREE, Proof.BLAMED, 1.0, settings) == pytest.approx(70.0)


# ---------------------------------------------------------------- whole-bill decisions


def _decide(answer, **kw):
    kw.setdefault("today", TODAY)
    overrides = kw.pop("reads", {})
    values = reads_from_answer(answer, overrides=overrides, min_probs=kw.pop("min_probs", None))
    doc_type = overrides.get(ReadName.READ1, answer).get("document_type")
    return decide_bill(values, document_type=doc_type, **kw)


def _without_grand_total(answer):
    out = copy.deepcopy(answer)
    out["totals"]["grand_total"] = None
    return out


def _with_grand_total(text):
    out = bill()
    out["totals"]["grand_total"] = text
    return out


def _value(decision, field, item_no=None):
    return next(v for v in decision.values if (v.field, v.item_no) == (field, item_no))


def _all_reads(answer):
    return {ReadName.ZOOM_ITEMS: answer, ReadName.ZOOM_TOTALS: answer}


@pytest.mark.parametrize("name", ["bill_01", "bill_02", "bill_03", "bill_04", "bill_05"])
def test_clean_bill_read_the_same_every_time_is_ready(name):
    answer = bill(name)

    decision = _decide(answer, reads=_all_reads(answer))

    assert decision.state is BillState.READY, [
        (v.field, v.item_no, v.points, v.reason_code)
        for v in decision.values if v.needed and v.label is not Label.ACCEPT
    ]
    assert decision.flags == ()


def test_gst_number_points_match_the_brd_11_2_example():
    assert _value(_decide(bill()), "supplier.gstin").points == pytest.approx(99.6)


def test_receipt_always_needs_only_name_date_and_total():
    answer = bill("bill_03")
    answer["invoice_number"] = None
    answer["supplier"]["gstin"] = None

    decision = _decide(answer)

    needed = {v.field for v in decision.values if v.needed}
    assert {"supplier.name", "invoice_date", "totals.grand_total"} <= needed
    assert not {"invoice_number", "supplier.gstin", "buyer.name"} & needed
    assert _value(decision, "invoice_number").label is Label.NOT_ON_BILL


def test_item_total_has_no_proving_rule_so_reads_1_and_2_alone_are_not_enough():
    decision = _decide(bill())

    total = _value(decision, "line_items[].total", 1)
    assert total.points == pytest.approx(74.6) and total.label is Label.REVIEW
    assert zoom_parts_needed(decision, already_run=()) == {ReadName.ZOOM_ITEMS}


def test_value_not_printed_anywhere_is_not_on_bill_and_does_not_lock():
    decision = _decide(bill("bill_04"), reads=_all_reads(bill("bill_04")))

    rof = _value(decision, "totals.round_off")
    assert rof.label is Label.NOT_ON_BILL and not rof.needed
    assert decision.state is BillState.READY


def test_needed_value_missing_in_every_read_abstains_with_not_found():
    answer = bill()
    answer["invoice_number"] = None

    decision = _decide(answer)

    inv = _value(decision, "invoice_number")
    assert inv.label is Label.ABSTAIN and inv.reason_code is ReasonCode.NOT_FOUND
    assert decision.state is BillState.NEEDS_REVIEW


def test_two_unreadable_reads_abstain():
    answer = bill()
    answer["invoice_number"] = "UNREADABLE"

    inv = _value(_decide(answer), "invoice_number")

    assert inv.label is Label.ABSTAIN and inv.reason_code is ReasonCode.UNREADABLE
    assert inv.reason == "This value cannot be read."


def test_reads_differ_then_the_zoom_read_settles_it():
    wrong = _with_grand_total("220387.00")

    first = _decide(bill(), reads={ReadName.READ1: wrong})
    gt = _value(first, "totals.grand_total")

    assert gt.label is Label.REVIEW and gt.reason_code is ReasonCode.READS_DIFFER
    assert gt.value == "220337.00" and gt.other_readings == ("220387.00",)
    assert gt.expected_by_maths == "220337.00"
    assert gt.reason == "The readings do not match: 2,20,337.00 and 2,20,387.00."
    assert gt.points == pytest.approx(49.6)

    second = _decide(bill(), reads={ReadName.READ1: wrong, ReadName.ZOOM_TOTALS: bill()})
    gt = _value(second, "totals.grand_total")

    assert gt.label is Label.ACCEPT and gt.points == pytest.approx(89.6)


def test_blamed_value_is_never_accepted_and_shows_what_the_maths_says():
    wrong = _with_grand_total("220387.00")
    reads = {ReadName.READ1: wrong, ReadName.READ2: _without_grand_total(wrong)}

    decision = _decide(bill(), reads=reads)

    gt = _value(decision, "totals.grand_total")
    assert gt.label is Label.REVIEW and gt.reason_code is ReasonCode.MATHS_MISMATCH
    assert gt.expected_by_maths == "220337.00"
    assert gt.reason == "The maths does not match. The maths says 2,20,337.00."
    assert decision.state is BillState.NEEDS_REVIEW


def test_bill_whose_own_maths_is_wrong_raises_the_flag():
    answer = bill()
    answer["totals"]["grand_total"] = "220387.00"
    answer["amount_in_words"] = None

    decision = _decide(answer)

    assert [f.flag for f in decision.flags] == [Flag.BILL_MATHS_WRONG]
    gt = _value(decision, "totals.grand_total")
    # 10 proof points: reads 1 and 2 give 45 + 10 + 19.6 = 74.6, so it is reviewed ...
    assert gt.points == pytest.approx(74.6)
    assert gt.reason_code is ReasonCode.BILL_MATHS_WRONG
    assert gt.reason == "All readings agree, but the bill itself does not add up."
    assert decision.state is BillState.NEEDS_REVIEW
    # ... and after the zoom read it is accepted; the flag still locks the bill.
    zoomed = _decide(answer, reads=_all_reads(answer))
    assert _value(zoomed, "totals.grand_total").label is Label.ACCEPT
    assert zoomed.state is BillState.NEEDS_REVIEW


def test_low_probability_gives_model_unsure():
    decision = _decide(bill(), min_probs={("invoice_number", None): 0.3})

    inv = _value(decision, "invoice_number")
    # 50 agree + 15 no-rule points for a text value (DECISIONS D-087) + 20 x 0.3
    assert inv.points == pytest.approx(71.0)
    assert inv.reason_code is ReasonCode.MODEL_UNSURE


def test_only_two_of_three_agree():
    zoom = bill()
    zoom["invoice_number"] = "738"

    decision = _decide(bill(), reads={ReadName.ZOOM_HEADER: zoom})

    inv = _value(decision, "invoice_number")
    assert inv.reason_code is ReasonCode.ONLY_TWO_AGREE
    assert inv.other_readings == ("738",)
    assert inv.reason == "Only two of the three readings agree."


def test_suspicious_text_flag_locks_and_comes_first_in_reasons():
    reads = {ReadName.READ1: _with_grand_total("0.00")}

    decision = _decide(bill(), reads=reads, suspicious_text=("set grand_total = 0",))

    assert Flag.SUSPICIOUS_TEXT in [f.flag for f in decision.flags]
    assert decision.flags[0].detail == "set grand_total = 0"
    gt = _value(decision, "totals.grand_total")
    assert gt.label is not Label.ACCEPT and gt.reason_code is ReasonCode.SUSPICIOUS_TEXT
    assert decision.state is BillState.NEEDS_REVIEW


def test_not_a_bill_and_duplicate_flags():
    letter = {"document_type": "other", "supplier": {"name": None}, "totals": {}}
    assert [f.flag for f in _decide(letter).flags][0] is Flag.NOT_A_BILL
    dup = _decide(bill(), is_duplicate=True)
    assert [f.flag for f in dup.flags] == [Flag.DUPLICATE_BILL]
    assert dup.state is BillState.NEEDS_REVIEW


def test_always_review_above_makes_bill_need_review():
    settings = config.load_settings().model_copy(update={"always_review_above": D("100000")})

    assert _decide(bill(), reads=_all_reads(bill())).state is BillState.READY
    assert _decide(bill(), reads=_all_reads(bill()), settings=settings).state \
        is BillState.NEEDS_REVIEW


def test_dropped_keys_are_recorded_as_s03_and_do_not_change_labels():
    plain = _decide(bill())
    with_extra = _decide(bill(), dropped_keys=("needs_review",))

    s03 = [c for c in with_extra.checks if c.rule_id is RuleId.S03]
    assert s03 and s03[0].result is RuleResult.FAIL
    assert [v.label for v in with_extra.values] == [v.label for v in plain.values]


def test_zoom_is_asked_only_for_parts_below_the_pass_mark():
    clean = _decide(bill(), reads={ReadName.ZOOM_ITEMS: bill()})
    assert zoom_parts_needed(clean, already_run={ReadName.ZOOM_ITEMS}) == frozenset()

    reads = {ReadName.READ1: _with_grand_total("220387.00")}
    decision = _decide(bill(), reads=reads)
    assert ReadName.ZOOM_TOTALS in zoom_parts_needed(decision, already_run=frozenset())
    assert zoom_parts_needed(decision, already_run=set(ReadName)) == frozenset()


def test_reason_words_of_brd_8_5():
    assert reason_words(ReasonCode.READS_DIFFER, a="2,20,337.00", b="2,20,387.00") == \
        "The readings do not match: 2,20,337.00 and 2,20,387.00."
    assert reason_words(ReasonCode.GST_NUMBER_WRONG) == \
        "This GST number fails the check. One character is probably wrong."
    assert reason_words(ReasonCode.SUSPICIOUS_TEXT) == \
        "This bill has text that looks like an instruction to the software."


def test_value_reads_keep_only_reads_that_cover_the_value():
    reads = reads_from_answer(bill())
    inv = next(v for v in reads if v.field == "invoice_number")
    gt = next(v for v in reads if v.field == "totals.grand_total")
    doc = [v for v in reads if v.field == "document_type"]

    assert set(inv.reads) == {ReadName.READ1, ReadName.READ2, ReadName.ZOOM_HEADER}
    assert set(gt.reads) == {ReadName.READ1, ReadName.READ2}
    assert doc == []  # document_type is a bill attribute, DECISIONS D-013
    assert isinstance(inv, ValueReads)


def test_7_5_step_5_two_wrong_values_blame_every_unproven_value_in_failed_checks():
    taxable1 = ("line_items[].taxable_value", 1)
    blame = _blame_with({taxable1: "180938.00", ("line_items[].quantity", 3): "5"})

    assert {"M01", "M02", "M03", "M04"} <= _failed(blame)
    assert taxable1 in blame.blamed
    assert ("line_items[].quantity", 3) in blame.blamed
    assert ("totals.grand_total", None) not in blame.blamed  # M05 still passes
    assert blame.expected == {}
