"""Thin repository layer over SQLAlchemy models (single place agents touch the DB)."""
import json
from datetime import timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session as OrmSession

from app.core.clock import clock, utcnow
from app.db.models import (Application, Customer, GateRow, IncidentRow, LoanRow,
                           Message, PaymentRow, Product, QuarantineRegistry,
                           RiskDecisionRow, SectorMedian, Session, WebhookEvent,
                           IdempotencyKey)


def _j(obj) -> str:
    return json.dumps(obj, ensure_ascii=False)


def _uj(s: str):
    return json.loads(s) if s else []


# --- sessions ---
def create_session(db: OrmSession, *, session_id: str, channel: str, locale: str,
                   consent: bool, customer_ref: str = "", device_fp: str = "",
                   national_id_hash: str = "", email_domain: str = "") -> Session:
    row = Session(id=session_id, channel=channel, locale=locale, consent=consent,
                  customer_ref=customer_ref, device_fp=device_fp,
                  national_id_hash=national_id_hash, email_domain=email_domain)
    db.add(row)
    db.commit()
    return row


def get_session(db: OrmSession, session_id: str) -> Session | None:
    return db.get(Session, session_id)


def set_loan_status(db: OrmSession, session_id: str, status: str) -> None:
    from app.core.state import LOAN_STATUSES
    s = db.get(Session, session_id)
    if s:
        s.loan_status = status
        if status in LOAN_STATUSES:
            s.max_rank = max(s.max_rank, LOAN_STATUSES.index(status))
        db.commit()


def quarantine_session(db: OrmSession, session_id: str, reason: str = "", incident_id: str | None = None) -> None:
    if not db.get(QuarantineRegistry, session_id):
        db.add(QuarantineRegistry(session_id=session_id, reason=reason, incident_id=incident_id))
    s = db.get(Session, session_id)
    if s:
        s.quarantined = True
    db.commit()


def is_quarantined(db: OrmSession, session_id: str) -> bool:
    return db.get(QuarantineRegistry, session_id) is not None


def add_message(db: OrmSession, session_id: str, role: str, text: str) -> None:
    db.add(Message(session_id=session_id, role=role, text=text))
    db.commit()


def get_messages(db: OrmSession, session_id: str, limit: int = 20) -> list[Message]:
    rows = db.execute(
        select(Message).where(Message.session_id == session_id)
        .order_by(Message.id.desc()).limit(limit)
    ).scalars().all()
    return list(reversed(rows))


# --- applications ---
def create_application(db: OrmSession, *, application_id: str, session_id: str,
                       product_id: str, amount: int, term_months: int,
                       customer_ref: str = "") -> Application:
    row = Application(id=application_id, session_id=session_id, product_id=product_id,
                      amount=amount, term_months=term_months, status="SUBMITTED",
                      created_ts_float=clock.time())
    db.add(row)
    db.commit()
    return row


def get_application(db: OrmSession, application_id: str) -> Application | None:
    return db.get(Application, application_id)


def apps_for_ref(db: OrmSession, customer_ref: str, since_ts: float | None = None) -> list[Application]:
    return []


def recent_apps_by_customer(db: OrmSession, customer_ref: str, since_ts: float | None = None) -> list[Application]:
    q = db.execute(
        select(Application).where(Application.created_ts_float >= (since_ts or 0))
    ).scalars().all()
    out = []
    for a in q:
        s = db.get(Session, a.session_id)
        if s and (s.customer_ref == customer_ref or (s.device_fp and s.device_fp == _ref_device_fp(db, customer_ref))):
            out.append(a)
    return out


def _ref_device_fp(db: OrmSession, customer_ref: str) -> str:
    s = db.execute(select(Session).where(Session.customer_ref == customer_ref)).scalars().first()
    return s.device_fp if s else ""


def national_id_linked_elsewhere(db: OrmSession, national_id_hash: str, customer_ref: str) -> bool:
    if not national_id_hash:
        return False
    rows = db.execute(select(Session).where(Session.national_id_hash == national_id_hash)).scalars().all()
    return any(s.customer_ref and s.customer_ref != customer_ref for s in rows)


# --- products / reference ---
def list_products(db: OrmSession) -> list[Product]:
    return list(db.execute(select(Product)).scalars().all())


def get_product(db: OrmSession, product_id: str) -> Product | None:
    return db.get(Product, product_id)


def get_sector_median(db: OrmSession, sector: str) -> int | None:
    row = db.get(SectorMedian, sector)
    return row.median_income if row else None


def get_customer(db: OrmSession, customer_ref: str) -> Customer | None:
    return db.get(Customer, customer_ref)


# --- gates ---
def create_gate(db: OrmSession, *, gate_id: str, session_id: str, application_id: str,
                reasons: list, summary: dict, deadline_ts) -> GateRow:
    row = GateRow(gate_id=gate_id, session_id=session_id, application_id=application_id,
                  reasons_json=_j(reasons), summary_json=_j(summary), deadline_ts=deadline_ts)
    db.add(row)
    db.commit()
    return row


def get_gate(db: OrmSession, gate_id: str) -> GateRow | None:
    return db.get(GateRow, gate_id)


def resolve_gate(db: OrmSession, gate_id: str, status: str, reason: str = "") -> GateRow | None:
    g = db.get(GateRow, gate_id)
    if g and g.status == "pending":
        g.status = status
        g.resolved_at = utcnow()
        g.verdict_reason = reason
        db.commit()
    return g


def pending_gates(db: OrmSession) -> list[GateRow]:
    return list(db.execute(select(GateRow).where(GateRow.status == "pending")).scalars().all())


# --- payments ---
def create_payment(db: OrmSession, *, application_id: str, session_id: str, fee_tnd: int,
                   fee_eur_cents: int, idem_key: str, stripe_session_id: str = "",
                   checkout_url: str = "") -> PaymentRow:
    row = PaymentRow(application_id=application_id, session_id=session_id, fee_tnd=fee_tnd,
                     fee_eur_cents=fee_eur_cents, idem_key=idem_key,
                     stripe_session_id=stripe_session_id, checkout_url=checkout_url)
    db.add(row)
    db.commit()
    return row


def get_payment_by_application(db: OrmSession, application_id: str) -> PaymentRow | None:
    return db.execute(
        select(PaymentRow).where(PaymentRow.application_id == application_id)
    ).scalars().first()


def set_payment_status(db: OrmSession, payment_id: int, status: str, event_id: str | None = None) -> None:
    p = db.get(PaymentRow, payment_id)
    if p:
        p.status = status  # forward-only enforced by caller
        if event_id:
            p.last_event_id = event_id
        db.commit()


def record_webhook_event(db: OrmSession, event_id: str, type_: str) -> bool:
    """Dedupe by event id (C5). Returns True if first time."""
    if db.get(WebhookEvent, event_id):
        return False
    db.add(WebhookEvent(event_id=event_id, type=type_))
    db.commit()
    return True


def record_idem_key(db: OrmSession, key: str, stripe_session_id: str) -> bool:
    if db.get(IdempotencyKey, key):
        return False
    db.add(IdempotencyKey(key=key, stripe_session_id=stripe_session_id))
    db.commit()
    return True


# --- loans ---
def upsert_loan(db: OrmSession, **kw) -> LoanRow:
    app_id = kw["application_id"]
    row = db.get(LoanRow, app_id)
    if not row:
        row = LoanRow(application_id=app_id, session_id=kw.get("session_id", ""))
        db.add(row)
    for k, v in kw.items():
        setattr(row, k, v)
    db.commit()
    return row


# --- incidents ---
def create_incident(db: OrmSession, *, id: str, session_id: str | None, detector: str,
                    severity: str, evidence_idx: list, actions: list) -> IncidentRow:
    row = IncidentRow(id=id, session_id=session_id, detector=detector, severity=severity,
                      evidence_idx_json=_j(evidence_idx), actions_json=_j(actions))
    db.add(row)
    db.commit()
    return row


def get_incident(db: OrmSession, incident_id: str) -> IncidentRow | None:
    return db.get(IncidentRow, incident_id)


def set_incident_status(db: OrmSession, incident_id: str, status: str, action: str | None = None) -> IncidentRow | None:
    inc = db.get(IncidentRow, incident_id)
    if inc:
        inc.status = status
        if action:
            acts = _uj(inc.actions_json)
            acts.append(action)
            inc.actions_json = _j(acts)
        db.commit()
    return inc


def list_incidents(db: OrmSession) -> list[IncidentRow]:
    return list(db.execute(select(IncidentRow).order_by(IncidentRow.opened_at.desc())).scalars().all())
