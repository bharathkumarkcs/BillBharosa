"""Turns an amount in words into a number (rule M07).

Handles Indian amounts: "Two Lakh Twenty Thousand Three Hundred Thirty Seven Rupees Only",
crore, lakh, thousand, hundred, and paise.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from decimal import Decimal

_UNITS = {
    w: i
    for i, w in enumerate(
        "zero one two three four five six seven eight nine ten eleven twelve thirteen "
        "fourteen fifteen sixteen seventeen eighteen nineteen".split()
    )
}
_TENS = {w: 10 * i for i, w in enumerate(
    "_ _ twenty thirty forty fifty sixty seventy eighty ninety".split()) if w != "_"}
_SCALES = {
    "thousand": 1_000,
    "lakh": 100_000, "lakhs": 100_000, "lac": 100_000, "lacs": 100_000,
    "crore": 10_000_000, "crores": 10_000_000,
    "million": 1_000_000,
}
_SKIP = {"rupees", "rupee", "rs", "inr", "only", "and", "indian", "the", "sum", "of"}


@dataclass
class _Group:
    """The part below the next scale word, such as 'three hundred thirty seven'."""

    value: int = 0
    has_hundred: bool = False
    has_tens: bool = False
    has_units: bool = False


def _whole(words: list[str]) -> int | None:
    """Words of one whole number -> int, or None if the words are not a proper number.

    Refuses repeats and wrong order, such as 'one lakh lakh', 'twenty twenty' or
    'one thousand five lakh', so a misread never turns into a confident number.
    """
    if not words:
        return None
    total, last_scale, group = 0, None, _Group()
    for word in words:
        if word in _UNITS:
            value = _UNITS[word]
            if group.has_units or (group.has_tens and value >= 10):
                return None
            group.value += value
            group.has_units = True
        elif word in _TENS:
            if group.has_tens or group.has_units:
                return None
            group.value += _TENS[word]
            group.has_tens = True
        elif word == "hundred":
            if group.has_hundred or not 0 < group.value < 100:
                return None
            group = _Group(value=group.value * 100, has_hundred=True)
        elif word in _SCALES:
            scale = _SCALES[word]
            if group.value == 0 or (last_scale is not None and scale >= last_scale):
                return None
            total += group.value * scale
            last_scale, group = scale, _Group()
        else:
            return None
    return total + group.value


def words_to_amount(text: str | None) -> Decimal | None:
    """'Two Lakh Twenty Thousand Three Hundred Thirty Seven Rupees Only' -> 220337.

    Returns None when any word is not understood, so M07 is then not_applicable.
    """
    if not text or not str(text).strip():
        return None
    lowered = str(text).lower().replace("-", " ")
    words = _tokens(lowered)
    has_digits = bool(re.search(r"[0-9]", lowered))
    if words and has_digits:  # "Rs 5 Lakh" mixes digits and words: not trusted
        return None
    if not words:  # only digits, such as "Rupees 220337 only"
        found = re.search(r"\d[\d,]*(?:\.\d+)?", lowered)
        return Decimal(found.group().replace(",", "")) if found else None
    paise_word = re.search(r"\bpais[ae]\b", lowered)
    if paise_word is None:
        rupees = _whole(words)
        return None if rupees is None else Decimal(rupees)
    rupee_text, sep, paise_text = lowered[: paise_word.start()].rpartition(" and ")
    rupees, paise = _whole(_tokens(rupee_text)), _whole(_tokens(paise_text))
    if not sep or rupees is None or paise is None or paise >= 100:
        return None
    return Decimal(rupees) + Decimal(paise) / 100


def _tokens(text: str) -> list[str]:
    return [w for w in re.findall(r"[a-z]+", text) if w not in _SKIP]
