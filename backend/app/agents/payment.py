"""Payment Agent (docs 05 §5). Refuses without: approved gate, risk != BLOCK, audit commit,
fee within policy, session not quarantined (C2/C11 + policy)."""
import hashlib

from sqlalchemy.orm import Session as OrmSession

from app.agents.eligibility import compute_fee
from app.config import get_settings
from app.control.audit_writer import get_audit_writer
from app.db import repos
from app.core.errors import PolicyViolation
from app.core.events import bus


def idem_key(session_id: str, application_id: str, fee_tnd: int) -> str:
    s = get_settings()
    raw = f"{session_id}|{application_id}|{fee_tnd}"
    return hashlib.sha256(raw.encode()).hexdigest()


def create_checkout_for_application(state: dict) -> dict:
    from app.graph.build import current_db
    from app.providers.stripe_client import get_stripe
    db = current_db()
    s = get_settings()
    session_id = state["session_id"]
    application_id = state["application_id"]

    # --- policy preconditions (fail-closed) ---
    risk = state.get("risk") or {}
    gate = state.get("gate") or {}
    if gate.get("status") != "approved":
        raise PolicyViolation("PAYMENT_REQUIRES_APPROVED_GATE")
    if risk.get("decision") == "BLOCK":
        raise PolicyViolation("PAYMENT_FORBIDDEN_WHEN_BLOCK")

    sess_row = repos.get_session(db, session_id)
    if sess_row is None or repos.is_quarantined(db, session_id):
        raise PolicyViolation("SESSION_QUARANTINED_OR_MISSING")

    amount = int(state["amount"])
    fee_tnd = compute_fee(amount)
    if not (s.fee_min <= fee_tnd <= s.fee_max):
        raise PolicyViolation("FEE_OUT_OF_POLICY")
    fee_eur_cents = round(fee_tnd / s.tnd_per_eur * 100)
    key = idem_key(session_id, application_id, fee_tnd)

    existing = repos.get_payment_by_application(db, application_id)
    if existing and existing.status == "pending" and existing.stripe_session_id:
        # idempotent replay (C4): return the same checkout
        return _payment_dict(existing)

    provider = get_stripe()
    from app.core.clock import utcnow
    base = "http://localhost:3000"
    result = provider.create_checkout_session(
        idem_key=key, fee_eur_cents=fee_eur_cents, session_id=session_id,
        application_id=application_id,
        success_url=f"{base}/mock-checkout/{session_id}?app={application_id}&outcome=succeeded",
        cancel_url=f"{base}/mock-checkout/{session_id}?app={application_id}&outcome=failed",
    )
    # C4: idempotency key recorded once
    repos.record_idem_key(db, key, result["id"])

    # C11: audit commit BEFORE money-moving confirmation; failure aborts payment
    audit = get_audit_writer()
    from app.control.audit_writer import canonical_json, sha256_hex
    in_hash = sha256_hex(canonical_json({"session_id": session_id, "application_id": application_id,
                                         "fee_tnd": fee_tnd}))
    out_hash = sha256_hex(canonical_json({"stripe_session_id": result["id"]}))
    try:
        audit.append(actor="payment_agent", action="payment.session_created",
                     session_id=session_id, in_hash=in_hash, out_hash=out_hash)
    except PolicyViolation:
        raise
    except Exception as e:
        raise PolicyViolation("AUDIT_UNAVAILABLE_NO_PAYMENT") from e

    attempts = (existing.attempts + 1) if existing else 1
    row = repos.create_payment(
        db, application_id=application_id, session_id=session_id, fee_tnd=fee_tnd,
        fee_eur_cents=fee_eur_cents, idem_key=key, stripe_session_id=result["id"],
        checkout_url=result["url"],
    )
    row.attempts = attempts
    db.commit()
    bus.publish("payment.session_created", session_id,
                {"application_id": application_id, "stripe_session_id": result["id"],
                 "checkout_url": result["url"], "fee_tnd": fee_tnd,
                 "fee_eur_cents": fee_eur_cents, "idem_key": key})
    return _payment_dict(row)


def _payment_dict(row) -> dict:
    return {"status": row.status, "stripe_session_id": row.stripe_session_id,
            "checkout_url": row.checkout_url, "fee_tnd": row.fee_tnd,
            "fee_eur_cents": row.fee_eur_cents, "idem_key": row.idem_key,
            "attempts": row.attempts, "last_event_id": row.last_event_id}


def handle_payment_event(db: OrmSession, event: dict) -> dict:
    """Webhook processing: dedupe (C5), forward-only status, resume graph."""
    from app.graph.build import resume_payment
    event_id = event["id"]
    etype = event["type"]
    if not repos.record_webhook_event(db, event_id, etype):
        return {"deduped": True, "status": None}
    obj = event.get("data", {}).get("object", {})
    meta = obj.get("metadata", {})
    session_id = meta.get("session_id")
    application_id = meta.get("application_id")
    if not session_id or not application_id:
        return {"deduped": False, "status": None, "ignored": "no metadata"}

    status_move = None
    if etype == "checkout.session.completed":
        status_move = "succeeded"
    elif etype in ("payment_intent.payment_failed", "checkout.session.expired"):
        status_move = "failed"
    else:
        return {"deduped": False, "status": None, "ignored": "unhandled type"}

    row = repos.get_payment_by_application(db, application_id)
    if row is None:
        return {"deduped": False, "status": None, "ignored": "no payment row"}
    # forward-only (C5): never move status backwards
    order = {"pending": 0, "failed": 0, "succeeded": 1}
    if order.get(row.status, 0) >= order.get(status_move, 0) and row.status == "succeeded":
        return {"deduped": False, "status": row.status, "ignored": "backward move"}

    if status_move == "succeeded":
        repos.set_payment_status(db, row.id, "succeeded", event_id)
        bus.publish("payment.succeeded", session_id,
                    {"application_id": application_id, "event_id": event_id})
    else:
        bus.publish("payment.failed", session_id,
                    {"application_id": application_id, "event_id": event_id})

    res = resume_payment(db, session_id, application_id,
                         {"status": status_move, "event_id": event_id})
    return {"deduped": False, "status": res.get("status"), "resumed": True}
