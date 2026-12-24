"""The `mock` reader: fixed answers, to build and test without a GPU (BRD 10.2).

By default it answers from the sample bills in samples/: an image whose SHA-256
matches a sample gets that sample's answer, any other image gets bill_01's answer.
Tests can change what it says:

- `answer`: one answer (BRD 6.3 layout) used for every read of every image.
- `per_read`: a different answer for some reads, e.g. to make read 1 and read 2 disagree.
- `read2_extra`: lines added to the read-2 Markdown (hidden instructions, HTML, ...).
- `script`: raw texts or exceptions returned in order for a read, e.g. broken JSON.
- `low_probs`: {text: prob} lowers the token probability wherever that text appears.
- `with_probs=False`: behave like a server that gives no token probabilities.
- `unavailable=True`: behave like a server or tunnel that is down.

Numbers produced with this reader only test the code. They are never results.
"""

from __future__ import annotations

import hashlib
import json
import re
from collections.abc import Mapping, Sequence
from functools import lru_cache
from pathlib import Path
from typing import Any

from core.clean import indian_money
from core.readers.base import Prompt, ReaderBackend, ReaderUnavailable
from core.schema import (
    ITEM_KEYS,
    TOTALS_KEYS,
    ZOOM_HEADER_FIELDS,
    ReaderAnswer,
    ReadName,
    TokenProb,
)

SAMPLES_DIR = Path(__file__).resolve().parent.parent.parent / "samples"
DEFAULT_SAMPLE = "bill_01"
MOCK_MODEL = "mock"
UNREADABLE = "UNREADABLE"

ScriptItem = str | Exception
_TOKEN_RE = re.compile(r"\s+|[A-Za-z]+|[0-9]+|[^\sA-Za-z0-9]")


@lru_cache(maxsize=None)
def load_sample_answers(samples_dir: Path = SAMPLES_DIR) -> dict[str, dict[str, Any]]:
    """{sample name: answer} for every samples/<name>.json that has a .png beside it."""
    answers = {}
    for json_path in sorted(samples_dir.glob("*.json")):
        if json_path.with_suffix(".png").exists():
            answers[json_path.stem] = json.loads(json_path.read_text(encoding="utf-8"))
    return answers


@lru_cache(maxsize=None)
def _sample_hashes(samples_dir: Path = SAMPLES_DIR) -> dict[str, str]:
    """{sha256: sample name} for each sample file and for the exact page and band images
    the pipeline makes from it, so zoom reads of a sample get that sample's answer."""
    from core.bands import bands, page_for_reading

    hashes: dict[str, str] = {}
    for name in load_sample_answers(samples_dir):
        raw = samples_dir.joinpath(f"{name}.png").read_bytes()
        page = page_for_reading(raw)
        for image in (raw, page, *bands(page)):
            hashes[hashlib.sha256(image).hexdigest()] = name
    return hashes


class MockReader(ReaderBackend):
    name = "mock"

    def __init__(
        self,
        *,
        answer: Mapping[str, Any] | None = None,
        per_read: Mapping[ReadName, Mapping[str, Any]] | None = None,
        read2_extra: str = "",
        script: Mapping[ReadName, Sequence[ScriptItem]] | None = None,
        default_prob: float = 0.98,
        low_probs: Mapping[str, float] | None = None,
        with_probs: bool = True,
        unavailable: bool = False,
        samples_dir: Path = SAMPLES_DIR,
    ) -> None:
        self._answer = dict(answer) if answer is not None else None
        self._per_read = {k: dict(v) for k, v in (per_read or {}).items()}
        self._read2_extra = read2_extra
        self._script = {k: tuple(v) for k, v in (script or {}).items()}
        self._default_prob = default_prob
        self._low_probs = dict(low_probs or {})
        self._with_probs = with_probs
        self.unavailable = unavailable
        self._samples_dir = samples_dir
        # Test-double bookkeeping: how often each read was asked (counts Patram calls).
        self.calls: list[ReadName] = []

    def is_reachable(self) -> bool:
        return not self.unavailable

    def ask(self, image: bytes, prompt: Prompt, max_tokens: int) -> ReaderAnswer:
        if self.unavailable:
            raise ReaderUnavailable("Patram is not reachable. Check the server and the tunnel.")
        read = ReadName(prompt.name)
        call_no = self.calls.count(read)
        self.calls.append(read)

        scripted = self._script.get(read, ())
        if call_no < len(scripted):
            item = scripted[call_no]
            if isinstance(item, Exception):
                raise item
            return self._wrap(item)

        answer = self._answer_for(image, read)
        return self._wrap(render(read, answer, self._read2_extra))

    def _answer_for(self, image: bytes, read: ReadName) -> dict[str, Any]:
        if read in self._per_read:
            return self._per_read[read]
        if self._answer is not None:
            return self._answer
        answers = load_sample_answers(self._samples_dir)
        name = _sample_hashes(self._samples_dir).get(hashlib.sha256(image).hexdigest())
        return answers[name or DEFAULT_SAMPLE]

    def _wrap(self, text: str) -> ReaderAnswer:
        tokens = self._tokens(text) if self._with_probs else None
        return ReaderAnswer(text=text, tokens=tokens, seconds=0.0, model_name=MOCK_MODEL)

    def _tokens(self, text: str) -> tuple[TokenProb, ...]:
        char_prob = [self._default_prob] * len(text)
        for needle, prob in self._low_probs.items():
            for match in re.finditer(re.escape(needle), text):
                for i in range(match.start(), match.end()):
                    char_prob[i] = min(char_prob[i], prob)
        tokens = []
        for m in _TOKEN_RE.finditer(text):
            tokens.append(TokenProb(m.group(), min(char_prob[m.start():m.end()])))
        return tuple(tokens)


# --------------------------------------------------------------------------
# Turning one answer into what each read would return
# --------------------------------------------------------------------------


def render(read: ReadName | str, answer: Mapping[str, Any], read2_extra: str = "") -> str:
    read = ReadName(read)
    if read is ReadName.READ1:
        return json.dumps(answer, ensure_ascii=False)
    if read is ReadName.READ2:
        return render_markdown(answer, read2_extra)
    if read is ReadName.ZOOM_HEADER:
        return json.dumps(_zoom_header(answer), ensure_ascii=False)
    if read is ReadName.ZOOM_ITEMS:
        items = [{k: it.get(k) for k in ITEM_KEYS} for it in answer.get("line_items") or []]
        return json.dumps({"line_items": items}, ensure_ascii=False)
    if read is ReadName.ZOOM_TOTALS:
        totals = answer.get("totals") or {}
        return json.dumps({k: totals.get(k) for k in TOTALS_KEYS}, ensure_ascii=False)
    raise ValueError(f"unknown read {read!r}")


def _zoom_header(answer: Mapping[str, Any]) -> dict[str, Any]:
    out = {}
    for key, field in ZOOM_HEADER_FIELDS.items():
        node: Any = answer
        for part in field.split("."):
            node = (node or {}).get(part)
        out[key] = node
    return out


def _md(value: Any) -> str:
    if value is None:
        return ""
    text = str(value)
    return "[UNREADABLE]" if text == UNREADABLE else text


def _money(value: Any) -> str:
    if value is None or str(value) == UNREADABLE:
        return _md(value)
    return indian_money(str(value))


def render_markdown(answer: Mapping[str, Any], extra: str = "") -> str:
    """Read-2 style page: Markdown with tables as HTML (BRD 6.2)."""
    sup = answer.get("supplier") or {}
    buy = answer.get("buyer") or {}
    tot = answer.get("totals") or {}
    lines = []
    if answer.get("document_type") == "gst_invoice":
        lines.append("# TAX INVOICE")
    lines += [
        f"## {_md(sup.get('name'))}",
        _md(sup.get("address")),
        f"GSTIN: {_md(sup.get('gstin'))}  State: {_md(sup.get('state'))} "
        f"({_md(sup.get('state_code'))})",
        "",
        f"Invoice No: {_md(answer.get('invoice_number'))}  Date: {_dmy(answer.get('invoice_date'))}",
    ]
    if answer.get("place_of_supply") is not None:
        lines.append(f"Place of Supply: {_md(answer.get('place_of_supply'))}")
    if buy.get("name") is not None:
        lines += [
            "", "Bill To:", _md(buy.get("name")), _md(buy.get("address")),
            f"GSTIN: {_md(buy.get('gstin'))}  State: {_md(buy.get('state'))} "
            f"({_md(buy.get('state_code'))})",
        ]
    items = answer.get("line_items") or []
    if items:
        head = "".join(f"<th>{k}</th>" for k in ("#",) + ITEM_KEYS)
        rows = [f"<tr>{head}</tr>"]
        for n, it in enumerate(items, start=1):
            cells = "".join(f"<td>{_md(it.get(k))}</td>" for k in ITEM_KEYS)
            rows.append(f"<tr><td>{n}</td>{cells}</tr>")
        lines += ["", "<table>", *rows, "</table>"]
    total_rows = [
        ("Taxable Value", "taxable_value"), ("CGST", "cgst"), ("SGST", "sgst"),
        ("IGST", "igst"), ("Tax Total", "tax_total"), ("Discount", "discount"),
        ("Other Charges", "other_charges"), ("Round Off", "round_off"),
        ("Grand Total", "grand_total"),
    ]
    trs = [
        f"<tr><td>{label}</td><td>{_money(tot.get(key))}</td></tr>"
        for label, key in total_rows
        if tot.get(key) is not None
    ]
    if trs:
        lines += ["", "<table>", *trs, "</table>"]
    if answer.get("amount_in_words") is not None:
        lines += ["", f"Amount in words: {_md(answer.get('amount_in_words'))}"]
    if extra:
        lines += ["", extra]
    return "\n".join(lines) + "\n"


def _dmy(iso: Any) -> str:
    """Bills print the day first: '2025-04-05' -> '05/04/2025'."""
    if not isinstance(iso, str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}", iso):
        return _md(iso)
    y, m, d = iso.split("-")
    return f"{d}/{m}/{y}"
