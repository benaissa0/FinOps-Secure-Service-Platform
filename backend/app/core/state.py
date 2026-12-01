"""Core Pydantic models (docs 03 §4, binding names). extra="forbid" everywhere."""
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class BorrowerProfile(BaseModel):
    model_config = ConfigDict(extra="forbid")
    activity: str | None = None
    purpose: str | None = None
    amount_requested: int | None = None  # TND
    term_months: int | None = None
    monthly_income: int | None = None
    monthly_expenses: int | None = None
    existing_debt_payments: int | None = None
    activity_months: int | None = None
    customer_ref: str = ""
    email_domain: str | None = None
    objections: list[str] = []
    sentiment: float | None = None
    intent: Literal["browsing", "comparing", "ready", "walking_away"] | None = None
    degraded: bool = False


class ScheduleRow(BaseModel):
    model_config = ConfigDict(extra="forbid")
    k: int
    due_in_months: int
    principal: float
    interest: float
    balance: float


class Quote(BaseModel):
    model_config = ConfigDict(extra="forbid")
    product_id: Literal["MA", "EA", "TE"]
    amount: int
    term_months: int
    apr: float
    installment: float
    total_cost: float
    fee: int
    schedule: list[ScheduleRow]
    issued_at: datetime
    ttl_s: int = 600


class EligibilityResult(BaseModel):
    model_config = ConfigDict(extra="forbid")
    decision: Literal["RECOMMEND_APPROVE", "REFER", "DECLINE"]
    dsr: float
    reason_codes: list[str]
    reasons_fr: list[str]
    features_used: list[str]


class RiskDecision(BaseModel):
    model_config = ConfigDict(extra="forbid")
    decision: Literal["APPROVE", "REVIEW", "BLOCK"]
    rules_hit: list[str]
    if_percentile: float | None = None
    reasons: list[str]
    degraded: bool = False


class GateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    gate_id: str
    session_id: str
    application_id: str
    reasons: list[str]
    summary: dict
    deadline_ts: datetime
    status: Literal["pending", "approved", "rejected", "expired"]


class PaymentRecord(BaseModel):
    model_config = ConfigDict(extra="forbid")
    status: Literal["none", "pending", "succeeded", "failed"] = "none"
    stripe_session_id: str | None = None
    checkout_url: str | None = None
    fee_tnd: int
    fee_eur_cents: int
    idem_key: str
    attempts: int = 0
    last_event_id: str | None = None


class Envelope(BaseModel):
    model_config = ConfigDict(extra="forbid")
    v: int = 1
    seq: int
    ts: datetime
    type: str
    session_id: str | None = None
    payload: dict


class Recommendation(BaseModel):
    model_config = ConfigDict(extra="forbid")
    id: str
    title_fr: str
    rationale_fr: str
    impact: Literal["low", "medium", "high"]
    evidence: list[dict]


class Incident(BaseModel):
    model_config = ConfigDict(extra="forbid")
    id: str
    session_id: str | None
    detector: str
    severity: Literal["LOW", "MED", "HIGH"]
    status: Literal["ISOLATED", "CONFIRMED", "RELEASED"]
    evidence_idx: list[int]
    opened_at: datetime
    actions: list[str] = []


# --- CaseState: graph-level state (TypedDict for LangGraph) ---
class CaseState(BaseModel):
    """Pydantic mirror of the LangGraph CaseState dict."""
    model_config = ConfigDict(extra="forbid")
    session_id: str
    channel: str = "chat"
    locale: str = "fr"
    consent: bool = False
    transcript: list[dict] = Field(default_factory=list)  # <= max_transcript_messages
    profile: BorrowerProfile = Field(default_factory=lambda: BorrowerProfile())
    product_id: str | None = None
    amount: int | None = None
    term_months: int | None = None
    quote: Quote | None = None
    eligibility: EligibilityResult | None = None
    risk: RiskDecision | None = None
    gate: GateRequest | None = None
    payment: PaymentRecord | None = None
    loan_status: str = "INQUIRY"
    events: list[str] = []  # additive via operator.add in graph reducer
    errors: list[str] = []
    quarantined: bool = False


LOAN_STATUSES = [
    "INQUIRY", "PROFILED", "QUOTED", "ELIGIBILITY_DONE", "RISK_CLEARED",
    "AWAITING_OFFICER", "APPROVED", "PAYMENT_PENDING", "PAID", "DISBURSED_SIM",
]
TERMINAL_STATUSES = ["DECLINED", "BLOCKED", "REJECTED", "EXPIRED", "QUARANTINED", "ABANDONED"]
_ALL_STATUSES = LOAN_STATUSES + TERMINAL_STATUSES

_VALID_TRANSITIONS: dict[str, set[str]] = {
    "INQUIRY": {"PROFILED"},
    "PROFILED": {"QUOTED"},
    "QUOTED": {"ELIGIBILITY_DONE"},
    "ELIGIBILITY_DONE": {"RISK_CLEARED", "DECLINED", "BLOCKED"},
    "RISK_CLEARED": {"AWAITING_OFFICER", "BLOCKED", "DECLINED"},
    "AWAITING_OFFICER": {"APPROVED", "REJECTED", "EXPIRED", "QUARANTINED"},
    "APPROVED": {"PAYMENT_PENDING", "QUARANTINED"},
    "PAYMENT_PENDING": {"PAID", "REJECTED", "EXPIRED", "QUARANTINED"},
    "QUOTED": {"ELIGIBILITY_DONE", "DECLINED"},
    "PAID": {"DISBURSED_SIM"},
    "DISBURSED_SIM": set(),
    "DECLINED": set(), "BLOCKED": set(), "REJECTED": set(),
    "EXPIRED": set(), "QUARANTINED": set(), "ABANDONED": set(),
}


def transition(from_status: str, to_status: str) -> str:
    if to_status not in _VALID_TRANSITIONS.get(from_status, set()):
        raise ValueError(f"INVALID_STATUS_TRANSITION:{from_status}->{to_status}")
    return to_status
