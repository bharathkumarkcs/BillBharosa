"""Safety rules S02 to S04 (BRD 7.4).

S01 is a design rule: labels and approvals come only from code and people.
S05 (file checks) lives in core/intake.py.
"""

from __future__ import annotations

import re
from collections.abc import Iterable, Mapping
from decimal import Decimal
from typing import Any

from core.schema import (
    ITEM_KEYS,
    PARTY_KEYS,
    READ1_TOP_KEYS,
    TOTALS_KEYS,
    ZOOM_HEADER_FIELDS,
    FieldRef,
    ReadName,
    RuleCheck,
    RuleId,
    RuleResult,
)

GRAND_TOTAL: FieldRef = ("totals.grand_total", None)
ZERO = Decimal("0")


def find_suspicious(text: str | None, patterns: Iterable[re.Pattern[str]] | None = None
                    ) -> tuple[str, ...]:
    """S02: every line of the read-2 text that looks like an instruction, exactly as written."""
    if not text:
        return ()
    if patterns is None:
        from core.config import load_safety_patterns

        patterns = load_safety_patterns()
    pats = tuple(patterns)
    lines = [ln.strip() for ln in text.splitlines() if ln.strip()]
    hits = [any(p.search(ln) for p in pats) for ln in lines]
    found: list[str] = []
    for i, line in enumerate(lines):
        if hits[i]:
            found.append(line)
        elif i + 1 < len(lines) and not hits[i + 1]:
            # An instruction may wrap onto the next line; report both lines exactly.
            joined = f"{line} {lines[i + 1]}"
            if any(p.search(joined) for p in pats):
                found.append(f"{line}\n{lines[i + 1]}")
    return tuple(found)


def _split_dict(raw: Mapping[str, Any], allowed: tuple[str, ...], prefix: str,
                nested: Mapping[str, Any]) -> tuple[dict[str, Any], list[str]]:
    clean: dict[str, Any] = {}
    dropped: list[str] = []
    for key, value in raw.items():
        path = f"{prefix}{key}"
        if key not in allowed:
            dropped.append(path)
        elif key in nested and isinstance(value, Mapping):
            sub, sub_dropped = _split_dict(value, nested[key], f"{path}.", {})
            clean[key] = sub
            dropped.extend(sub_dropped)
        elif key in nested and isinstance(value, list):
            rows = []
            for i, row in enumerate(value):
                if isinstance(row, Mapping):
                    sub, sub_dropped = _split_dict(row, nested[key], f"{path}[{i}].", {})
                    rows.append(sub)
                    dropped.extend(sub_dropped)
                else:
                    rows.append(row)
            clean[key] = rows
        else:
            clean[key] = value
    return clean, dropped


_READ1_NESTED = {"supplier": PARTY_KEYS, "buyer": PARTY_KEYS, "line_items": ITEM_KEYS,
                 "totals": TOTALS_KEYS}
_LAYOUTS: dict[ReadName, tuple[tuple[str, ...], dict[str, tuple[str, ...]]]] = {
    ReadName.READ1: (READ1_TOP_KEYS, _READ1_NESTED),
    ReadName.ZOOM_HEADER: (tuple(ZOOM_HEADER_FIELDS), {}),
    ReadName.ZOOM_ITEMS: (("line_items",), {"line_items": ITEM_KEYS}),
    ReadName.ZOOM_TOTALS: (TOTALS_KEYS, {}),
}


def split_known_keys(raw: Mapping[str, Any], read: ReadName
                     ) -> tuple[dict[str, Any], tuple[str, ...]]:
    """S03: keep only the listed JSON keys; return the clean dict and the dropped key paths."""
    allowed, nested = _LAYOUTS[ReadName(read)]
    clean, dropped = _split_dict(raw, allowed, "", nested)
    return clean, tuple(dropped)


def s03_check(dropped: tuple[str, ...]) -> RuleCheck:
    """Records dropped keys. It never changes a label (AT21)."""
    if not dropped:
        return RuleCheck(RuleId.S03, RuleResult.PASS, ())
    return RuleCheck(RuleId.S03, RuleResult.FAIL, (), detail="dropped: " + ", ".join(dropped))


def check_s04(grand_total: Decimal | None, item_amounts: Iterable[Decimal | None]) -> RuleCheck:
    """A grand total of 0 or less, when any item has an amount, is fail."""
    amounts = [a for a in item_amounts if a is not None]
    if grand_total is None or not amounts:
        return RuleCheck(RuleId.S04, RuleResult.NOT_APPLICABLE, (GRAND_TOTAL,))
    bad = grand_total <= ZERO and any(a > ZERO for a in amounts)
    return RuleCheck(RuleId.S04, RuleResult.FAIL if bad else RuleResult.PASS, (GRAND_TOTAL,))
