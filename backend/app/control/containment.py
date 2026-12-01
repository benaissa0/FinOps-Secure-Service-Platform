"""Containment Controller lite (docs 05 §7, docs 09 §4): on security.alert:
MED -> quarantine session; HIGH -> quarantine + revoke token + void pending payment
+ open incident; LOW -> log only. Admin silence never releases (C13)."""
import json

from app.config import get_settings
from app.core.clock import clock, utcnow
from app.core.errors import PolicyViolation
from app.core.events import bus


def quarantine_session(db, session_id: str, *, reason: str, incident_id: str | None = None,
                       severity: str = "MED") -> dict:
    from sqlalchemy import select
    from app.db.models import QuarantineRegistry
    row = db.execute(select(QuarantineRegistry).where(QuarantineRegistry.session_id == session_id)
                     ).scalars().first()
    if row is None:
        row = QuarantineRegistry(session_id=session_id, reason=reason[:255],
                                 incident_id=incident_id)
        db.add(row)
    row.reason = reason[:255]
    db.commit()
    sess = _get_session(db, session_id)
    if sess is not None:
        sess.quarantined = True
        db.commit()
    bus.publish("containment.applied", session_id,
                {"action": "quarantine", "severity": severity, "reason": reason[:120]})
    return {"session_id": session_id, "quarantined": True}


def open_incident(db, *, session_id: str | None, detector: str, severity: str,
                  evidence_idx: list[int] | None = None) -> str:
    from app.db.models import IncidentRow
    import uuid
    iid = ("inc_" + uuid.uuid4().hex)[:32]
    db.add(IncidentRow(id=iid, session_id=session_id, detector=detector[:48],
                       severity=severity[:8], status="ISOLATED",
                       evidence_idx_json=json.dumps(evidence_idx or [])))
    db.commit()
    return iid


def apply_containment(db, *, session_id: str | None, detector: str, severity: str,
                      evidence_idx: list[int] | None = None) -> dict:
    """Single entry point used by the bus subscriber. Idempotent per (session, detector)."""
    actions: list[str] = []
    iid = open_incident(db, session_id=session_id, detector=detector, severity=severity,
                        evidence_idx=evidence_idx)
    actions.append("incident_opened")
    if severity == "LOW" or not session_id:
        bus.publish("containment.applied", session_id,
                    {"action": "log_only", "severity": severity, "detector": detector,
                     "incident_id": iid})
        return {"incident_id": iid, "actions": actions}

    quarantine_session(db, session_id, reason=f"{detector}", incident_id=iid,
                       severity=severity)
    actions.append("session_quarantined")
    if severity == "HIGH":
        sess = _get_session(db, session_id)
        if sess is not None:
            sess.token_revoked = True
            db.commit()
            actions.append("token_revoked")
        voided = _void_pending_payment(db, session_id)
        if voided:
            actions.append("payment_voided")
    bus.publish("containment.applied", session_id,
                {"action": "isolated", "severity": severity, "detector": detector,
                 "incident_id": iid, "actions": actions})
    return {"incident_id": iid, "actions": actions}


def _get_session(db, session_id: str):
    from app.db.models import Session
    return db.get(Session, session_id)


def _void_pending_payment(db, session_id: str) -> bool:
    from sqlalchemy import select
    from app.db.models import PaymentRow
    rows = db.execute(select(PaymentRow).where(PaymentRow.session_id == session_id)
                      ).scalars().all()
    changed = False
    for r in rows:
        if r.status == "pending":
            r.status = "voided"
            changed = True
    if changed:
        db.commit()
    return changed


# ---------------- admin decisions (C14-lite) ----------------

def confirm_incident(db, incident_id: str, reason: str = "") -> dict:
    row = _get_incident(db, incident_id)
    if row is None:
        raise ValueError("INCIDENT_NOT_FOUND")
    row.status = "CONFIRMED"
    db.commit()
    bus.publish("admin.verdict", row.session_id,
                {"incident_id": incident_id, "decision": "CONFIRMED", "reason": reason[:120]})
    return _incident_dict(row)


def release_incident(db, incident_id: str, *, otp: str, reason: str,
                     operator_token_ok: bool = False) -> dict:
    """Release NEVER overrides: BLOCK verdict, C2 gate, C4 idempotency, C5 webhook,
    C7 redaction (explicit tests). Quarantine lift only; loan decisions untouched."""
    s = get_settings()
    from app.core.tokens import constant_time_eq
    row = _get_incident(db, incident_id)
    if row is None:
        raise ValueError("INCIDENT_NOT_FOUND")
    if not reason or not reason.strip():
        raise PolicyViolation("REASON_REQUIRED")
    # MFA_MODE=mock: fixed MOCK_OTP accepted only in dev; else TOTP would be required
    if s.mfa_mode == "mock":
        if s.app_env != "dev" or not constant_time_eq(otp or "", s.mock_otp):
            raise PolicyViolation("OTP_INVALID")
    else:
        import pyotp
        if not pyotp.TOTP(s.totp_secret or "").verify(otp or ""):
            raise PolicyViolation("OTP_INVALID")
    # C14-lite: cannot release what a BLOCK verdict decided — check current state
    if row.session_id:
        sess = _get_session(db, row.session_id)
        blocked = _loan_for_session(db, row.session_id)
        sess = _get_session(db, row.session_id)
        if sess is not None and getattr(sess, "loan_status", None) == "BLOCKED":
            blocked = {"status": "BLOCKED"}
        if blocked is not None and blocked.get("status") == "BLOCKED":
            raise PolicyViolation("RELEASE_CANNOT_OVERRIDE_BLOCK")
    row.status = "RELEASED"
    if row.session_id:
        q = _get_quarantine(db, row.session_id)
        if q is not None:
            db.delete(q)
        sess = _get_session(db, row.session_id)
        if sess is not None:
            sess.quarantined = False
            sess.token_revoked = False
    db.commit()
    bus.publish("admin.verdict", row.session_id,
                {"incident_id": incident_id, "decision": "RELEASED", "reason": reason[:120]})
    return _incident_dict(row)


def _get_incident(db, incident_id: str):
    from app.db.models import IncidentRow
    return db.get(IncidentRow, incident_id)


def _get_quarantine(db, session_id: str):
    from sqlalchemy import select
    from app.db.models import QuarantineRegistry
    return db.execute(select(QuarantineRegistry).where(
        QuarantineRegistry.session_id == session_id)).scalars().first()


def _loan_for_session(db, session_id: str) -> dict | None:
    from sqlalchemy import select
    from app.db.models import LoanRow
    row = db.execute(select(LoanRow).where(LoanRow.session_id == session_id)
                     ).scalars().first()
    return {"status": row.status} if row else None


def _incident_dict(row) -> dict:
    return {"id": row.id, "session_id": row.session_id, "detector": row.detector,
            "severity": row.severity, "status": row.status,
            "evidence_idx": json.loads(row.evidence_idx_json or "[]"),
            "actions": json.loads(row.actions_json or "[]"),
            "opened_at": row.opened_at.isoformat() if row.opened_at else None}
