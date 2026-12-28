"""Turns Patram's JSON answers into values (BRD 6.4).

- Remove code fences and take the first JSON object.
- Drop any key that is not listed, and record rule S03.
- Find where each value sits in the answer text, so its `min_prob` is the lowest
  token probability inside that value only.
"""

from __future__ import annotations

import difflib

import json
import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any

from core.rules.safety import split_known_keys
from core.schema import (
    ITEM_PREFIX,
    ZOOM_HEADER_FIELDS,
    FieldRef,
    ReadName,
    TokenProb,
)

_FENCE = re.compile(r"```(?:json)?", re.IGNORECASE)
_LITERAL = re.compile(r"-?\d+(?:\.\d+)?(?:[eE][+-]?\d+)?|true|false|null")
_WS = re.compile(r"\s*")
MAX_ANSWER_CHARS = 100_000  # a real answer is a few thousand characters


def _no_constants(name: str) -> Any:
    raise ValueError(f"{name} is not a value")  # NaN and Infinity are not JSON values here


_DECODER = json.JSONDecoder(parse_constant=_no_constants)


@dataclass(frozen=True)
class ParsedJson:
    data: dict[str, Any]  # only the listed keys (S03)
    dropped: tuple[str, ...]  # key paths that were dropped
    value_probs: Mapping[str, float]  # "totals.grand_total" -> lowest token probability
    # The same with split Indian-script letters lined up; filled only when value_probs is
    # empty because of them. Used by V4 only, so V0-V3 stay as frozen (DECISIONS D-099).
    split_probs: Mapping[str, float] = field(default_factory=dict)

    @property
    def min_prob(self) -> float | None:
        return min(self.value_probs.values()) if self.value_probs else None


def extract_json(text: str) -> tuple[dict[str, Any], int] | None:
    """The first JSON object in the text and where it starts, or None."""
    if len(text) > MAX_ANSWER_CHARS:
        return None
    cleaned = _FENCE.sub(lambda m: " " * len(m.group()), text)  # keep offsets unchanged
    for start in (m.start() for m in re.finditer(r"\{", cleaned)):
        try:
            obj, _ = _DECODER.raw_decode(cleaned, start)
        except (ValueError, RecursionError):  # JSONDecodeError, huge ints, NaN, deep nesting
            continue
        if isinstance(obj, dict):
            return obj, start
    return None


# --------------------------------------------------------------------------
# Where each value sits in the text
# --------------------------------------------------------------------------


def _skip(s: str, i: int) -> int:
    match = _WS.match(s, i)
    return match.end() if match else i


def _walk(s: str, i: int, path: str, spans: dict[str, tuple[int, int]]) -> int:
    """Walk one JSON value starting at s[i]; record (start, end) of every scalar leaf."""
    i = _skip(s, i)
    ch = s[i]
    if ch == "{":
        i = _skip(s, i + 1)
        if s[i] == "}":
            return i + 1
        while True:
            key, i = json.decoder.scanstring(s, i + 1)
            i = _skip(s, i) + 1  # past ':'
            i = _skip(s, _walk(s, i, f"{path}.{key}" if path else key, spans))
            if s[i] == "}":
                return i + 1
            i = _skip(s, i + 1)  # past ','
    if ch == "[":
        i = _skip(s, i + 1)
        index = 0
        if s[i] == "]":
            return i + 1
        while True:
            i = _skip(s, _walk(s, i, f"{path}[{index}]", spans))
            if s[i] == "]":
                return i + 1
            i, index = _skip(s, i + 1), index + 1
    if ch == '"':
        _, end = json.decoder.scanstring(s, i + 1)
        spans[path] = (i + 1, end - 1)
        return end
    match = _LITERAL.match(s, i)
    if match is None:
        raise ValueError(f"unexpected JSON at {i}")
    if match.group() != "null":
        spans[path] = (match.start(), match.end())
    return match.end()


def value_spans(text: str, start: int) -> dict[str, tuple[int, int]]:
    spans: dict[str, tuple[int, int]] = {}
    _walk(text, start, "", spans)
    return spans


def _token_spans(text: str, tokens: Sequence[TokenProb]) -> list[tuple[int, int]] | None:
    """Where each token starts and ends in `text`. A letter of an Indian script is often
    split over several tokens that each decode to U+FFFD alone; those pieces are lined up
    with the letters they stand for (DECISIONS D-099), each piece reaching at least the
    letter it is part of. None if the tokens cannot be lined up."""
    joined = "".join(t.token for t in tokens)
    spans, pos = [], 0
    if joined == text:
        for t in tokens:
            spans.append((pos, pos + len(t.token)))
            pos += len(t.token)
        return spans
    if "\ufffd" not in joined:
        return None
    matcher = difflib.SequenceMatcher(None, joined, text, autojunk=False)
    blocks = matcher.get_opcodes()
    if any(tag != "equal" and "\ufffd" not in joined[i1:i2] for tag, i1, i2, _, _ in blocks):
        return None  # a real difference, not only split letters

    def to_text(i: int, up: bool) -> int:
        for _, i1, i2, j1, j2 in blocks:
            if i1 <= i <= i2:
                if i2 == i1:
                    return j1
                scaled = (i - i1) * (j2 - j1)
                return j1 + (-(-scaled // (i2 - i1)) if up else scaled // (i2 - i1))
        return len(text)

    for t in tokens:
        end = pos + len(t.token)
        spans.append((to_text(pos, up=False), to_text(end, up=True)))
        pos = end
    return spans


def value_probs(text: str, start: int, tokens: Sequence[TokenProb] | None,
                split_letters: bool = False) -> dict[str, float]:
    """Lowest token probability inside each value. Empty if the tokens do not spell the text
    (with `split_letters`, letters split over U+FFFD tokens are lined up first)."""
    if not tokens:
        return {}
    if split_letters or "".join(t.token for t in tokens) == text:
        token_spans = _token_spans(text, tokens)
    else:
        token_spans = None
    if token_spans is None:
        return {}
    try:
        spans = value_spans(text, start)
    except (ValueError, RecursionError, IndexError):
        return {}  # no probabilities: the 0.8 default applies
    probs: dict[str, float] = {}
    for path, (lo, hi) in spans.items():
        if hi <= lo:
            continue
        inside = [token.prob for token, (begin, end) in zip(tokens, token_spans)
                  if end > lo and begin < hi]
        if inside:
            probs[path] = min(inside)
    return probs


def parse_json_answer(text: str, tokens: Sequence[TokenProb] | None, read: ReadName
                      ) -> ParsedJson | None:
    """None when the text holds no JSON object (the caller asks once more)."""
    found = extract_json(text)
    if found is None:
        return None
    obj, start = found
    data, dropped = split_known_keys(obj, read)
    probs = value_probs(text, start, tokens)
    kept = {path: p for path, p in probs.items() if _kept(path, data)}
    split = {} if kept else {path: p for path, p in
                             value_probs(text, start, tokens, split_letters=True).items()
                             if _kept(path, data)}
    return ParsedJson(data=data, dropped=dropped, value_probs=kept, split_probs=split)


def _kept(path: str, data: Mapping[str, Any]) -> bool:
    node: Any = data
    for part in re.findall(r"[^.\[\]]+|\[\d+\]", path):
        if part.startswith("["):
            index = int(part[1:-1])
            if not isinstance(node, list) or index >= len(node):
                return False
            node = node[index]
        else:
            if not isinstance(node, Mapping) or part not in node:
                return False
            node = node[part]
    return True


# --------------------------------------------------------------------------
# From a read's JSON paths to field references
# --------------------------------------------------------------------------


def path_to_ref(path: str, read: ReadName) -> FieldRef | None:
    """'line_items[1].rate' -> ('line_items[].rate', 2); zoom keys -> field names."""
    item = re.fullmatch(r"line_items\[(\d+)\]\.(\w+)", path)
    if item:
        return (f"{ITEM_PREFIX}{item[2]}", int(item[1]) + 1)
    if read is ReadName.ZOOM_HEADER:
        field = ZOOM_HEADER_FIELDS.get(path)
        return (field, None) if field else None
    if read is ReadName.ZOOM_TOTALS:
        return (f"totals.{path}", None)
    return (path, None)


def refs_and_probs(parsed: ParsedJson, read: ReadName, split_letters: bool = False
                   ) -> dict[FieldRef, float]:
    out: dict[FieldRef, float] = {}
    probs = parsed.value_probs or (parsed.split_probs if split_letters else {})
    for path, prob in probs.items():
        ref = path_to_ref(path, read)
        if ref is not None:
            out[ref] = prob
    return out
