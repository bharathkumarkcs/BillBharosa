"""Turns an amount in words into a number (rule M07).

Handles Indian amounts: "Two Lakh Twenty Thousand Three Hundred Thirty Seven Rupees Only",
crore, lakh, thousand, hundred, and paise.
"""

from __future__ import annotations

import re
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


def _whole(words: list[str]) -> int | None:
    """Words of one whole number -> int, or None if a word is not understood."""
    if not words:
        return None
    total, current = 0, 0
    for word in words:
        if word in _UNITS:
            current += _UNITS[word]
        elif word in _TENS:
            current += _TENS[word]
        elif word == "hundred":
            current = (current or 1) * 100
        elif word in _SCALES:
            total += (current or 1) * _SCALES[word]
            current = 0
        else:
            return None
    return total + current


def words_to_amount(text: str | None) -> Decimal | None:
    """'Two Lakh Twenty Thousand Three Hundred Thirty Seven Rupees Only' -> 220337.

    Returns None when any word is not understood, so M07 is then not_applicable.
    """
    if not text or not str(text).strip():
        return None
    lowered = str(text).lower().replace("-", " ")
    words = _tokens(lowered)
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
