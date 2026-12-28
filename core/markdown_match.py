"""Finds each value in the read-2 Markdown page (BRD 6.6).

Read 2 is a full page, not JSON. For each value, code looks for the same value in the
text. For totals, the row must also contain a label such as "grand total". If that row
has a different number, that number becomes the "other reading".
"""

from __future__ import annotations

import html
import re
from collections.abc import Mapping
from dataclasses import dataclass

from rapidfuzz import fuzz

from core.clean import (
    UNREADABLE,
    clean_date,
    clean_money,
    clean_name,
    money_text,
    values_agree,
)
from core.schema import ITEM_KEYS, ITEM_PREFIX, FieldRef, ValueType

UNREADABLE_MARK = "[unreadable]"
_NUMBER = re.compile(r"(?<![0-9.,])\(?-?[0-9][0-9,]*(?:\.[0-9]+)?\)?(?![0-9.,]*\s*%)")
_DATE = re.compile(
    r"\b\d{4}-\d{1,2}-\d{1,2}\b|\b\d{1,2}[/.\-]\d{1,2}[/.\-]\d{2,4}\b"
    r"|\b\d{1,2}[\s\-]*[A-Za-z]{3,9}[\s\-,]*\d{2,4}\b"
)
_TAG = re.compile(r"<[^>]+>")
_TR = re.compile(r"<tr[^>]*>(.*?)</tr>", re.IGNORECASE | re.DOTALL)
_CELL = re.compile(r"<t[dh][^>]*>(.*?)</t[dh]>", re.IGNORECASE | re.DOTALL)
_PIPE_SEPARATOR = re.compile(r"^:?-+:?$")
_PIPE_SPLIT = re.compile(r"(?<!\\)\|")
_NUMBER_WITH_UNIT = re.compile(r"^\s*(-?[0-9][0-9,]*(?:\.[0-9]+)?)\s*[A-Za-z./]{1,6}\s*$")
_TOTAL_ROW = re.compile(r"\b(total|grand|round)\b", re.IGNORECASE)
JOINED_TAX = "cgst+sgst"  # one column holding both amounts, e.g. "1021.20+1021.20" (D-061)
SIMILAR = 90

# Labels that a totals row must carry (BRD 6.6). Specific labels come first.
TOTAL_LABELS: dict[str, tuple[str, ...]] = {
    "totals.grand_total": ("grand total", "total amount", "invoice total", "net amount",
                           "amount payable", "total payable", "net payable"),
    "totals.taxable_value": ("taxable", "sub total", "subtotal", "sub-total"),
    "totals.cgst": ("cgst",),
    "totals.sgst": ("sgst", "utgst"),
    "totals.igst": ("igst",),
    "totals.round_off": ("round off", "round-off", "roundoff", "rounding"),
    "totals.tax_total": ("total tax", "tax total", "tax amount", "total gst"),
    "totals.discount": ("discount",),
    "totals.other_charges": ("freight", "other charges", "packing", "shipping"),
}
_OTHER_TOTAL_WORDS = ("taxable", "sub", "cgst", "sgst", "igst", "tax", "round", "discount",
                      "freight", "charges", "words")

# Item column headers -> item key; checked in this order.
_ITEM_HEADERS: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("hsn_sac", ("hsn", "sac")),
    ("cgst_amount", ("cgst",)),
    ("sgst_amount", ("sgst", "utgst")),
    ("igst_amount", ("igst",)),
    ("gst_rate", ("gst%", "gst %", "gst_rate", "gst rate", "tax %", "tax%", "rate %")),
    ("quantity", ("qty", "quantity")),
    ("unit", ("unit", "uom")),
    ("taxable_value", ("taxable", "amount", "value")),
    ("total", ("total",)),
    ("rate", ("rate", "price")),
    ("description", ("description", "item", "particular", "product", "goods", "name")),
)


@dataclass(frozen=True)
class Page:
    lines: tuple[str, ...]  # plain text lines, tags removed
    rows: tuple[tuple[str, ...], ...]  # table rows as cells
    flat_upper: str  # letters and digits only, in capitals (for GST numbers)


def _pipe_rows(markdown: str) -> list[tuple[str, ...]]:
    """Markdown pipe-table rows. Patram 1.5 writes these even when asked for HTML (D-061)."""
    rows = []
    for line in markdown.splitlines():
        line = line.strip()
        if not line.startswith("|") or line.count("|") < 2:
            continue
        inner = line[1:-1] if line.endswith("|") and not line.endswith("\\|") else line[1:]
        cells = [" ".join(html.unescape(_TAG.sub(" ", c.replace("\\|", "|"))).split())
                 for c in _PIPE_SPLIT.split(inner)]
        if all(_PIPE_SEPARATOR.match(c.replace(" ", "")) for c in cells if c) and any(cells):
            continue
        rows.append(tuple(cells))
    return rows


def parse_page(markdown: str) -> Page:
    rows = []
    for tr in _TR.findall(markdown):
        cells = [html.unescape(_TAG.sub(" ", c)).strip() for c in _CELL.findall(tr)]
        rows.append(tuple(" ".join(c.split()) for c in cells))
    rows += _pipe_rows(markdown)
    text = html.unescape(_TAG.sub("\n", markdown))
    lines = tuple(" ".join(ln.lstrip("#*- ").split()) for ln in text.splitlines()
                  if ln.strip())
    flat = re.sub(r"[^0-9A-Z]", "", html.unescape(_TAG.sub(" ", markdown)).upper())
    return Page(lines=lines, rows=tuple(rows), flat_upper=flat)


def _numbers(text: str) -> list[str]:
    out = []
    for raw in _NUMBER.findall(text):
        amount = clean_money(raw)
        if amount is not None:
            out.append(money_text(amount))
    return out


# --------------------------------------------------------------------------
# Totals
# --------------------------------------------------------------------------


# A grand-total label in a row with one of these words is a pre-tax total ("Total Amount
# Before Tax"), so it is not the grand total.
_PRE_TAX_WORDS = ("before", "excl", "without", "taxable", "sub total", "subtotal", "sub-total")


# Extra amounts that follow the taxable value on a bill; above it, a row with "Freight" is an
# item ("Freight Charges (GTA)"), not a bill total (V4 repair, DECISIONS D-090).
BELOW_TAXABLE = ("totals.other_charges", "totals.discount")


def _after_taxable(texts: list[str]) -> list[str]:
    labels = TOTAL_LABELS["totals.taxable_value"]
    for i, text in enumerate(texts):
        if any(lb in text.lower() for lb in labels):
            return texts[i:]
    return texts


def _total_rows(page: Page, field: str, below_taxable: bool = False) -> list[str]:
    table_rows = [" ".join(r) for r in page.rows]
    lines = list(page.lines)
    if below_taxable and field in BELOW_TAXABLE:
        table_rows, lines = _after_taxable(table_rows), _after_taxable(lines)
    rows = table_rows + lines
    labels = TOTAL_LABELS[field]
    labelled = [r for r in rows if any(lb in r.lower() for lb in labels)]
    if field != "totals.grand_total":
        return labelled
    labelled = [r for r in labelled if not any(w in r.lower() for w in _PRE_TAX_WORDS)]
    if labelled:
        # The first labels ("grand total") are the surest, so their rows come first.
        return sorted(labelled, key=lambda r: min(i for i, lb in enumerate(labels)
                                                  if lb in r.lower()))
    # A plain "Total" row counts for the grand total only if no other total label is in it.
    return [r for r in rows if re.search(r"\btotal\b", r, re.IGNORECASE)
            and not any(w in r.lower() for w in _OTHER_TOTAL_WORDS)]


def _match_total(page: Page, field: str, candidate: str | None,
                 below_taxable: bool = False) -> str | None:
    rows = _total_rows(page, field, below_taxable)
    for row in rows:
        if candidate and any(values_agree(ValueType.MONEY, candidate, n)
                             for n in _numbers(row)):
            return candidate
    for row in rows:
        numbers = _numbers(row)
        if numbers:
            return numbers[-1]  # the amount is the last number in a totals row
        if UNREADABLE_MARK in row.lower():
            return UNREADABLE
    return None


# --------------------------------------------------------------------------
# Items
# --------------------------------------------------------------------------


def _header_map(cells: tuple[str, ...]) -> dict[int, str]:
    mapping: dict[int, str] = {}
    for col, cell in enumerate(cells):
        low = cell.lower()
        if "cgst" in low and ("sgst" in low or "utgst" in low):
            mapping[col] = JOINED_TAX
            continue
        for key, words in _ITEM_HEADERS:
            if key not in mapping.values() and any(w in low for w in words):
                mapping[col] = key
                break
    return mapping


def _item_table(page: Page) -> tuple[dict[int, str], list[tuple[str, ...]]]:
    for i, row in enumerate(page.rows):
        mapping = _header_map(row)
        if {"quantity", "description"} <= set(mapping.values()) or len(mapping) >= 4:
            items = []
            for data in page.rows[i + 1:]:
                if len(data) < len(row) - 1 or not _numbers(" ".join(data)):
                    break
                if not data[0].strip() and (len(data) < 2 or not data[1].strip()
                                            or _TOTAL_ROW.search(" ".join(data))):
                    break  # a totals row padded with empty cells (pipe tables have no colspan)
                items.append(data)
            return mapping, items
    return {}, []


def _match_item(mapping: dict[int, str], items: list[tuple[str, ...]], key: str,
                item_no: int, vtype: ValueType, candidate: str | None) -> str | None:
    if item_no > len(items):
        return None
    row = items[item_no - 1]
    column = next((col for col, k in mapping.items() if k == key), None)
    part = None
    if column is None and key in ("cgst_amount", "sgst_amount"):
        column = next((col for col, k in mapping.items() if k == JOINED_TAX), None)
        part = 0 if key == "cgst_amount" else 1
    if column is None or column >= len(row):
        if candidate and candidate.lower() in " ".join(row).lower():
            return candidate
        return None
    cell = row[column].strip()
    if part is not None:
        pieces = re.split(r"\s*[+/]\s*", cell)
        cell = pieces[part] if len(pieces) == 2 else ""
    if not cell:
        return None
    if UNREADABLE_MARK in cell.lower():
        return UNREADABLE
    if candidate and values_agree(vtype, candidate, _canon_cell(vtype, cell)):
        return candidate
    return cell


def _canon_cell(vtype: ValueType, cell: str) -> str:
    from core.clean import canonical, clean_number

    if vtype in (ValueType.MONEY, ValueType.NUMBER) and clean_number(cell) is None:
        unit = _NUMBER_WITH_UNIT.match(cell)
        if unit:  # "80 MTR": the quantity with its unit in one cell
            return canonical(vtype, unit.group(1)) or cell
    return canonical(vtype, cell) or cell


# --------------------------------------------------------------------------
# Header values
# --------------------------------------------------------------------------


def _match_text(page: Page, vtype: ValueType, candidate: str) -> str | None:
    if vtype is ValueType.GSTIN:
        return candidate if candidate in page.flat_upper else None
    if vtype is ValueType.DATE:
        wanted = clean_date(candidate)
        found = {clean_date(d) for line in page.lines for d in _DATE.findall(line)}
        return candidate if wanted is not None and wanted in found else None
    if vtype is ValueType.BILL_NUMBER or len(candidate) <= 3:
        pattern = re.compile(rf"(?<![A-Za-z0-9]){re.escape(candidate)}(?![A-Za-z0-9])",
                             re.IGNORECASE)
        return candidate if any(pattern.search(ln) for ln in page.lines) else None
    if vtype is ValueType.YES_NO:
        return candidate if any("reverse charge" in ln.lower()
                                and candidate.lower() in ln.lower().split()
                                for ln in page.lines) else None
    wanted = clean_name(candidate)
    if not wanted:
        return None
    for line in page.lines:
        cleaned = clean_name(line)
        if cleaned and fuzz.partial_ratio(wanted, cleaned) >= SIMILAR:
            return candidate
    return None


def match_extra_total(markdown: str, field: str, candidate: str | None) -> str | None:
    """Read 2's value of an extra amount (BELOW_TAXABLE), looking only below the taxable value."""
    return _match_total(parse_page(markdown), field, candidate, below_taxable=True)


def match_read2(markdown: str, candidates: Mapping[FieldRef, str | None],
                vtypes: Mapping[str, ValueType]) -> dict[FieldRef, str | None]:
    """Read 2's reading of each value: the candidate if found, another reading, or None."""
    page = parse_page(markdown)
    mapping, items = _item_table(page)
    out: dict[FieldRef, str | None] = {}
    for ref, candidate in candidates.items():
        field, item_no = ref
        cand = None if candidate == UNREADABLE else candidate
        vtype = vtypes[field]
        if field in TOTAL_LABELS:
            out[ref] = _match_total(page, field, cand)
        elif field.startswith(ITEM_PREFIX) and item_no is not None:
            key = field[len(ITEM_PREFIX):]
            out[ref] = (_match_item(mapping, items, key, item_no, vtype, cand)
                        if key in ITEM_KEYS else None)
        elif cand is None:
            out[ref] = None
        else:
            out[ref] = _match_text(page, vtype, cand)
    return out
