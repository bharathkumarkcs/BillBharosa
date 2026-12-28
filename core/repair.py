"""Read repairs added after the first test run (DECISIONS D-087). Plain code, no AI.

Each repair fixes one kind of slip seen in Patram's saved answers. It uses only what
Patram itself read on the same page; it never looks at an answer key.

1. Tax column. On a bill that prints only an IGST column, read 1 often puts the IGST
   amount in `cgst_amount`. When read 2 (Patram's own Markdown copy of the page) names
   IGST and never CGST or SGST, an amount found only under CGST is moved to IGST.
2. Date with a time. "20/03/2018 6:41 PM" is the date 20/03/2018 (BRD 6.5).
3. GSTIN placeholders. "Unregistered", "URP", "NA" are not a GSTIN: the buyer has none.
4. Foreign number styles. "Rp 138.000" (dot groups thousands: when every amount with a
   dot has exactly 3 digits after it, the dots are dropped); "159.928,60" (European: dot
   thousands, comma decimal) and "434'010.12" (Swiss apostrophe) become 159928.60 and
   434010.12. Indian amounts ("1,68,850.00") never match these shapes.
5. Item amount. Thermal bills print one "Amount" per item. When a read gives an item
   `total` but no `taxable_value`, and that amount is quantity x rate, it is the taxable
   value (quantity x rate is what taxable value means), so it is moved there.

The pipeline applies these only when `settings.repair_reads` is on (version V4).
"""

from __future__ import annotations

import re
from collections.abc import Mapping, Sequence
from dataclasses import replace

from core.clean import clean_number
from core.decide import ValueReads
from core.markdown_match import BELOW_TAXABLE, match_extra_total
from core.rules.runner import vtype_of
from core.schema import FieldRef, ReadName, ValueType

TAX_FROM, TAX_TO = "cgst", "igst"
_ITEM_TAX = ("line_items[].cgst_amount", "line_items[].igst_amount")
_TOTAL_TAX = ("totals.cgst", "totals.igst")
_IGST = re.compile(r"\bIGST\b", re.IGNORECASE)
_CGST_SGST = re.compile(r"\b(?:CGST|SGST|UTGST)\b", re.IGNORECASE)
_TIME = re.compile(r"\s+\d{1,2}:\d{2}(?::\d{2})?\s*(?:[AaPp]\.?[Mm]\.?)?\s*$")
_NO_GSTIN = re.compile(r"^\s*(?:un-?\s*registered|not\s+registered|urp|n\.?\s*a\.?|nil|none|-+)\s*$",
                       re.IGNORECASE)
_GSTIN_FIELDS = ("supplier.gstin", "buyer.gstin")
_DOT_GROUPED = re.compile(r"^\D*\d{1,3}(?:\.\d{3})+\D*$")
_DOT_DECIMAL = re.compile(r"\d\.\d{1,2}(?!\d)")
_EURO = re.compile(r"^(\D*?)(\d{1,3}(?:\.\d{3})*),(\d{2})(\D*)$")
_ENGLISH = re.compile(r"\d,\d{2,3}\.\d{2}(?!\d)|\d\.\d{2}$")
_SWISS = re.compile(r"(?<=\d)['\u2019](?=\d{3})")


def repair_values(values: Sequence[ValueReads], read2_text: str) -> tuple[ValueReads, ...]:
    """All repairs, in order. Returns new objects; the input is not changed."""
    out = _drop_item_amounts_as_extras(tuple(_extra_from_read2(v, read2_text) for v in values))
    if only_igst_printed(read2_text) or is_inter_state(out):
        out = _move_tax(out, _ITEM_TAX)
        out = _move_tax(out, _TOTAL_TAX)
    out = tuple(_clean_reads(v) for v in out)
    if uses_dot_thousands(out):
        out = tuple(_drop_dots(v) for v in out)
    elif uses_comma_decimals(out):
        out = tuple(_money_map(v, _european) for v in out)
    out = tuple(_money_map(v, _swiss) for v in out)
    out = tuple(_vat_from_read2(v, read2_text) for v in out)
    out = _thermal_items_from_read2(out, read2_text)
    return _move_item_amounts(out)


def _extra_from_read2(v: ValueReads, read2_text: str) -> ValueReads:
    """Read 2's freight/discount looked up only below the taxable value (D-090)."""
    if v.field not in BELOW_TAXABLE or v.reads.get(ReadName.READ2) is None or not read2_text:
        return v
    fixed = match_extra_total(read2_text, v.field, v.reads.get(ReadName.READ1))
    return replace(v, reads={**v.reads, ReadName.READ2: fixed})


_ITEM_AMOUNTS = ("line_items[].total", "line_items[].taxable_value")


def _drop_item_amounts_as_extras(values: tuple[ValueReads, ...]) -> tuple[ValueReads, ...]:
    """A freight/discount amount equal to an item's amount is that item, not a bill charge."""
    items = {clean_number(raw) for v in values if v.field in _ITEM_AMOUNTS
             for raw in v.reads.values() if raw is not None}
    items.discard(None)
    if not items:
        return values

    def fix(v: ValueReads) -> ValueReads:
        if v.field not in BELOW_TAXABLE:
            return v
        reads = {r: (None if raw is not None and clean_number(raw) in items else raw)
                 for r, raw in v.reads.items()}
        return v if reads == v.reads else replace(v, reads=reads)
    return tuple(fix(v) for v in values)


_GSTIN_STATE = re.compile(r"^\s*(\d{2})[A-Z]{5}\d{4}[A-Z]")
_MIN_GSTIN_READS = 2
_PAGE_READS = (ReadName.READ1, ReadName.READ2)


def _state_of(v: ValueReads | None) -> str | None:
    """The state code of a GSTIN at least two reads agree on, else None."""
    if v is None:
        return None
    codes = [m.group(1) for raw in v.reads.values() if isinstance(raw, str)
             for m in [_GSTIN_STATE.match(raw.upper())] if m]
    best = max(set(codes), key=codes.count) if codes else None
    return best if best and codes.count(best) >= _MIN_GSTIN_READS else None


def is_inter_state(values: Sequence[ValueReads]) -> bool:
    """Seller and buyer GSTINs in different states, and no SGST read anywhere: by GST law the
    tax is IGST, so CGST amounts read on such a bill belong to IGST (D-093)."""
    by_field = {v.field: v for v in values if v.item_no is None}
    seller, buyer = _state_of(by_field.get("supplier.gstin")), _state_of(by_field.get("buyer.gstin"))
    if not seller or not buyer or seller == buyer:
        return False
    # Only the full-page reads count: a blurred zoom band can put the rate "18" in the SGST box.
    sgst = [raw for v in values if v.field in ("totals.sgst", "line_items[].sgst_amount")
            for r, raw in v.reads.items() if r in _PAGE_READS and raw is not None]
    return not any(clean_number(raw) not in (None, 0) for raw in sgst)


_VAT_LINE = re.compile(r"\b(?:vat|mwst|tva|iva)\b", re.IGNORECASE)
_MIN_VAT_DIGITS = 3
# Read 1 puts a VAT amount in the IGST box too, the one tax head of a VAT bill (D-096).
_VAT_FIELDS = ("totals.tax_total", "totals.igst")


def _vat_from_read2(v: ValueReads, read2_text: str) -> ValueReads:
    """Read 2's matcher knows "total tax" but not "VAT". When a VAT line of the page copy holds
    exactly the digits read 1 found (3325.86 in "VAT (20%): 3.325,86 EUR"), read 2 confirms it
    (D-095; the IGST box too, D-096). Nothing is made up: read 2 only repeats read 1's value when the page shows it."""
    first = v.reads.get(ReadName.READ1)
    if v.field not in _VAT_FIELDS or v.reads.get(ReadName.READ2) is not None \
            or not isinstance(first, str) or not read2_text:
        return v
    digits = re.sub(r"\D", "", first)
    if len(digits) < _MIN_VAT_DIGITS:
        return v
    for line in read2_text.splitlines():
        if _VAT_LINE.search(line) and digits in re.sub(r"\D", "", line):
            return replace(v, reads={**v.reads, ReadName.READ2: first})
    return v


# Thermal receipts print one item over three lines (D-096):
#   Freight Charges (GTA)   7,815.08
#   1 TRIP x 7,815.08
#   HSN 996511 GST 5%
# Read 2's table matcher needs column headers, so it found no items on them.
_QTY_LINE = re.compile(r"^(\d+(?:\.\d+)?)\s*([A-Za-z]{1,6})\s*[x×*]\s*([\d,]+(?:\.\d+)?)"
                       r"(?:\s+(-?[\d,]+\.\d{2}))?$")
_HSN_LINE = re.compile(r"^HSN\s*(\d{4,8})(?:\s+GST\s*(\d{1,2}(?:\.\d+)?)\s*%)?", re.IGNORECASE)
_AMOUNT = re.compile(r"(-?[\d,]+\.\d{2})\s*$")


def _receipt_lines(read2_text: str) -> list[str]:
    """Page-copy lines as text, with table pipes taken out."""
    out = []
    for line in read2_text.splitlines():
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        text = " ".join(c for c in cells if c)
        if text and not set(text) <= set("-: "):
            out.append(text)
    return out


def thermal_items(read2_text: str) -> list[dict[str, str]]:
    """Items written as name+amount / qty unit x rate / HSN line; [] if the page has none."""
    lines, items = _receipt_lines(read2_text or ""), []
    for i, line in enumerate(lines):
        qty = _QTY_LINE.match(line)
        if not qty or i == 0:
            continue
        head = lines[i - 1]
        amount = _AMOUNT.search(head)
        value = qty.group(4) or (amount.group(1) if amount else None)
        description = head[:amount.start()].strip() if amount else head
        if value is None or not description or _HSN_LINE.match(description):
            continue
        item = {"description": description, "taxable_value": value,
                "quantity": qty.group(1), "unit": qty.group(2), "rate": qty.group(3)}
        hsn = _HSN_LINE.match(lines[i + 1]) if i + 1 < len(lines) else None
        if hsn:
            item["hsn_sac"] = hsn.group(1)
            if hsn.group(2):
                item["gst_rate"] = hsn.group(2)
        items.append(item)
    return items


def _thermal_items_from_read2(values: tuple[ValueReads, ...], read2_text: str
                              ) -> tuple[ValueReads, ...]:
    items = thermal_items(read2_text)
    if not items:
        return values

    def fill(v: ValueReads) -> ValueReads:
        key = v.field.removeprefix("line_items[].")
        if key == v.field or not v.item_no or v.item_no > len(items) \
                or v.reads.get(ReadName.READ2) is not None:
            return v
        found = items[v.item_no - 1].get(key)
        return v if found is None else replace(v, reads={**v.reads, ReadName.READ2: found})
    return tuple(fill(v) for v in values)


def merge_page_totals(values: Sequence[ValueReads],
                      page_totals: Mapping[FieldRef, tuple[str | None, float | None]]
                      ) -> tuple[ValueReads, ...]:
    """The whole page's totals read stands in for a totals zoom that found nothing on any
    band (D-097). It only fills a zoom read that ran and gave nothing."""
    if not page_totals:
        return tuple(values)

    def fill(v: ValueReads) -> ValueReads:
        found = page_totals.get((v.field, v.item_no))
        if found is None or ReadName.ZOOM_TOTALS not in v.reads \
                or v.reads[ReadName.ZOOM_TOTALS] is not None:
            return v
        raw, prob = found
        return replace(v, reads={**v.reads, ReadName.ZOOM_TOTALS: raw},
                       min_prob=v.min_prob if v.min_prob is not None else prob)
    return tuple(fill(v) for v in values)


def only_igst_printed(read2_text: str) -> bool:
    return bool(_IGST.search(read2_text or "")) and not _CGST_SGST.search(read2_text or "")


def _move_tax(values: tuple[ValueReads, ...], fields: tuple[str, str]) -> tuple[ValueReads, ...]:
    source, target = fields
    by_ref = {v.ref: v for v in values}
    changed: dict[tuple, ValueReads] = {}
    for v in values:
        if v.field != source:
            continue
        twin = by_ref.get((target, v.item_no))
        if twin is None:
            continue
        moved = {r: raw for r, raw in v.reads.items()
                 if raw is not None and twin.reads.get(r) is None}
        if not moved:
            continue
        changed[v.ref] = replace(v, reads={r: (None if r in moved else raw)
                                           for r, raw in v.reads.items()})
        changed[twin.ref] = replace(twin, reads={**dict(twin.reads), **moved},
                                    min_prob=twin.min_prob if twin.min_prob is not None
                                    else v.min_prob)
    return tuple(changed.get(v.ref, v) for v in values)


def _clean_reads(v: ValueReads) -> ValueReads:
    if v.field == "invoice_date":
        return _map_reads(v, lambda raw: _TIME.sub("", raw).strip() or raw)
    if v.field in _GSTIN_FIELDS:
        return _map_reads(v, lambda raw: None if _NO_GSTIN.match(raw) else raw)
    return v


def uses_dot_thousands(values: Sequence[ValueReads]) -> bool:
    texts = [t for t in _money_texts(values) if "." in t]
    if not texts:
        return False
    return any(_DOT_GROUPED.match(t) for t in texts) and not any(
        _DOT_DECIMAL.search(t) for t in texts)


def _drop_dots(v: ValueReads) -> ValueReads:
    if vtype_of(v.field) is not ValueType.MONEY:
        return v
    return _map_reads(v, lambda raw: raw.replace(".", "") if _DOT_GROUPED.match(raw) else raw)


def _map_reads(v: ValueReads, fix) -> ValueReads:
    reads: Mapping[ReadName, object] = {
        r: (fix(raw) if isinstance(raw, str) else raw) for r, raw in v.reads.items()}
    return v if reads == dict(v.reads) else replace(v, reads=reads)


_AMOUNT_TOLERANCE = 0.05  # rupees, plus 0.1% of the amount for rounding


def _is_qty_times_rate(total: object, qty: object, rate: object) -> bool:
    t, q, r = (clean_number(x) if isinstance(x, str) else None for x in (total, qty, rate))
    if t is None or q is None or r is None:
        return False
    product = float(q) * float(r)
    return abs(float(t) - product) <= _AMOUNT_TOLERANCE + 0.001 * abs(product)


def _move_item_amounts(values: tuple[ValueReads, ...]) -> tuple[ValueReads, ...]:
    by_ref = {v.ref: v for v in values}
    changed: dict[tuple, ValueReads] = {}
    for v in values:
        if v.field != "line_items[].total":
            continue
        taxable = by_ref.get(("line_items[].taxable_value", v.item_no))
        qty = by_ref.get(("line_items[].quantity", v.item_no))
        rate = by_ref.get(("line_items[].rate", v.item_no))
        if taxable is None or qty is None or rate is None:
            continue
        moved = {r: raw for r, raw in v.reads.items()
                 if raw is not None and taxable.reads.get(r) is None
                 and _is_qty_times_rate(raw, qty.reads.get(r), rate.reads.get(r))}
        if not moved:
            continue
        changed[v.ref] = replace(v, reads={r: (None if r in moved else raw)
                                           for r, raw in v.reads.items()})
        changed[taxable.ref] = replace(taxable, reads={**dict(taxable.reads), **moved},
                                       min_prob=taxable.min_prob if taxable.min_prob
                                       is not None else v.min_prob)
    return tuple(changed.get(v.ref, v) for v in values)


def _money_texts(values: Sequence[ValueReads]) -> list[str]:
    """Amounts as Patram wrote them. Read 2's values come out of our own matcher already in
    "15000.00" form, so they say nothing about the page's number style (D-093)."""
    return [raw for v in values if vtype_of(v.field) is ValueType.MONEY
            for r, raw in v.reads.items() if r is not ReadName.READ2 and isinstance(raw, str)]


def uses_comma_decimals(values: Sequence[ValueReads]) -> bool:
    """European style: some amount like 159.928,60 or 12,50 and none like 1,234.50."""
    texts = _money_texts(values)
    return any(_EURO.match(t.strip()) for t in texts) and not any(
        _ENGLISH.search(t.strip()) for t in texts)


def _european(raw: str) -> str:
    m = _EURO.match(raw.strip())
    if not m:
        return raw
    head, whole, cents, tail = m.groups()
    return f"{head}{whole.replace('.', '')}.{cents}{tail}"


def _swiss(raw: str) -> str:
    return _SWISS.sub("", raw)


def _money_map(v: ValueReads, fix) -> ValueReads:
    if vtype_of(v.field) is not ValueType.MONEY:
        return v
    return _map_reads(v, fix)
