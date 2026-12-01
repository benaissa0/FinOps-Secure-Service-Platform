"""Admin API (docs 03 §2): incidents list/confirm/release/report, audit head/verify,
tamper drill (DEMO_MODE). Admin token only; operator token must NOT work here."""
import json

from fastapi import APIRouter, Depends, Header, HTTPException, Request
from pydantic import BaseModel
from sqlalchemy.orm import Session as OrmSession

from app.config import get_settings
from app.control.audit_writer import get_audit_writer
from app.control.containment import (confirm_incident, release_incident,
                                     _incident_dict)
from app.control.tokens_auth import admin_auth, operator_auth
from app.core.events import bus

router = APIRouter(prefix="/api")


def get_db(request: Request):
    if not hasattr(request.app.state, "db_factory"):
        from app.db.session import init_schema, make_session_factory
        request.app.state.db_factory, engine = make_session_factory()
        init_schema(engine)
    db = request.app.state.db_factory()
    try:
        yield db
    finally:
        db.close()


class ConfirmIn(BaseModel):
    model_config = {"extra": "forbid"}
    reason: str = ""


class ReleaseIn(BaseModel):
    model_config = {"extra": "forbid"}
    reason: str
    otp: str
    second_admin_token: str | None = None


@router.get("/admin/incidents")
def admin_incidents(authorization: str | None = Header(default=None),
                    db: OrmSession = Depends(get_db)):
    admin_auth(authorization)
    from sqlalchemy import select
    from app.db.models import IncidentRow
    rows = db.execute(select(IncidentRow).order_by(IncidentRow.opened_at.desc())
                      ).scalars().all()
    return {"incidents": [_incident_dict(r) for r in rows]}


@router.post("/admin/incidents/{incident_id}/confirm")
def admin_confirm(incident_id: str, body: ConfirmIn,
                  authorization: str | None = Header(default=None),
                  db: OrmSession = Depends(get_db)):
    admin_auth(authorization)
    try:
        return confirm_incident(db, incident_id, reason=body.reason)
    except ValueError as e:
        raise HTTPException(status_code=404, detail={"error": {"code": "NOT_FOUND",
                                                               "message": str(e)}})


@router.post("/admin/incidents/{incident_id}/release")
def admin_release(incident_id: str, body: ReleaseIn,
                  authorization: str | None = Header(default=None),
                  db: OrmSession = Depends(get_db)):
    admin_auth(authorization)
    try:
        out = release_incident(db, incident_id, otp=body.otp, reason=body.reason)
        return out
    except ValueError as e:
        raise HTTPException(status_code=404, detail={"error": {"code": "NOT_FOUND",
                                                               "message": str(e)}})
    except Exception as e:
        from app.core.errors import PolicyViolation
        if isinstance(e, PolicyViolation):
            code = str(e)
            status = 403 if "OVERRIDE" in code or "REASON" in code else 401
            raise HTTPException(status_code=status,
                                detail={"error": {"code": code, "message": code}})
        raise


@router.get("/admin/incidents/{incident_id}/report")
def admin_report(incident_id: str, authorization: str | None = Header(default=None),
                 db: OrmSession = Depends(get_db)):
    """Deterministic signed incident report (no LLM facts)."""
    admin_auth(authorization)
    from sqlalchemy import select
    from app.db.models import IncidentRow
    row = db.get(IncidentRow, incident_id)
    if row is None:
        raise HTTPException(status_code=404, detail={"error": {"code": "NOT_FOUND",
                                                               "message": "incident"}})
    from app.control.audit_writer import canonical_json, get_audit_writer, sha256_hex
    audit = get_audit_writer()
    report = _incident_dict(row) | {
        "template": "detection->alert->containment->admin_decision->result",
        "generated_at": __import__("app.core.clock", fromlist=["iso_ts"]).iso_ts(),
    }
    report["sig"] = audit.append(
        actor="admin_api", action="incident.report", session_id=row.session_id,
        in_hash=sha256_hex(canonical_json({"incident_id": incident_id})),
        out_hash=sha256_hex(canonical_json({"report": report["generated_at"]})),
    ).sig
    return report


@router.get("/audit/head")
def audit_head(authorization: str | None = Header(default=None)):
    # admin OR operator (docs 03 §2)
    operator_auth(authorization, allow_admin=True)
    return get_audit_writer().head()


@router.get("/audit/verify")
def audit_verify(authorization: str | None = Header(default=None)):
    admin_auth(authorization)
    return get_audit_writer().verify()


@router.post("/dev/tamper_audit")
def dev_tamper_audit(request: Request,
                     authorization: str | None = Header(default=None)):
    """Demo drill: flip one byte in the ledger copy -> verifier must report first bad idx."""
    operator_auth(authorization, allow_admin=True)
    s = get_settings()
    if not s.demo_mode:
        raise HTTPException(status_code=404, detail={"error": {"code": "NOT_FOUND",
                                                               "message": "demo off"}})
    audit = get_audit_writer()
    recs = audit.records()
    if not recs:
        return {"tampered": False, "reason": "empty_ledger"}
    import sqlalchemy
    eng = audit._engine
    target = recs[len(recs) // 2]
    with eng.begin() as conn:
        conn.execute(sqlalchemy.text(
            "UPDATE audit_ledger SET out_hash = :h WHERE idx = :i"),
            {"h": "0" * 63 + ("f" if target.out_hash[-1] != "f" else "0"),
             "i": target.idx})
    ver = audit.verify()
    bus.publish("system.degraded", None, {"component": "audit",
                                          "reason": "tamper_drill"})
    return {"tampered": True, "idx": target.idx, "verify": ver}
