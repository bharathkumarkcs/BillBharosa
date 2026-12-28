"""Points, labels and reasons (BRD section 8). Code decides every label, never Patram."""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from datetime import date
from enum import StrEnum
from typing import Any

from core import config
from core.clean import (
    KEEP_MARKS,
    UNREADABLE,
    canonical,
    clean_money,
    display,
    money_text,
    number_text,
    values_agree,
)
from core.rules import dates, safety
from core.rules.blame import Blame, find_blame, maths_value
from core.rules.runner import RuleContext, vtype_of
from core.schema import (
    FIELD_BY_NAME,
    ITEM_PREFIX,
    RECEIPT_ALWAYS,
    ZOOM_HEADER_FIELDS,
    BillState,
    DocumentType,
    Extraction,
    FieldRef,
    Flag,
    FlagOut,
    Label,
    Needed,
    RawValue,
    ReadName,
    ReasonCode,
    RuleCheck,
    RuleId,
    ValueType,
    flatten_extraction,
)

MOCK_PROB = 0.98
READ_ORDER = (ReadName.READ1, ReadName.READ2, ReadName.ZOOM_HEADER, ReadName.ZOOM_ITEMS,
              ReadName.ZOOM_TOTALS)
HEADER_FIELDS = frozenset(ZOOM_HEADER_FIELDS.values())
BILL_LEVEL_FIELDS = frozenset({"document_type", "supply_type"})  # DECISIONS D-013

REASON_ORDER = tuple(ReasonCode)  # schema lists them in the BRD 8.5 order (D-008)
REASON_TEXT = {
    ReasonCode.READS_DIFFER: "The readings do not match: {a} and {b}.",
    ReasonCode.ONLY_TWO_AGREE: "Only two of the three readings agree.",
    ReasonCode.MATHS_MISMATCH: "The maths does not match. The maths says {number}.",
    ReasonCode.GST_NUMBER_WRONG: "This GST number fails the check. One character is probably "
                                 "wrong.",
    ReasonCode.TAX_TYPE_WRONG: "CGST, SGST or IGST does not match the states on the bill.",
    ReasonCode.DATE_NOT_POSSIBLE: "This date is not possible.",
    ReasonCode.MODEL_UNSURE: "Patram was not sure about this value.",
    ReasonCode.NOT_FOUND: "This value is needed, but it is not on the bill.",
    ReasonCode.UNREADABLE: "This value cannot be read.",
    ReasonCode.BILL_MATHS_WRONG: "All readings agree, but the bill itself does not add up.",
    ReasonCode.SUSPICIOUS_TEXT: "This bill has text that looks like an instruction to the "
                                "software.",
}
GST_RULES = frozenset({RuleId.G01, RuleId.G02, RuleId.G03, RuleId.G06, RuleId.G09})
MATHS_BLAME_RULES = frozenset({RuleId.M01, RuleId.M02, RuleId.M03, RuleId.M04, RuleId.M05,
                               RuleId.M06, RuleId.M07, RuleId.M08, RuleId.S04})


class Agreement(StrEnum):
    ALL_THREE = "all_three"
    FIRST_TWO = "first_two"  # reads 1 and 2 agree, read 3 was not needed
    TWO_OF_THREE = "two_of_three"
    NONE = "none"


class Proof(StrEnum):
    PROVEN = "proven"
    NO_RULE = "no_rule"  # no rule applies, or only `near`
    BLAMED = "blamed"


# --------------------------------------------------------------------------
# Inputs and outputs
# --------------------------------------------------------------------------


@dataclass(frozen=True)
class ValueReads:
    """One value as each read saw it. A read missing from `reads` did not cover it."""

    field: str
    item_no: int | None
    reads: Mapping[ReadName, RawValue]
    min_prob: float | None = None

    @property
    def ref(self) -> FieldRef:
        return (self.field, self.item_no)


@dataclass(frozen=True)
class ValueDecision:
    field: str
    item_no: int | None
    needed: bool
    value: str | None
    label: Label
    points: float
    reason_code: ReasonCode | None
    reason: str | None
    other_readings: tuple[str, ...]
    expected_by_maths: str | None
    reads_covering: frozenset[ReadName]


@dataclass(frozen=True)
class BillDecision:
    state: BillState
    document_type: DocumentType | None
    supply_type: str | None
    values: tuple[ValueDecision, ...]
    checks: tuple[RuleCheck, ...]
    flags: tuple[FlagOut, ...]
    always_review: bool
    pass_mark: float
    no_items: bool = False  # a GST invoice with no item rows read (DECISIONS D-027)

    @property
    def values_left(self) -> int:
        return sum(1 for v in self.values if v.needed and v.label is not Label.ACCEPT)


# --------------------------------------------------------------------------
# Points (BRD 8.1)
# --------------------------------------------------------------------------


# Values that no rule can prove: their no-rule points may differ (DECISIONS D-087).
TEXT_TYPES = frozenset({ValueType.BILL_NUMBER, ValueType.DATE, ValueType.NAME, ValueType.TEXT,
                        ValueType.YES_NO, ValueType.WORDS})


def blur_pass_mark(pass_mark: float, page_sharpness: float | None,
                   settings: config.Settings) -> float:
    """The pass mark for a page: higher when the page is blurred (DECISIONS D-099)."""
    if settings.blur_below is None or page_sharpness is None:
        return pass_mark
    return pass_mark + settings.blur_extra_points if page_sharpness < settings.blur_below \
        else pass_mark


def _has_indic(text: str | None) -> bool:
    return bool(text) and any("\u0900" <= ch <= "\u0dff" for ch in text)


def value_points(agreement: Agreement, proof: Proof, min_prob: float | None,
                 settings: config.Settings, *, is_text: bool = False) -> float:
    p = settings.points
    agree = {Agreement.ALL_THREE: p.three_agree, Agreement.FIRST_TWO: p.first_two_agree,
             Agreement.TWO_OF_THREE: p.two_of_three, Agreement.NONE: 0.0}[agreement]
    no_rule = p.no_rule_text if is_text and p.no_rule_text is not None else p.no_rule
    prove = {Proof.PROVEN: p.proof, Proof.NO_RULE: no_rule, Proof.BLAMED: 0.0}[proof]
    prob = settings.default_min_prob if min_prob is None else min_prob
    return round(agree + prove + p.confidence * prob, 2)


def reason_words(code: ReasonCode, **values: str) -> str:
    text = REASON_TEXT[code]
    if code is ReasonCode.MATHS_MISMATCH and not values.get("number"):
        return "The maths does not match."
    return text.format(**values)


def zoom_read_for(field: str) -> ReadName | None:
    if field in HEADER_FIELDS:
        return ReadName.ZOOM_HEADER
    if field.startswith(ITEM_PREFIX):
        return ReadName.ZOOM_ITEMS
    if field.startswith("totals."):
        return ReadName.ZOOM_TOTALS
    return None


def is_needed(field: str, document_type: str | None, printed: bool) -> bool:
    """BRD 6.1 'Needed' column. On a receipt only three values are always needed."""
    spec = FIELD_BY_NAME[field].needed
    if spec is Needed.ALWAYS:
        return printed if document_type == "receipt" and field not in RECEIPT_ALWAYS else True
    if spec is Needed.GST_INVOICE:
        return True if document_type == "gst_invoice" else printed
    if spec is Needed.IF_PRINTED:
        return printed
    return False


# --------------------------------------------------------------------------
# Choosing the starting value of each field
# --------------------------------------------------------------------------


def _canon_reads(v: ValueReads) -> dict[ReadName, str | None]:
    vtype = vtype_of(v.field)
    return {r: canonical(vtype, v.reads[r]) for r in READ_ORDER if r in v.reads}


def _agree_count(vtype: ValueType, value: str | None, canon: Mapping[ReadName, str | None],
                 similarity: float) -> int:
    if value is None or value == UNREADABLE:
        return 0
    return sum(1 for c in canon.values()
               if values_agree(vtype, value, c, min_name_similarity=similarity))


MIN_PRESENT = 2


def _agree_ignoring_missing(vtype: ValueType, value: str | None,
                            canon: Mapping[ReadName, str | None], similarity: float) -> bool:
    """Every read that found the value agrees with it; reads that found nothing are left out
    (DECISIONS D-088). A read marked unreadable still counts against agreement."""
    present = [c for c in canon.values() if c is not None]
    return len(present) >= MIN_PRESENT and _agree_count(vtype, value, canon, similarity) == len(present)


def _start_value(vtype: ValueType, canon: Mapping[ReadName, str | None], similarity: float
                 ) -> str | None:
    """The value most reads agree on; on a tie, read 1 first (BRD 7.5 step 1)."""
    present = [c for c in canon.values() if c is not None and c != UNREADABLE]
    if not present:
        return UNREADABLE if UNREADABLE in canon.values() else None
    return max(present, key=lambda c: _agree_count(vtype, c, canon, similarity))


def _others(vtype: ValueType, value: str | None, canon: Mapping[ReadName, str | None],
            similarity: float) -> tuple[str, ...]:
    seen: list[str] = []
    for c in canon.values():
        if c is None or c == UNREADABLE:
            continue
        if value is not None and values_agree(vtype, value, c, min_name_similarity=similarity):
            continue
        if c not in seen:
            seen.append(c)
    return tuple(seen)


# --------------------------------------------------------------------------
# One value
# --------------------------------------------------------------------------


@dataclass(frozen=True)
class _BillFacts:
    settings: config.Settings
    pass_mark: float
    document_type: str | None
    blame: Blame
    suspicious: bool
    maths_wrong_refs: frozenset[FieldRef]


# Patram can fill these from the GSTIN or place of supply when the bill does not print them,
# so two agreeing reads do not show they were read (D-094).
INFERABLE = frozenset({"supplier.state", "supplier.state_code", "buyer.state", "buyer.state_code"})


def _agreement(v: ValueReads, value: str | None, canon: Mapping[ReadName, str | None],
               similarity: float, sure_two_prob: float | None = None) -> Agreement:
    vtype = vtype_of(v.field)
    count = _agree_count(vtype, value, canon, similarity)
    if count >= 3:
        return Agreement.ALL_THREE
    if count == 2:
        read3_ran = zoom_read_for(v.field) in canon
        sure = (sure_two_prob is not None and v.field not in INFERABLE
                and v.min_prob is not None and v.min_prob >= sure_two_prob)
        if sure and not read3_ran and len(canon) == 2:
            return Agreement.ALL_THREE  # both reads asked agree and Patram is sure (V4, D-094)
        first_two = values_agree(vtype, canon.get(ReadName.READ1), canon.get(ReadName.READ2),
                                 min_name_similarity=similarity)
        return Agreement.FIRST_TWO if first_two and not read3_ran else Agreement.TWO_OF_THREE
    return Agreement.NONE


def _reason_code(
    v: ValueReads, facts: _BillFacts, agreement: Agreement, unreadable: int, missing_all: bool,
    needed: bool,
) -> ReasonCode:
    rules = facts.blame.blamed.get(v.ref, frozenset())
    applies = {
        ReasonCode.SUSPICIOUS_TEXT: facts.suspicious,
        ReasonCode.UNREADABLE: unreadable > 0,
        ReasonCode.NOT_FOUND: needed and missing_all,
        ReasonCode.GST_NUMBER_WRONG: bool(rules & GST_RULES),
        ReasonCode.MATHS_MISMATCH: bool(rules & MATHS_BLAME_RULES),
        ReasonCode.BILL_MATHS_WRONG: v.ref in facts.maths_wrong_refs,
        ReasonCode.TAX_TYPE_WRONG: RuleId.G04 in rules,
        ReasonCode.DATE_NOT_POSSIBLE: RuleId.D01 in rules,
        ReasonCode.READS_DIFFER: agreement is Agreement.NONE,
        ReasonCode.ONLY_TWO_AGREE: agreement is Agreement.TWO_OF_THREE,
    }
    return next((code for code in REASON_ORDER if applies.get(code)), ReasonCode.MODEL_UNSURE)


def _number_text(vtype: ValueType, number: Any) -> str | None:
    if number is None:
        return None
    return money_text(number) if vtype is ValueType.MONEY else number_text(number)


def _decide_value(v: ValueReads, facts: _BillFacts) -> ValueDecision:
    similarity = facts.settings.name_similarity
    vtype = vtype_of(v.field)
    canon = _canon_reads(v)
    value = facts.blame.values.get(v.ref)
    unreadable = sum(1 for c in canon.values() if c == UNREADABLE)
    missing_all = all(c is None for c in canon.values())
    needed = is_needed(v.field, facts.document_type, printed=not missing_all)
    agreement = _agreement(v, value, canon, similarity, facts.settings.sure_two_reads_prob)
    is_blamed = v.ref in facts.blame.blamed
    # Values in a check the bill itself fails get 10 proof points (BRD 7.5 step 6).
    proven = v.ref in facts.blame.proven and v.ref not in facts.maths_wrong_refs
    proof = Proof.BLAMED if is_blamed else Proof.PROVEN if proven else Proof.NO_RULE
    strict = facts.settings.indic_names_strict and vtype is ValueType.NAME \
        and _has_indic(value)
    points = value_points(agreement, proof, v.min_prob, facts.settings,
                          is_text=vtype in TEXT_TYPES and not strict)

    if unreadable >= 2 or (missing_all and needed):
        label = Label.ABSTAIN
    elif missing_all:
        label = Label.NOT_ON_BILL
    elif not is_blamed and points >= facts.pass_mark:
        label = Label.ACCEPT
    else:
        label = Label.REVIEW

    others = _others(vtype, value, canon, similarity)
    expected = facts.blame.expected.get(v.ref)
    if expected is None and label is not Label.ACCEPT and vtype in (ValueType.MONEY,
                                                                   ValueType.NUMBER):
        expected = maths_value(facts.blame.run, v.ref)
    expected_text = _number_text(vtype, expected)

    code = text = None
    if label in (Label.REVIEW, Label.ABSTAIN):
        code = _reason_code(v, facts, agreement, unreadable, missing_all, needed)
        text = reason_words(
            code,
            a=display(vtype, value) or "nothing",
            b=display(vtype, others[0]) if others else "nothing",
            number=display(vtype, expected_text) if expected_text else "",
        )
    return ValueDecision(
        field=v.field, item_no=v.item_no, needed=needed,
        value=None if value == UNREADABLE else value, label=label, points=points,
        reason_code=code, reason=text, other_readings=others,
        expected_by_maths=expected_text, reads_covering=frozenset(canon),
    )


# --------------------------------------------------------------------------
# The whole bill
# --------------------------------------------------------------------------


def _flags(document_type: str | None, values: Mapping[FieldRef, str | None],
           suspicious_text: Sequence[str], is_duplicate: bool, blame: Blame,
           other_with_total_is_bill: bool = False) -> tuple[FlagOut, ...]:
    flags = []
    if dates.is_not_a_bill(document_type, values.get(("supplier.name", None)),
                           values.get(("totals.grand_total", None)), other_with_total_is_bill):
        flags.append(FlagOut(flag=Flag.NOT_A_BILL))
    if is_duplicate:
        flags.append(FlagOut(flag=Flag.DUPLICATE_BILL))
    if suspicious_text:
        flags.append(FlagOut(flag=Flag.SUSPICIOUS_TEXT, detail="\n".join(suspicious_text)))
    if blame.bill_maths_wrong:
        rules = ", ".join(sorted({c.rule_id.value for c in blame.maths_wrong_checks}))
        flags.append(FlagOut(flag=Flag.BILL_MATHS_WRONG, detail=f"failed: {rules}"))
    return tuple(flags)


def _doc_type(document_type: str | None) -> DocumentType | None:
    try:
        return DocumentType(document_type) if document_type is not None else None
    except ValueError:
        return DocumentType.OTHER


def decide_bill(values: Iterable[ValueReads], *, settings: config.Settings | None = None,
                **kwargs) -> BillDecision:
    """`_decide_bill`, comparing Indian-script names with their vowel marks when set (D-091)."""
    settings = settings or config.load_settings()
    token = KEEP_MARKS.set(settings.keep_indic_marks)
    try:
        return _decide_bill(values, settings=settings, **kwargs)
    finally:
        KEEP_MARKS.reset(token)


def _decide_bill(
    values: Iterable[ValueReads],
    *,
    document_type: str | None,
    suspicious_text: Sequence[str] = (),
    is_duplicate: bool = False,
    dropped_keys: Sequence[str] = (),
    settings: config.Settings | None = None,
    pass_mark: float | None = None,
    today: date | None = None,
) -> BillDecision:
    """BRD 8.2 steps 1 to 3 and 5, and the bill label of 8.3.

    Step 4 (zoom reads for items or totals below the pass mark) is done by the pipeline:
    it asks `zoom_parts_needed`, runs those reads, and calls this function again.
    """
    settings = settings or config.load_settings()
    pass_mark = config.load_pass_mark() if pass_mark is None else pass_mark
    doc_type = _doc_type(document_type)
    reads = [v for v in values if v.field not in BILL_LEVEL_FIELDS]
    similarity = settings.name_similarity

    start: dict[FieldRef, str | None] = {}
    alternatives: dict[FieldRef, tuple[str, ...]] = {}
    agreed: set[FieldRef] = set()
    for v in reads:
        vtype, canon = vtype_of(v.field), _canon_reads(v)
        start[v.ref] = _start_value(vtype, canon, similarity)
        alternatives[v.ref] = _others(vtype, start[v.ref], canon, similarity)
        if _agree_count(vtype, start[v.ref], canon, similarity) == len(canon) >= 2:
            agreed.add(v.ref)
        elif settings.maths_flag_ignores_missing and _agree_ignoring_missing(
                vtype, start[v.ref], canon, similarity):
            agreed.add(v.ref)

    item_count = max((v.item_no or 0 for v in reads), default=0)
    ctx = RuleContext.build(document_type=document_type, item_count=item_count, today=today,
                            settings=settings)
    blame = find_blame(start, alternatives, frozenset(agreed), ctx)
    facts = _BillFacts(
        settings=settings, pass_mark=pass_mark, document_type=document_type, blame=blame,
        suspicious=bool(suspicious_text),
        maths_wrong_refs=frozenset(r for c in blame.maths_wrong_checks for r in c.fields),
    )
    decided = tuple(_decide_value(v, facts) for v in reads)
    flags = _flags(document_type, blame.values, suspicious_text, is_duplicate, blame,
                   settings.other_with_total_is_bill)
    grand = clean_money(blame.values.get(("totals.grand_total", None)))
    always_review = dates.needs_review_for_amount(grand, settings.always_review_above)
    no_items = doc_type is DocumentType.GST_INVOICE and item_count == 0
    ready = (not flags and not always_review and not no_items
             and all(d.label is Label.ACCEPT for d in decided if d.needed))
    return BillDecision(
        state=BillState.READY if ready else BillState.NEEDS_REVIEW,
        document_type=doc_type,
        supply_type=blame.run.supply_type,
        values=decided,
        checks=(*blame.run.checks, safety.s03_check(tuple(dropped_keys))),
        flags=flags,
        always_review=always_review,
        pass_mark=pass_mark,
        no_items=no_items,
    )


def zoom_parts_needed(decision: BillDecision, already_run: Iterable[ReadName]
                      ) -> frozenset[ReadName]:
    """BRD 8.2 step 4: zoom reads for items or totals with a needed value below the pass mark."""
    done = frozenset(already_run)
    wanted = set()
    for v in decision.values:
        part = zoom_read_for(v.field)
        if (part in (ReadName.ZOOM_ITEMS, ReadName.ZOOM_TOTALS) and v.needed
                and v.label is not Label.NOT_ON_BILL and v.points < decision.pass_mark):
            wanted.add(part)
    return frozenset(wanted - done)


# --------------------------------------------------------------------------
# Helper: reads from answers (mock reader, tests, cache replays)
# --------------------------------------------------------------------------


def reads_from_answer(
    answer: Mapping[str, Any],
    *,
    overrides: Mapping[ReadName, Mapping[str, Any]] | None = None,
    min_probs: Mapping[FieldRef, float] | None = None,
) -> tuple[ValueReads, ...]:
    """Every read sees `answer` unless overridden. Zoom items/totals only when given."""
    overrides = dict(overrides or {})
    per_read = {r: overrides.get(r, answer) for r in (ReadName.READ1, ReadName.READ2,
                                                       ReadName.ZOOM_HEADER)}
    per_read.update({r: a for r, a in overrides.items()
                     if r in (ReadName.ZOOM_ITEMS, ReadName.ZOOM_TOTALS)})
    flat = {
        read: {(f.field, f.item_no): f.raw
               for f in flatten_extraction(Extraction.model_validate(ans))}
        for read, ans in per_read.items()
    }
    refs: list[FieldRef] = []
    for by_ref in flat.values():
        refs += [ref for ref in by_ref if ref not in refs]
    out = []
    for field, item_no in refs:
        if field in BILL_LEVEL_FIELDS:
            continue
        zoom = zoom_read_for(field)
        covering = {ReadName.READ1, ReadName.READ2} | ({zoom} if zoom in flat else set())
        reads = {r: flat[r].get((field, item_no)) for r in READ_ORDER if r in covering}
        prob = (min_probs or {}).get((field, item_no), MOCK_PROB)
        out.append(ValueReads(field, item_no, reads, prob))
    return tuple(out)
