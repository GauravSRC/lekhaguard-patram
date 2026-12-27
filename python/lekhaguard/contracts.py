from enum import StrEnum
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

MODEL = "bharatgenai/Patram1.5-7B"
REV = "02bef1fe7f87ee19288aacca852a7314567e3d96"
CORD = "naver-clova-ix/cord-v2"
CORD_REV = "7f0115a4b758a71d6473b8d085751692da2fef98"
REQUIRED = {
    "invoice": ("supplier", "invoice_id", "date", "total"),
    "receipt": ("total",),
}
KEYS = {
    "invoice": (
        "supplier",
        "invoice_id",
        "date",
        "currency",
        "subtotal",
        "discount",
        "tax",
        "total",
    ),
    "receipt": ("subtotal", "total"),
}
MONEY = {"subtotal", "discount", "tax", "total"}


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


PROMPT_VERSION = "compact-3"
POLICY_VERSION = "margin-recovery-3"
Decoding = Literal["greedy-v1", "lmfe-v1"]


class Provenance(Strict):
    decoding_mode: Decoding = "lmfe-v1"
    model_id: str = MODEL
    model_revision: str = REV
    processor_revision: str = REV
    prompt_version: str = PROMPT_VERSION
    code_revision: str = ""
    runtime_signature: str = ""
    preprocessing: str = "RGB EXIF transpose; PDF 144 dpi; longest side <=1800"
    policy_version: str = POLICY_VERSION
    precision: str
    run_id: str
    origin: Literal["fixture", "recorded", "live"]
    arm: str
    threshold: int
    max_new_tokens: int
    per_page_additional_reads: int = Field(ge=0, le=2)


class Observation(Strict):
    value: str | None = Field(max_length=180)
    label: str = Field(max_length=140)
    context: str = Field(max_length=320)
    ambiguous: bool


class Answer(Strict):
    kind: Literal["invoice", "receipt", "other", "unclear"]
    fields: dict[str, Observation]


class Read(Strict):
    page: int = Field(ge=1, le=5)
    crop: list[int] | None = Field(default=None, min_length=4, max_length=4)
    targets: list[str]
    pixels: int = Field(gt=0)
    elapsed_ms: int = Field(ge=0)
    preprocessing_ms: int = Field(default=0, ge=0)
    generation_ms: int = Field(default=0, ge=0)
    decode_ms: int = Field(default=0, ge=0)
    region: Literal["page", "margin_trim", "uniform", "full_fallback"] = "page"
    selection: str = "initial"
    failure_phase: str | None = None
    exception: str | None = None
    page_size: list[int] = Field(default_factory=list)
    input_tokens: int | None = None
    output_tokens: int | None = None
    answer: Answer | None = None
    error: str | None = None


class Check(Strict):
    name: str
    status: Literal["pass", "fail", "unknown"]


class FieldResult(Strict):
    key: str
    raw: str | None
    normalized: str | None
    status: Literal["accept", "review", "abstain"]
    reasons: list[str]
    page: int
    crop: list[int] | None
    evidence: str
    evidence_type: Literal["page", "context_band", "none"]
    limitations: str
    checks: list[Check]
    reads: int
    primary_read: int | None = None
    observation_states: list[str] = Field(default_factory=list)
    risk: int
    alternatives: list[str]
    provenance: Provenance


class Result(Strict):
    schema_version: Literal[2]
    input_sha256: str = Field(pattern="^[a-f0-9]{64}$")
    domain: Literal["invoice", "receipt"]
    required: list[str]
    status: Literal["accept", "review", "abstain"]
    business: list[Check]
    fields: list[FieldResult]
    reads: list[Read]
    provenance: Provenance


class JobState(StrEnum):
    queued = "queued"
    running = "running"
    completed = "completed"
    failed = "failed"
    cancelled = "cancelled"
    unavailable = "unavailable"
