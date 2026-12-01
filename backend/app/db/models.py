"""SQLAlchemy models (docs 02/03). SQLite WAL, D1 deviation."""
from datetime import datetime

from sqlalchemy import (Boolean, DateTime, Float, ForeignKey, Integer, JSON,
                        String, Text, UniqueConstraint, create_engine)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship

from app.core.clock import utcnow


class Base(DeclarativeBase):
    pass


def _ts() -> datetime:
    return utcnow()


class Product(Base):
    __tablename__ = "products"
    id: Mapped[str] = mapped_column(String(4), primary_key=True)
    name_fr: Mapped[str] = mapped_column(String(64))
    min_amount: Mapped[int] = mapped_column(Integer)
    max_amount: Mapped[int] = mapped_column(Integer)
    min_term: Mapped[int] = mapped_column(Integer)
    max_term: Mapped[int] = mapped_column(Integer)
    apr: Mapped[float] = mapped_column(Float)


class Session(Base):
    __tablename__ = "sessions"
    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    channel: Mapped[str] = mapped_column(String(8), default="chat")
    locale: Mapped[str] = mapped_column(String(4), default="fr")
    consent: Mapped[bool] = mapped_column(Boolean, default=False)
    loan_status: Mapped[str] = mapped_column(String(24), default="INQUIRY")
    quarantined: Mapped[bool] = mapped_column(Boolean, default=False)
    injection_flags: Mapped[int] = mapped_column(Integer, default=0)
    token_revoked: Mapped[bool] = mapped_column(Boolean, default=False)
    customer_ref: Mapped[str] = mapped_column(String(32), default="")
    device_fp: Mapped[str] = mapped_column(String(64), default="")
    national_id_hash: Mapped[str] = mapped_column(String(64), default="")
    email_domain: Mapped[str] = mapped_column(String(128), default="")
    max_rank: Mapped[int] = mapped_column(Integer, default=0)  # furthest funnel stage reached
    created_at: Mapped[datetime] = mapped_column(DateTime, default=_ts)
    seeded: Mapped[bool] = mapped_column(Boolean, default=False)


class Message(Base):
    __tablename__ = "messages"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    session_id: Mapped[str] = mapped_column(String(32), index=True)
    role: Mapped[str] = mapped_column(String(12))  # user | assistant
    text: Mapped[str] = mapped_column(Text)  # redacted before insert
    created_at: Mapped[datetime] = mapped_column(DateTime, default=_ts)


class Customer(Base):
    __tablename__ = "customers"
    customer_ref: Mapped[str] = mapped_column(String(32), primary_key=True)
    sector: Mapped[str] = mapped_column(String(32))
    repeat_borrower: Mapped[bool] = mapped_column(Boolean, default=False)
    national_id_hash: Mapped[str] = mapped_column(String(64), default="")
    seeded: Mapped[bool] = mapped_column(Boolean, default=True)


class SectorMedian(Base):
    __tablename__ = "sector_medians"
    sector: Mapped[str] = mapped_column(String(32), primary_key=True)
    median_income: Mapped[int] = mapped_column(Integer)


class Application(Base):
    __tablename__ = "applications"
    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    session_id: Mapped[str] = mapped_column(String(32), index=True)
    product_id: Mapped[str] = mapped_column(String(4))
    amount: Mapped[int] = mapped_column(Integer)
    term_months: Mapped[int] = mapped_column(Integer)
    status: Mapped[str] = mapped_column(String(24), default="SUBMITTED")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=_ts)
    created_ts_float: Mapped[float] = mapped_column(Float, default=0.0)  # velocity windows
    seeded: Mapped[bool] = mapped_column(Boolean, default=False)


class EligibilityResultRow(Base):
    __tablename__ = "eligibility_results"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    application_id: Mapped[str] = mapped_column(String(32), index=True)
    decision: Mapped[str] = mapped_column(String(20))
    dsr: Mapped[float] = mapped_column(Float)
    reason_codes_json: Mapped[str] = mapped_column(Text, default="[]")


class RiskDecisionRow(Base):
    __tablename__ = "risk_decisions"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    application_id: Mapped[str] = mapped_column(String(32), index=True)
    decision: Mapped[str] = mapped_column(String(10))
    if_percentile: Mapped[float | None] = mapped_column(Float, nullable=True)
    rules_hit_json: Mapped[str] = mapped_column(Text, default="[]")


class GateRow(Base):
    __tablename__ = "gates"
    gate_id: Mapped[str] = mapped_column(String(32), primary_key=True)
    session_id: Mapped[str] = mapped_column(String(32), index=True)
    application_id: Mapped[str] = mapped_column(String(32), index=True)
    status: Mapped[str] = mapped_column(String(12), default="pending")
    reasons_json: Mapped[str] = mapped_column(Text, default="[]")
    summary_json: Mapped[str] = mapped_column(Text, default="{}")
    deadline_ts: Mapped[datetime] = mapped_column(DateTime)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=_ts)
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    verdict_reason: Mapped[str] = mapped_column(String(255), default="")


class PaymentRow(Base):
    __tablename__ = "payments"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    application_id: Mapped[str] = mapped_column(String(32), index=True)
    session_id: Mapped[str] = mapped_column(String(32), index=True)
    status: Mapped[str] = mapped_column(String(12), default="pending")
    stripe_session_id: Mapped[str] = mapped_column(String(64), default="")
    checkout_url: Mapped[str] = mapped_column(Text, default="")
    fee_tnd: Mapped[int] = mapped_column(Integer)
    fee_eur_cents: Mapped[int] = mapped_column(Integer)
    idem_key: Mapped[str] = mapped_column(String(64), index=True)
    attempts: Mapped[int] = mapped_column(Integer, default=0)
    last_event_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=_ts)


class WebhookEvent(Base):
    __tablename__ = "webhook_events"
    event_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    type: Mapped[str] = mapped_column(String(48))
    received_at: Mapped[datetime] = mapped_column(DateTime, default=_ts)


class IdempotencyKey(Base):
    __tablename__ = "idempotency_keys"
    key: Mapped[str] = mapped_column(String(64), primary_key=True)
    stripe_session_id: Mapped[str] = mapped_column(String(64))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=_ts)


class QuarantineRegistry(Base):
    __tablename__ = "quarantine_registry"
    session_id: Mapped[str] = mapped_column(String(32), primary_key=True)
    reason: Mapped[str] = mapped_column(String(255), default="")
    incident_id: Mapped[str | None] = mapped_column(String(32), nullable=True)
    quarantined_at: Mapped[datetime] = mapped_column(DateTime, default=_ts)


class IncidentRow(Base):
    __tablename__ = "incidents"
    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    session_id: Mapped[str | None] = mapped_column(String(32), nullable=True)
    detector: Mapped[str] = mapped_column(String(48))
    severity: Mapped[str] = mapped_column(String(8))
    status: Mapped[str] = mapped_column(String(12), default="ISOLATED")
    evidence_idx_json: Mapped[str] = mapped_column(Text, default="[]")
    actions_json: Mapped[str] = mapped_column(Text, default="[]")
    opened_at: Mapped[datetime] = mapped_column(DateTime, default=_ts)


class LoanRow(Base):
    __tablename__ = "loans"
    application_id: Mapped[str] = mapped_column(String(32), primary_key=True)
    session_id: Mapped[str] = mapped_column(String(32), index=True)
    customer_ref: Mapped[str] = mapped_column(String(32), default="")
    status: Mapped[str] = mapped_column(String(24), default="INQUIRY")
    amount: Mapped[int] = mapped_column(Integer, default=0)
    term_months: Mapped[int] = mapped_column(Integer, default=0)
    product_id: Mapped[str] = mapped_column(String(4), default="MA")
    apr: Mapped[float] = mapped_column(Float, default=0.0)
    installment: Mapped[float] = mapped_column(Float, default=0.0)
    fee_tnd: Mapped[int] = mapped_column(Integer, default=0)
    projected_interest: Mapped[float] = mapped_column(Float, default=0.0)
    sentiment: Mapped[float | None] = mapped_column(Float, nullable=True)
    objections_json: Mapped[str] = mapped_column(Text, default="[]")
    sector: Mapped[str] = mapped_column(String(32), default="")
    paid_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    disbursed_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=_ts)
    seeded: Mapped[bool] = mapped_column(Boolean, default=False)


class KpiSnapshot(Base):
    __tablename__ = "kpi_snapshots"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    ts: Mapped[datetime] = mapped_column(DateTime, default=_ts)
    kpis_json: Mapped[str] = mapped_column(Text)


class ForecastRow(Base):
    __tablename__ = "forecasts"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    generated_at: Mapped[datetime] = mapped_column(DateTime, default=_ts)
    horizon_h: Mapped[int] = mapped_column(Integer, default=24)
    points_json: Mapped[str] = mapped_column(Text)
    drift: Mapped[bool] = mapped_column(Boolean, default=False)
    note: Mapped[str] = mapped_column(String(255), default="")


class RecommendationRow(Base):
    __tablename__ = "recommendations"
    id: Mapped[str] = mapped_column(String(32), primary_key=True)
    title_fr: Mapped[str] = mapped_column(String(255))
    rationale_fr: Mapped[str] = mapped_column(Text)
    impact: Mapped[str] = mapped_column(String(8))
    evidence_json: Mapped[str] = mapped_column(Text, default="[]")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=_ts)


class RateBucket(Base):
    __tablename__ = "rate_buckets"
    key: Mapped[str] = mapped_column(String(64), primary_key=True)
    hits: Mapped[int] = mapped_column(Integer, default=0)
    window_start: Mapped[float] = mapped_column(Float, default=0.0)
