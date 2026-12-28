"""One bill, from file to result (BRD 6 and 8.2).

check file -> read 1 (JSON) -> read 2 (Markdown) -> zoom header -> rules and labels
-> zoom items / totals for parts below the pass mark -> rules and labels again.
Patram only reads; code decides every label (BRD 1, rules 1 and 2).
"""

from __future__ import annotations

import logging
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from datetime import date

from core import config
from core.answers import ParsedJson, parse_json_answer, path_to_ref, refs_and_probs
from core.bands import bands, page_for_reading
from core.clean import canonical
from core.decide import (BillDecision, ValueReads, blur_pass_mark, decide_bill,
                         zoom_parts_needed)
from core.intake import IntakeResult, check_file, sharpness
from core.markdown_match import match_read2
from core.repair import merge_page_totals, repair_values
from core.prompts import load_prompt, retry_prompt
from core.readers.base import ReaderBackend, ReaderError, ReaderUnavailable
from core.rules.dates import duplicate_key
from core.rules.safety import find_suspicious
from core.schema import (
    APP_VERSION,
    FIELD_BY_NAME,
    LABEL_TO_STATUS,
    PROMPTS_VERSION,
    RULES_VERSION,
    BillResult,
    BillState,
    CheckOut,
    Extraction,
    FieldRef,
    Label,
    RawValue,
    ReaderAnswer,
    ReadName,
    ValueOut,
    VersionsOut,
    flatten_extraction,
)

Progress = Callable[[str], None]
DuplicateCheck = Callable[[tuple[str, str, str] | None, str], bool]
VTYPES = {name: spec.vtype for name, spec in FIELD_BY_NAME.items()}
STEP_WORDS = {ReadName.READ1: "read 1", ReadName.READ2: "read 2",
              ReadName.ZOOM_HEADER: "zoom read", ReadName.ZOOM_ITEMS: "zoom read",
              ReadName.ZOOM_TOTALS: "zoom read"}

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class ReadRecord:
    """One Patram call as stored in the `reads` table (BRD 9.1). Raw text is always kept."""

    read_name: ReadName
    prompt_version: str
    model_name: str
    raw_text: str
    parsed: dict | None
    min_prob: float | None
    seconds: float
    dropped_keys: tuple[str, ...] = ()


@dataclass(frozen=True)
class PipelineResult:
    intake: IntakeResult
    decision: BillDecision
    reads: tuple[ReadRecord, ...]
    suspicious_text: tuple[str, ...]
    dropped_keys: tuple[str, ...]
    duplicate_key: tuple[str, str, str] | None
    calls: int = field(default=0)
    # What evaluate.py needs to rebuild the simpler versions V0-V2 (BRD 13.2).
    values: tuple[ValueReads, ...] = ()
    document_type: str | None = None
    # Totals read on the whole page when the totals zoom found nothing (DECISIONS D-097).
    page_totals: Mapping[FieldRef, tuple[RawValue, float | None]] = field(default_factory=dict)
    # Sharpness of the page Patram read (core.intake.sharpness; DECISIONS D-099).
    sharpness: float | None = None
    # The values again with split Indian-script letters lined up, before repairs (V4, D-099).
    values_split: tuple[ValueReads, ...] = ()


def _ask(reader: ReaderBackend, image: bytes, read: ReadName, max_tokens: int,
         retries: int, retry_json: bool = False) -> ReaderAnswer:
    """Ask Patram; try `retries` more times on a failed call (BRD 10.5).

    An unreachable server is not retried here: the bill becomes FAILED at once.
    """
    prompt = load_prompt(read)
    prompt = retry_prompt(prompt) if retry_json else prompt
    last: ReaderError | None = None
    for _ in range(retries + 1):
        try:
            return reader.ask(image, prompt, max_tokens)
        except ReaderUnavailable:
            raise
        except ReaderError as exc:
            last = exc
    assert last is not None
    raise last


class _Reads:
    """Runs reads and keeps their records."""

    def __init__(self, reader: ReaderBackend, settings: config.Settings,
                 progress: Progress | None) -> None:
        self.reader, self.settings, self.progress = reader, settings, progress
        self.records: list[ReadRecord] = []
        self.calls = 0

    def _call(self, image: bytes, read: ReadName, max_tokens: int, retry_json: bool = False
              ) -> ReaderAnswer:
        if self.progress:
            self.progress(STEP_WORDS[read])
        self.calls += 1
        return _ask(self.reader, image, read, max_tokens, self.settings.patram.retries,
                    retry_json)

    def text(self, image: bytes, read: ReadName) -> str:
        answer = self._call(image, read, self.settings.patram.max_tokens_full)
        self.records.append(ReadRecord(read, PROMPTS_VERSION, answer.model_name, answer.text,
                                       None, _overall_min(answer), answer.seconds))
        return answer.text

    def json(self, image: bytes, read: ReadName, max_tokens: int) -> ParsedJson | None:
        """BRD 6.4: if not valid JSON, ask once more; if that fails, the read has no values."""
        answer = self._call(image, read, max_tokens)
        parsed = parse_json_answer(answer.text, answer.tokens, read)
        if parsed is None:
            self.records.append(ReadRecord(  # the raw text is always kept (BRD 9.1)
                read, PROMPTS_VERSION, answer.model_name, answer.text, None, None,
                answer.seconds))
            answer = self._call(image, read, max_tokens, retry_json=True)
            parsed = parse_json_answer(answer.text, answer.tokens, read)
        self.records.append(ReadRecord(
            read, PROMPTS_VERSION, answer.model_name, answer.text,
            None if parsed is None else parsed.data,
            None if parsed is None else parsed.min_prob, answer.seconds,
            () if parsed is None else parsed.dropped))
        return parsed


def _overall_min(answer: ReaderAnswer) -> float | None:
    return min((t.prob for t in answer.tokens), default=None) if answer.tokens else None


def _values_of(parsed: ParsedJson | None, read: ReadName) -> dict[FieldRef, RawValue]:
    """Field values of one JSON read, keyed by (field, item number)."""
    if parsed is None:
        return {}
    if read is ReadName.READ1:
        extraction = Extraction.model_validate(parsed.data)
        return {(v.field, v.item_no): v.raw for v in flatten_extraction(extraction)}
    out: dict[FieldRef, RawValue] = {}
    data = parsed.data
    if read is ReadName.ZOOM_ITEMS:
        rows = data.get("line_items") if isinstance(data.get("line_items"), list) else []
        for i, row in enumerate(rows):
            if isinstance(row, dict):
                for key, raw in row.items():
                    ref = path_to_ref(f"line_items[{i}].{key}", read)
                    if ref:
                        out[ref] = _text(raw)
        return out
    for key, raw in data.items():
        ref = path_to_ref(key, read)
        if ref is not None and ref[0] in FIELD_BY_NAME:
            out[ref] = _text(raw)
    return out


def _text(raw: object) -> RawValue:
    return Extraction.model_validate({"invoice_number": raw}).invoice_number


def _has_values(parsed: ParsedJson | None, read: ReadName) -> bool:
    return any(v is not None for v in _values_of(parsed, read).values())


@dataclass
class _BillReads:
    read1: ParsedJson | None = None
    read2_text: str = ""
    zooms: dict[ReadName, ParsedJson | None] = field(default_factory=dict)
    page_totals: ParsedJson | None = None


def _value_reads(r: _BillReads, split_letters: bool = False) -> list[ValueReads]:
    """Combine the reads into one ValueReads per value (read 2 is matched by code).
    `split_letters`: token probabilities of Indian-script answers are lined up (D-099)."""
    by_read = {ReadName.READ1: _values_of(r.read1, ReadName.READ1)}
    probs = {ReadName.READ1: refs_and_probs(r.read1, ReadName.READ1, split_letters)
             if r.read1 else {}}
    for zoom, parsed in r.zooms.items():
        by_read[zoom] = _values_of(parsed, zoom)
        probs[zoom] = refs_and_probs(parsed, zoom, split_letters) if parsed else {}
    refs: list[FieldRef] = []
    for values in by_read.values():
        refs += [ref for ref in values if ref not in refs and ref[0] in FIELD_BY_NAME]
    candidates = {}
    for ref in refs:
        first = by_read[ReadName.READ1].get(ref)
        if first is None:
            first = next((v.get(ref) for z, v in by_read.items() if z is not ReadName.READ1
                          and v.get(ref) is not None), None)
        candidates[ref] = canonical(VTYPES[ref[0]], first)
    read2 = match_read2(r.read2_text, candidates, VTYPES)
    from core.decide import zoom_read_for  # local: decide imports nothing from here

    out = []
    for ref in refs:
        reads: dict[ReadName, RawValue] = {ReadName.READ1: by_read[ReadName.READ1].get(ref),
                                           ReadName.READ2: read2.get(ref)}
        zoom = zoom_read_for(ref[0])
        if zoom in by_read:
            reads[zoom] = by_read[zoom].get(ref)
        prob = probs[ReadName.READ1].get(ref)
        if prob is None and zoom in probs:
            prob = probs[zoom].get(ref)
        out.append(ValueReads(ref[0], ref[1], reads, prob))
    return out


def read_bill(
    data: bytes,
    reader: ReaderBackend,
    *,
    settings: config.Settings | None = None,
    pass_mark: float | None = None,
    today: date | None = None,
    is_duplicate: DuplicateCheck | None = None,
    progress: Progress | None = None,
    zoom_parts: bool = True,
) -> PipelineResult:
    """Read and check one bill. Raises FileNotAllowed, ReaderUnavailable or ReaderError.

    `zoom_parts=False` skips the item and total zoom reads of BRD 8.2 step 4. Only
    evaluate.py uses it, to replay saved answers that have no such reads (DECISIONS D-071).
    """
    settings = settings or config.load_settings()
    intake = check_file(data, settings)
    page = page_for_reading(intake.first_page.png, settings)
    page_sharpness = sharpness(page)
    if pass_mark is None:
        pass_mark = config.load_pass_mark()
    pass_mark = blur_pass_mark(pass_mark, page_sharpness, settings)  # D-099
    parts = bands(intake.first_page.png, settings)  # cut from the full-size page
    runner = _Reads(reader, settings, progress)
    reads = _BillReads()
    reads.read1 = runner.json(page, ReadName.READ1, settings.patram.max_tokens_full)
    reads.read2_text = runner.text(page, ReadName.READ2)
    reads.zooms[ReadName.ZOOM_HEADER] = runner.json(parts[0], ReadName.ZOOM_HEADER,
                                                    settings.patram.max_tokens_zoom)
    suspicious = find_suspicious(reads.read2_text)
    document_type = None if reads.read1 is None else reads.read1.data.get("document_type")
    dropped = tuple(k for rec in runner.records for k in rec.dropped_keys)

    def all_values() -> list[ValueReads]:
        values = _value_reads(reads, settings.split_letter_probs)
        if settings.totals_whole_page:  # DECISIONS D-097
            values = list(merge_page_totals(values, _page_totals(reads.page_totals)))
        if settings.repair_reads:  # DECISIONS D-087
            return list(repair_values(values, reads.read2_text))
        return values

    def decide() -> BillDecision:
        values = all_values()
        key = _duplicate_key(values)
        dup = bool(is_duplicate and is_duplicate(key, intake.sha256))
        return decide_bill(values, document_type=_text(document_type), suspicious_text=suspicious,
                           is_duplicate=dup, dropped_keys=dropped, settings=settings,
                           pass_mark=pass_mark, today=today)

    decision = decide()
    for zoom in sorted(zoom_parts_needed(decision, reads.zooms) if zoom_parts else ()):
        reads.zooms[zoom] = _zoom_on_bands(runner, parts, zoom, settings)
    if ReadName.ZOOM_TOTALS in reads.zooms \
            and not _has_values(reads.zooms[ReadName.ZOOM_TOTALS], ReadName.ZOOM_TOTALS):
        reads.page_totals = _whole_page_totals(runner, page, settings)
    if len(reads.zooms) > 1:
        dropped = tuple(k for rec in runner.records for k in rec.dropped_keys)
        decision = decide()
    if progress:
        progress("checking")
    final_values = tuple(all_values())
    return PipelineResult(intake, decision, tuple(runner.records), suspicious, dropped,
                          _duplicate_key(list(final_values)), runner.calls, final_values,
                          _text(document_type), _page_totals(reads.page_totals),
                          page_sharpness, tuple(_value_reads(reads, split_letters=True)))


def _zoom_on_bands(runner: _Reads, parts: tuple[bytes, ...], zoom: ReadName,
                   settings: config.Settings) -> ParsedJson | None:
    """Items and totals try all three bands and keep the first that returns a value."""
    last = None
    for part in parts:
        last = runner.json(part, zoom, settings.patram.max_tokens_zoom)
        if _has_values(last, zoom):
            return last
    return last


def _whole_page_totals(runner: _Reads, page: bytes, settings: config.Settings
                       ) -> ParsedJson | None:
    """The totals question asked on the whole page, when no band gave a total (D-097).
    It is an extra read: if Patram fails on it, the bill is decided without it."""
    try:
        return runner.json(page, ReadName.ZOOM_TOTALS, settings.patram.max_tokens_zoom)
    except ReaderUnavailable:
        raise
    except ReaderError as err:
        logger.warning("whole-page totals read failed, decided without it: %s", err)
        return None


def _page_totals(parsed: ParsedJson | None) -> dict[FieldRef, tuple[RawValue, float | None]]:
    if parsed is None:
        return {}
    probs = refs_and_probs(parsed, ReadName.ZOOM_TOTALS)
    return {ref: (raw, probs.get(ref))
            for ref, raw in _values_of(parsed, ReadName.ZOOM_TOTALS).items() if raw is not None}


def _duplicate_key(values: list[ValueReads]) -> tuple[str, str, str] | None:
    first = {v.field: v.reads.get(ReadName.READ1) for v in values if v.item_no is None}
    return duplicate_key(first.get("supplier.gstin"), first.get("invoice_number"),
                         first.get("invoice_date"))


# --------------------------------------------------------------------------
# The BRD 11.2 result
# --------------------------------------------------------------------------


def field_name(ref: FieldRef) -> str:
    field_, item_no = ref
    if item_no is None:
        return field_
    return field_.replace("line_items[]", f"line_items[{item_no}]")


def to_bill_result(decision: BillDecision, bill_id: str,
                   value_ids: Mapping[FieldRef, str] | None = None) -> BillResult:
    """The BRD 11.2 shape, for check.py, POST /api/extract and the pages."""
    values = []
    for n, v in enumerate(decision.values, start=1):
        ref = (v.field, v.item_no)
        values.append(ValueOut(
            value_id=(value_ids or {}).get(ref, f"v_{n:04d}"), field=v.field,
            item_no=v.item_no, needed=v.needed, value=v.value,
            status=LABEL_TO_STATUS[v.label], points=v.points, reason_code=v.reason_code,
            reason=v.reason, other_readings=list(v.other_readings),
            expected_by_maths=v.expected_by_maths,
            final_value=v.value if v.label is Label.ACCEPT else None,
        ))
    checks = [CheckOut(rule_id=c.rule_id, result=c.result,
                       fields=[field_name(r) for r in c.fields],
                       difference=None if c.difference is None else float(c.difference))
              for c in decision.checks]
    locked = decision.values_left > 0 or any(not f.settled for f in decision.flags) \
        or decision.state not in (BillState.READY, BillState.NEEDS_REVIEW)
    return BillResult(
        bill_id=bill_id, state=decision.state, document_type=decision.document_type,
        approve_locked=locked, values_left=decision.values_left, flags=list(decision.flags),
        values=values, checks=checks,
        versions=VersionsOut(app=APP_VERSION, prompts=PROMPTS_VERSION, rules=RULES_VERSION,
                             pass_mark=decision.pass_mark),
    )
