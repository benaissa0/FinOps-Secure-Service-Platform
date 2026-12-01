"""HITL endpoints (docs 03 §2): pending gates, verdict, TTL sweep."""
from fastapi import APIRouter, Depends, Header, HTTPException, Request
from pydantic import BaseModel
from sqlalchemy.orm import Session as OrmSession

from app.config import get_settings
from app.db import repos
from app.core.clock import as_aware, clock, utcnow
from app.core.errors import AuthError
from app.core.events import bus
from app.core.tokens import constant_time_eq
from app.graph.build import expire_gate, resume_gate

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


def _operator_auth(authorization: str | None) -> None:
    s = get_settings()
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail={"error": {"code": "NO_TOKEN", "message": "Token requis."}})
    token = authorization.removeprefix("Bearer ").strip()
    if not constant_time_eq(token, s.operator_token):
        raise HTTPException(status_code=403, detail={"error": {"code": "FORBIDDEN", "message": "Opérateur requis."}})


@router.get("/hitl/pending")
def hitl_pending(authorization: str | None = Header(default=None),
                 db: OrmSession = Depends(get_db)):
    _operator_auth(authorization)
    _sweep_expired(db)
    # TTL is enforced here unconditionally (C6 fail-closed): stored deadline OR
    # created_at + current hitl_ttl_s, so a disabled sweep never leaves stale gates.
    _expire_stale(db)
    gates = repos.pending_gates(db)
    out = []
    for g in gates:
        out.append({"gate_id": g.gate_id, "session_id": g.session_id,
                    "application_id": g.application_id,
                    "reasons": g.reasons_json and __import__("json").loads(gate_reasons(g)),
                    "summary": __import__("json").loads(g.summary_json or "{}"),
                    "deadline_ts": g.deadline_ts.isoformat() if g.deadline_ts else None,
                    "status": g.status})
    return {"gates": out}


def gate_reasons(g) -> str:
    return g.reasons_json or "[]"


class VerdictIn(BaseModel):
    approved: bool
    reason: str = ""


@router.post("/hitl/{gate_id}/verdict")
def hitl_verdict(gate_id: str, body: VerdictIn,
                 authorization: str | None = Header(default=None),
                 db: OrmSession = Depends(get_db)):
    _operator_auth(authorization)
    g = repos.get_gate(db, gate_id)
    if g is None:
        raise HTTPException(status_code=404, detail={"error": {"code": "GATE_NOT_FOUND", "message": "Porte introuvable."}})
    if g.status != "pending":
        raise HTTPException(status_code=409, detail={"error": {"code": "GATE_ALREADY_RESOLVED", "message": f"Déjà résolue: {g.status}."}})
    if g.deadline_ts and as_aware(g.deadline_ts) <= utcnow():
        raise HTTPException(status_code=409, detail={"error": {"code": "GATE_EXPIRED", "message": "TTL dépassé."}})
    res = resume_gate(db, gate_id, {"approved": body.approved, "reason": body.reason})
    bus.publish("admin.verdict" if False else "gate.resolved", g.session_id,
                {"gate_id": gate_id, "status": "approved" if body.approved else "rejected",
                 "by": "operator"})
    return {"status": res.get("status"), "paused": res.get("paused")}


def _gate_expired(g, now) -> bool:
    from datetime import timedelta
    ttl = get_settings().hitl_ttl_s
    if g.deadline_ts and as_aware(g.deadline_ts) <= now:
        return True
    return bool(g.created_at and as_aware(g.created_at) + timedelta(seconds=ttl) <= now)


def _expire_stale(db: OrmSession) -> None:
    now = utcnow()
    for g in repos.pending_gates(db):
        if _gate_expired(g, now):
            try:
                expire_gate(db, g.gate_id, force=True)
            except Exception:
                pass


def _sweep_expired(db: OrmSession) -> None:
    """Auto-reject past-TTL pending gates (C6 fail-closed)."""
    _expire_stale(db)
