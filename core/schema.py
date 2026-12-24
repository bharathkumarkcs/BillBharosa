"""All data shapes shared by every part of BillBharosa.

Names of states, labels, rules, fields and events follow the BRD exactly
(BRD section 1, rule 4). Do not rename them.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from enum import StrEnum
from typing import Annotated, Any, Iterator

from pydantic import BaseModel, BeforeValidator, ConfigDict, Field, field_validator

# --------------------------------------------------------------------------
# Enums (BRD sections 4, 8, 9, 11)
# --------------------------------------------------------------------------


class BillState(StrEnum):
    UPLOADED = "UPLOADED"
    READING = "READING"
    READY = "READY"
    NEEDS_REVIEW = "NEEDS_REVIEW"
    APPROVED = "APPROVED"
    REJECTED = "REJECTED"
    SENT_BACK = "SENT_BACK"
    FAILED = "FAILED"


class Label(StrEnum):
    ACCEPT = "ACCEPT"
    REVIEW = "REVIEW"
    ABSTAIN = "ABSTAIN"
    NOT_ON_BILL = "NOT_ON_BILL"


class HumanStatus(StrEnum):
    NONE = "NONE"
    CONFIRMED = "CONFIRMED"
    CORRECTED = "CORRECTED"
    UNREADABLE = "UNREADABLE"


class Status(StrEnum):
    """The hackathon's own words for a value's status (BRD 11.2)."""

    ACCEPT = "accept"
    SEND_FOR_REVIEW = "send_for_review"
    ABSTAIN = "abstain"


LABEL_TO_STATUS: dict[Label, Status] = {
    Label.ACCEPT: Status.ACCEPT,
    Label.REVIEW: Status.SEND_FOR_REVIEW,
    Label.ABSTAIN: Status.ABSTAIN,
    Label.NOT_ON_BILL: Status.ABSTAIN,  # see DECISIONS.md D-004
}


class RuleResult(StrEnum):
    PASS = "pass"
    NEAR = "near"
    FAIL = "fail"
    NOT_APPLICABLE = "not_applicable"


class RuleId(StrEnum):
    M01 = "M01"
    M02 = "M02"
    M03 = "M03"
    M04 = "M04"
    M05 = "M05"
    M06 = "M06"
    M07 = "M07"
    M08 = "M08"
    G01 = "G01"
    G02 = "G02"
    G03 = "G03"
    G04 = "G04"
    G05 = "G05"
    G06 = "G06"
    G07 = "G07"
    G08 = "G08"
    G09 = "G09"
    D01 = "D01"
    D02 = "D02"
    D03 = "D03"
    D04 = "D04"
    Q01 = "Q01"
    S01 = "S01"
    S02 = "S02"
    S03 = "S03"
    S04 = "S04"
    S05 = "S05"


class Flag(StrEnum):
    NOT_A_BILL = "NOT_A_BILL"
    DUPLICATE_BILL = "DUPLICATE_BILL"
    SUSPICIOUS_TEXT = "SUSPICIOUS_TEXT"
    BILL_MATHS_WRONG = "BILL_MATHS_WRONG"


class ReasonCode(StrEnum):
    """Listed in the order used to pick the one reason shown (BRD 8.5)."""

    SUSPICIOUS_TEXT = "SUSPICIOUS_TEXT"
    UNREADABLE = "UNREADABLE"
    NOT_FOUND = "NOT_FOUND"
    GST_NUMBER_WRONG = "GST_NUMBER_WRONG"
    MATHS_MISMATCH = "MATHS_MISMATCH"
    BILL_MATHS_WRONG = "BILL_MATHS_WRONG"
    TAX_TYPE_WRONG = "TAX_TYPE_WRONG"
    DATE_NOT_POSSIBLE = "DATE_NOT_POSSIBLE"
    READS_DIFFER = "READS_DIFFER"
    ONLY_TWO_AGREE = "ONLY_TWO_AGREE"
    MODEL_UNSURE = "MODEL_UNSURE"


class EventType(StrEnum):
    BILL_UPLOADED = "BILL_UPLOADED"
    READ_DONE = "READ_DONE"
    READ_FAILED = "READ_FAILED"
    BILL_LABELLED = "BILL_LABELLED"
    VALUE_CONFIRMED = "VALUE_CONFIRMED"
    VALUE_CORRECTED = "VALUE_CORRECTED"
    VALUE_UNREADABLE = "VALUE_UNREADABLE"
    SILENT_ERROR_FOUND = "SILENT_ERROR_FOUND"
    FLAG_SETTLED = "FLAG_SETTLED"
    BILL_APPROVED = "BILL_APPROVED"
    BILL_REJECTED = "BILL_REJECTED"
    BILL_SENT_BACK = "BILL_SENT_BACK"
    NEW_COPY_RECEIVED = "NEW_COPY_RECEIVED"
    BILL_REOPENED = "BILL_REOPENED"
    DOWNLOAD_DONE = "DOWNLOAD_DONE"


class ReadName(StrEnum):
    READ1 = "read1"
    READ2 = "read2"
    ZOOM_HEADER = "zoom_header"
    ZOOM_ITEMS = "zoom_items"
    ZOOM_TOTALS = "zoom_totals"


class Role(StrEnum):
    EXECUTIVE = "executive"
    MANAGER = "manager"
    TESTER = "tester"


class DocumentType(StrEnum):
    GST_INVOICE = "gst_invoice"
    RECEIPT = "receipt"
    OTHER = "other"


class ErrorCode(StrEnum):
    FILE_NOT_ALLOWED = "FILE_NOT_ALLOWED"
    MANAGER_ONLY = "MANAGER_ONLY"
    NOT_FOUND = "NOT_FOUND"
    LOCKED = "LOCKED"
    WRONG_STATE = "WRONG_STATE"
    NOTE_NEEDED = "NOTE_NEEDED"
    VALUE_NOT_VALID = "VALUE_NOT_VALID"
    PATRAM_NOT_REACHABLE = "PATRAM_NOT_REACHABLE"
    INTERNAL = "INTERNAL"  # HTTP 500, not in BRD 11.3 (DECISIONS D-051)


# --------------------------------------------------------------------------
# Field list (BRD section 6.1)
# --------------------------------------------------------------------------


class Needed(StrEnum):
    ALWAYS = "always"
    GST_INVOICE = "always_on_gst_invoice"
    IF_PRINTED = "if_printed"
    NO = "no"
    BY_CODE = "worked_out_by_code"


class ValueType(StrEnum):
    DOCUMENT_TYPE = "document_type"
    BILL_NUMBER = "bill_number"
    DATE = "date"
    NAME = "name"
    GSTIN = "gstin"
    TEXT = "text"
    SUPPLY_TYPE = "supply_type"
    YES_NO = "yes_no"
    NUMBER = "number"
    MONEY = "money"
    WORDS = "words"


@dataclass(frozen=True)
class FieldSpec:
    name: str
    needed: Needed
    vtype: ValueType

    @property
    def is_item(self) -> bool:
        return self.name.startswith(ITEM_PREFIX)


ITEM_PREFIX = "line_items[]."

FIELDS: tuple[FieldSpec, ...] = (
    FieldSpec("document_type", Needed.ALWAYS, ValueType.DOCUMENT_TYPE),
    FieldSpec("invoice_number", Needed.ALWAYS, ValueType.BILL_NUMBER),
    FieldSpec("invoice_date", Needed.ALWAYS, ValueType.DATE),
    FieldSpec("supplier.name", Needed.ALWAYS, ValueType.NAME),
    FieldSpec("supplier.gstin", Needed.GST_INVOICE, ValueType.GSTIN),
    FieldSpec("supplier.address", Needed.NO, ValueType.TEXT),
    FieldSpec("supplier.state", Needed.NO, ValueType.TEXT),
    FieldSpec("supplier.state_code", Needed.NO, ValueType.TEXT),
    FieldSpec("buyer.name", Needed.IF_PRINTED, ValueType.NAME),
    FieldSpec("buyer.gstin", Needed.IF_PRINTED, ValueType.GSTIN),
    FieldSpec("buyer.address", Needed.NO, ValueType.TEXT),
    FieldSpec("buyer.state", Needed.NO, ValueType.TEXT),
    FieldSpec("buyer.state_code", Needed.NO, ValueType.TEXT),
    FieldSpec("place_of_supply", Needed.IF_PRINTED, ValueType.TEXT),
    FieldSpec("supply_type", Needed.BY_CODE, ValueType.SUPPLY_TYPE),
    FieldSpec("reverse_charge", Needed.NO, ValueType.YES_NO),
    FieldSpec("line_items[].description", Needed.NO, ValueType.TEXT),
    FieldSpec("line_items[].hsn_sac", Needed.NO, ValueType.TEXT),
    FieldSpec("line_items[].quantity", Needed.IF_PRINTED, ValueType.NUMBER),
    FieldSpec("line_items[].unit", Needed.NO, ValueType.TEXT),
    FieldSpec("line_items[].rate", Needed.IF_PRINTED, ValueType.NUMBER),
    FieldSpec("line_items[].taxable_value", Needed.IF_PRINTED, ValueType.MONEY),
    FieldSpec("line_items[].gst_rate", Needed.IF_PRINTED, ValueType.NUMBER),
    FieldSpec("line_items[].cgst_amount", Needed.IF_PRINTED, ValueType.MONEY),
    FieldSpec("line_items[].sgst_amount", Needed.IF_PRINTED, ValueType.MONEY),
    FieldSpec("line_items[].igst_amount", Needed.IF_PRINTED, ValueType.MONEY),
    FieldSpec("line_items[].total", Needed.IF_PRINTED, ValueType.MONEY),
    FieldSpec("totals.taxable_value", Needed.IF_PRINTED, ValueType.MONEY),
    FieldSpec("totals.cgst", Needed.IF_PRINTED, ValueType.MONEY),
    FieldSpec("totals.sgst", Needed.IF_PRINTED, ValueType.MONEY),
    FieldSpec("totals.igst", Needed.IF_PRINTED, ValueType.MONEY),
    FieldSpec("totals.tax_total", Needed.IF_PRINTED, ValueType.MONEY),
    FieldSpec("totals.discount", Needed.IF_PRINTED, ValueType.MONEY),
    FieldSpec("totals.other_charges", Needed.IF_PRINTED, ValueType.MONEY),
    FieldSpec("totals.round_off", Needed.IF_PRINTED, ValueType.MONEY),
    FieldSpec("totals.grand_total", Needed.ALWAYS, ValueType.MONEY),
    FieldSpec("amount_in_words", Needed.NO, ValueType.WORDS),
)

FIELD_BY_NAME: dict[str, FieldSpec] = {f.name: f for f in FIELDS}

# For a receipt only these are always needed (BRD 6.1).
RECEIPT_ALWAYS: frozenset[str] = frozenset(
    {"supplier.name", "invoice_date", "totals.grand_total"}
)

# Answers that mean "cannot read" (BRD 6.4). Compared after lower-casing and trimming.
UNREADABLE_WORDS: frozenset[str] = frozenset(
    {
        "unreadable",
        "[unreadable]",
        "unclear",
        "not clear",
        "not visible",
        "cannot be determined",
        "i don't know",
        "i don\u2019t know",
    }
)

# --------------------------------------------------------------------------
# Keys each read may return (BRD 6.3). Any other key is dropped (rule S03).
# --------------------------------------------------------------------------

PARTY_KEYS: tuple[str, ...] = ("name", "gstin", "address", "state", "state_code")
ITEM_KEYS: tuple[str, ...] = (
    "description", "hsn_sac", "quantity", "unit", "rate", "taxable_value",
    "gst_rate", "cgst_amount", "sgst_amount", "igst_amount", "total",
)
TOTALS_KEYS: tuple[str, ...] = (
    "taxable_value", "cgst", "sgst", "igst", "tax_total",
    "discount", "other_charges", "round_off", "grand_total",
)
READ1_TOP_KEYS: tuple[str, ...] = (
    "document_type", "invoice_number", "invoice_date", "supplier", "buyer",
    "place_of_supply", "reverse_charge", "line_items", "totals", "amount_in_words",
)

# Read 3 header key -> field name.
ZOOM_HEADER_FIELDS: dict[str, str] = {
    "supplier_name": "supplier.name",
    "supplier_gstin": "supplier.gstin",
    "buyer_name": "buyer.name",
    "buyer_gstin": "buyer.gstin",
    "invoice_number": "invoice_number",
    "invoice_date": "invoice_date",
    "place_of_supply": "place_of_supply",
}
# Read 3 items returns {"line_items": [...ITEM_KEYS]}; read 3 totals returns {TOTALS_KEYS}.

# --------------------------------------------------------------------------
# What Patram returns (the extraction, all values as printed text)
# --------------------------------------------------------------------------



def _as_printed_text(value: Any) -> str | None:
    """Keep every read value as text, as printed (BRD 6.3).

    Numbers become their plain text, booleans become "Yes"/"No", and a list or
    object where one value was expected becomes None (no usable value).
    """
    if value is None or isinstance(value, str):
        return value
    if isinstance(value, bool):
        return "Yes" if value else "No"
    if isinstance(value, int):
        return str(value)
    if isinstance(value, float):
        return format(Decimal(repr(value)), "f")
    return None


RawValue = Annotated[str | None, BeforeValidator(_as_printed_text)]


def _none_to_empty_dict(value: Any) -> Any:
    return {} if value is None or not isinstance(value, dict) else value


class Party(BaseModel):
    model_config = ConfigDict(extra="ignore")
    name: RawValue = None
    gstin: RawValue = None
    address: RawValue = None
    state: RawValue = None
    state_code: RawValue = None


class LineItem(BaseModel):
    model_config = ConfigDict(extra="ignore")
    description: RawValue = None
    hsn_sac: RawValue = None
    quantity: RawValue = None
    unit: RawValue = None
    rate: RawValue = None
    taxable_value: RawValue = None
    gst_rate: RawValue = None
    cgst_amount: RawValue = None
    sgst_amount: RawValue = None
    igst_amount: RawValue = None
    total: RawValue = None


class Totals(BaseModel):
    model_config = ConfigDict(extra="ignore")
    taxable_value: RawValue = None
    cgst: RawValue = None
    sgst: RawValue = None
    igst: RawValue = None
    tax_total: RawValue = None
    discount: RawValue = None
    other_charges: RawValue = None
    round_off: RawValue = None
    grand_total: RawValue = None


class Extraction(BaseModel):
    """One read-1 style answer, or a dataset answer, in the BRD 6.3 key layout."""

    model_config = ConfigDict(extra="ignore")
    document_type: RawValue = None
    invoice_number: RawValue = None
    invoice_date: RawValue = None
    supplier: Party = Field(default_factory=Party)
    buyer: Party = Field(default_factory=Party)
    place_of_supply: RawValue = None
    reverse_charge: RawValue = None
    line_items: list[LineItem] = Field(default_factory=list)
    totals: Totals = Field(default_factory=Totals)
    amount_in_words: RawValue = None

    @field_validator("supplier", "buyer", "totals", mode="before")
    @classmethod
    def _block_or_empty(cls, value: Any) -> Any:
        return _none_to_empty_dict(value)

    @field_validator("line_items", mode="before")
    @classmethod
    def _items_or_empty(cls, value: Any) -> Any:
        if not isinstance(value, list):
            return []
        return [item for item in value if isinstance(item, dict)]


@dataclass(frozen=True)
class FlatValue:
    field: str
    item_no: int | None  # 1-based for line items, None otherwise
    raw: RawValue


def flatten_extraction(extraction: Extraction) -> Iterator[FlatValue]:
    """Yield every read field as (field name, item number, raw value).

    `supply_type` is never read: code works it out (BRD 6.1).
    """
    for spec in FIELDS:
        if spec.is_item or spec.name == "supply_type":
            continue
        yield FlatValue(spec.name, None, _get_path(extraction, spec.name))
    for item_no, item in enumerate(extraction.line_items, start=1):
        for key in ITEM_KEYS:
            yield FlatValue(ITEM_PREFIX + key, item_no, getattr(item, key))


def _get_path(extraction: Extraction, dotted: str) -> RawValue:
    node: Any = extraction
    for part in dotted.split("."):
        node = getattr(node, part)
    return node


# --------------------------------------------------------------------------
# Rule results (BRD section 7)
# --------------------------------------------------------------------------

FieldRef = tuple[str, int | None]
"""One value on a bill: (field name, item number or None)."""

MATHS_RULES: frozenset[RuleId] = frozenset(
    {RuleId.M01, RuleId.M02, RuleId.M03, RuleId.M04, RuleId.M05, RuleId.M06, RuleId.M07,
     RuleId.M08}
)
# A value has proof when one of these passes for it (BRD 7.5).
PROOF_RULES: frozenset[RuleId] = frozenset(
    {RuleId.M01, RuleId.M02, RuleId.M03, RuleId.M04, RuleId.M05, RuleId.M06, RuleId.M07,
     RuleId.G02}
)


@dataclass(frozen=True)
class RuleCheck:
    """The result of one rule on one bill. Rules never call Patram, the database or the web."""

    rule_id: RuleId
    result: RuleResult
    fields: tuple[FieldRef, ...]
    difference: Decimal | None = None
    detail: str = ""


# --------------------------------------------------------------------------
# Reader answers (BRD 10.2)
# --------------------------------------------------------------------------


@dataclass(frozen=True)
class TokenProb:
    token: str
    prob: float


@dataclass(frozen=True)
class ReaderAnswer:
    """Text returned by Patram, with token probabilities when the server gives them."""

    text: str
    tokens: tuple[TokenProb, ...] | None
    seconds: float
    model_name: str


# --------------------------------------------------------------------------
# Result for one bill (BRD 11.2) and errors (BRD 11.3)
# --------------------------------------------------------------------------


class ValueOut(BaseModel):
    value_id: str
    field: str
    item_no: int | None
    needed: bool
    value: str | None
    status: Status
    points: float
    reason_code: ReasonCode | None = None
    reason: str | None = None  # only sent when reason_code is set
    other_readings: list[str] = Field(default_factory=list)
    expected_by_maths: str | None = None
    human_status: HumanStatus = HumanStatus.NONE
    final_value: str | None = None


class CheckOut(BaseModel):
    rule_id: RuleId
    result: RuleResult
    fields: list[str]
    difference: float | None = None


class FlagOut(BaseModel):
    flag: Flag
    settled: bool = False
    detail: str | None = None  # e.g. the exact suspicious text, shown as plain text


class VersionsOut(BaseModel):
    app: str
    prompts: str
    rules: str
    pass_mark: float


class BillResult(BaseModel):
    bill_id: str
    state: BillState
    document_type: DocumentType | None
    approve_locked: bool
    values_left: int
    flags: list[FlagOut] = Field(default_factory=list)
    values: list[ValueOut] = Field(default_factory=list)
    checks: list[CheckOut] = Field(default_factory=list)
    versions: VersionsOut

    def to_api(self) -> dict[str, Any]:
        """JSON-ready dict in the exact BRD 11.2 layout."""
        data = self.model_dump(mode="json")
        for value in data["values"]:
            if value.get("reason") is None:
                value.pop("reason", None)
        return data


class ErrorDetail(BaseModel):
    code: ErrorCode
    message: str


class ErrorBody(BaseModel):
    error: ErrorDetail


APP_VERSION = "0.1.0"
RULES_VERSION = "r1"
PROMPTS_VERSION = "p1"
