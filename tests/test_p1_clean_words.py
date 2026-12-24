"""P1: cleaning values (BRD 6.5), agreement (BRD 6.6) and amounts in words (rule M07)."""

from datetime import date
from decimal import Decimal

import pytest

from core.clean import (
    UNREADABLE,
    canonical,
    clean_bill_number,
    clean_date,
    clean_gstin,
    clean_money,
    clean_name,
    clean_number,
    display,
    is_missing,
    is_unreadable,
    values_agree,
)
from core.schema import ValueType
from core.words import words_to_amount

# ---------------------------------------------------------------- BRD 6.5 table


@pytest.mark.parametrize(
    ("raw", "money"),
    [
        ("₹2,20,337.00", "220337.00"),
        ("Rs. 2,20,337", "220337.00"),
        ("Rs 175630", "175630.00"),
        ("INR 44,707.20", "44707.20"),
        ("(0.20)", "-0.20"),
        ("-0.2", "-0.20"),
        (" 1 234.5 ", "1234.50"),
        ("12,500.00/-", "12500.00"),
        ("36662.645", "36662.65"),
        ("abc", None),
        (None, None),
    ],
)
def test_money_is_cleaned_to_two_decimals(raw, money):
    got = clean_money(raw)
    assert (None if got is None else str(got)) == money


def test_cord_money_uses_dots_for_thousands():
    assert clean_money("60.000", thousands=".", decimal_point=",") == Decimal("60000.00")
    assert clean_money("1.250,50", thousands=".", decimal_point=",") == Decimal("1250.50")


@pytest.mark.parametrize(("raw", "number"), [("3", "3"), ("28%", "28"), ("2.00", "2"),
                                              ("6,384.57", "6384.57"), ("3 PCS", "3")])
def test_numbers_are_cleaned(raw, number):
    assert format(clean_number(raw).normalize(), "f") == number


@pytest.mark.parametrize(("raw", "gstin"), [("19 kzycg 1000-w1z1", "19KZYCG1000W1Z1"),
                                             ("GSTIN: 27IAVCX4837X1ZE", "27IAVCX4837X1ZE")])
def test_gst_number_keeps_letters_and_digits_in_capitals(raw, gstin):
    assert clean_gstin(raw) == gstin


@pytest.mark.parametrize(
    ("raw", "iso"),
    [
        ("05/04/2025", date(2025, 4, 5)),
        ("5-4-2025", date(2025, 4, 5)),
        ("05.04.25", date(2025, 4, 5)),
        ("2025-04-05", date(2025, 4, 5)),
        ("05 Apr 2025", date(2025, 4, 5)),
        ("5-April-2025", date(2025, 4, 5)),
        ("31/02/2025", None),
        ("13/13/2025", None),
        ("tomorrow", None),
    ],
)
def test_dates_put_the_day_first(raw, iso):
    assert clean_date(raw) == iso


def test_bill_number_is_capitals_trimmed_keeping_slash_and_dash():
    assert clean_bill_number("  kt/25-26/0412 ") == "KT/25-26/0412"


@pytest.mark.parametrize(
    ("a", "b"),
    [
        ("Sri Marketing Private Limited", "sri marketing pvt. ltd."),
        ("Shree  Solutions,", "shree solutions"),
        ("ABC Pvt Ltd", "A.B.C. Private Limited"),
    ],
)
def test_names_compare_after_cleaning(a, b):
    assert clean_name(a) == clean_name(b)


def test_unreadable_words_from_brd_6_4_are_recognised():
    for word in ["UNREADABLE", "unclear", "Not clear", "not visible", "cannot be determined",
                 "I don't know", "[UNREADABLE]"]:
        assert is_unreadable(word)
    assert not is_unreadable("733")
    assert is_missing(None) and is_missing("  ") and is_missing("null")
    assert canonical(ValueType.MONEY, "unclear") == UNREADABLE


# ---------------------------------------------------------------- BRD 6.6


@pytest.mark.parametrize(
    ("vtype", "a", "b", "agree"),
    [
        (ValueType.MONEY, "220337.00", "2,20,337.01", True),
        (ValueType.MONEY, "220337.00", "220337.02", False),
        (ValueType.NUMBER, "3", "3.00", True),
        (ValueType.GSTIN, "19KZYCG1000W1Z1", "19kzycg1000w1z1", True),
        (ValueType.GSTIN, "19KZYCG1000W1Z1", "19KZYCG7000W1Z1", False),
        (ValueType.BILL_NUMBER, "733", " 733 ", True),
        (ValueType.DATE, "05/04/2025", "2025-04-05", True),
        (ValueType.DATE, "05/04/2025", "04/05/2025", False),
        (ValueType.NAME, "Shree Solutions", "Shree Soluti0ns", True),
        (ValueType.NAME, "Shree Solutions", "Sri Marketing", False),
        (ValueType.MONEY, "220337.00", None, False),
        (ValueType.MONEY, None, None, True),
        (ValueType.MONEY, "UNREADABLE", "UNREADABLE", False),
    ],
)
def test_two_reads_agree_as_brd_6_6_says(vtype, a, b, agree):
    assert values_agree(vtype, canonical(vtype, a), canonical(vtype, b)) is agree


def test_money_is_shown_in_indian_style():
    assert display(ValueType.MONEY, "220337.00") == "2,20,337.00"
    assert display(ValueType.NAME, "Shree Solutions") == "Shree Solutions"


# ---------------------------------------------------------------- amount in words


@pytest.mark.parametrize(
    ("words", "amount"),
    [
        ("Two Lakh Twenty Thousand Three Hundred Thirty Seven", "220337"),
        ("Rupees Two Lakh Twenty Thousand Three Hundred Thirty Seven Only", "220337"),
        ("Twenty Three Thousand Thirty-Seven Rupees Only", "23037"),
        ("One Crore Five Lakhs and Ten Rupees", "10500010"),
        ("Two Hundred Fifty Two Rupees and Fifty Paise Only", "252.50"),
        ("INR Thirty Thousand Three Hundred Twenty Six only", "30326"),
        ("One Hundred Thousand", "100000"),
        ("Zero", "0"),
        ("Rupees 220337 only", "220337"),
        ("Two Lakh Twenty Thousand and some", None),
        ("", None),
        (None, None),
    ],
)
def test_words_turn_into_amounts(words, amount):
    got = words_to_amount(words)
    assert got == (None if amount is None else Decimal(amount))
