"""Webhooks + events + dev endpoints (docs 03 §2, 08 §2)."""
import json

from fastapi import APIRouter, Depends, Header, HTTPException, Request, Response
from sqlalchemy.orm import Session as OrmSession

from app.agents.payment import handle_payment_event
from app.config import get_settings
from app.db import repos
from app.core.errors import AuthError
from app.core.tokens import constant_time_eq
from app.providers.stripe_client import get_stripe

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
    if not constant_time_eq(authorization.removeprefix("Bearer ").strip(), s.operator_token):
        raise HTTPException(status_code=403, detail={"error": {"code": "FORBIDDEN", "message": "Opérateur requis."}})


@router.post("/webhooks/stripe")
async def stripe_webhook(request: Request, db: OrmSession = Depends(get_db)):
    payload = (await request.body()).decode("utf-8", errors="replace")
    sig = request.headers.get("Stripe-Signature", "")
    provider = get_stripe()
    s = get_settings()
    try:
        event = provider.verify_webhook(payload, sig, tolerance_s=s.webhook_tolerance_s)
    except ValueError as e:
        code = str(e)
        if "STALE" in code:
            raise HTTPException(status_code=401, detail={"error": {"code": "STALE_SIGNATURE", "message": "Signature périmée."}})
        raise HTTPException(status_code=400, detail={"error": {"code": "BAD_SIGNATURE", "message": "Signature invalide."}})
    result = handle_payment_event(db, event)
    return {"received": True, **result}


@router.get("/events")
def events(since: int = 0, session_id: str | None = None, limit: int = 500,
           authorization: str | None = Header(default=None)):
    _operator_auth(authorization)
    from app.core.events import bus
    items = bus.since(since, session_id=session_id, limit=limit)
    return {"events": [e.model_dump(mode="json") for e, _g in items],
            "next_since": items[-1][1] if items else since}


@router.get("/kpis")
def kpis(authorization: str | None = Header(default=None), db: OrmSession = Depends(get_db)):
    _operator_auth(authorization)
    from app.agents.analyst import compute_kpis
    from app.control.audit_writer import get_audit_writer
    try:
        head = get_audit_writer().head()
    except Exception:
        head = {"idx": 0, "hash": ""}
    return compute_kpis(db, audit_head=head)


@router.get("/payments")
def payments(authorization: str | None = Header(default=None),
             db: OrmSession = Depends(get_db)):
    _operator_auth(authorization)
    from sqlalchemy import select
    from app.db.models import LoanRow, PaymentRow, Session

    rows = db.execute(select(PaymentRow).order_by(PaymentRow.created_at.desc())).scalars().all()
    loans = {row.application_id: row for row in db.execute(select(LoanRow)).scalars().all()}
    sessions = {row.id: row for row in db.execute(select(Session)).scalars().all()}
    return [
        {
            "id": row.application_id,
            "customer": sessions.get(row.session_id).customer_ref if sessions.get(row.session_id) else row.session_id,
            "amount": loans.get(row.application_id).amount if loans.get(row.application_id) else 0,
            "status": row.status.title(),
            "riskScore": 0,
            "reason": "Backend payment record",
            "timestamp": row.created_at.isoformat() if row.created_at else "",
        }
        for row in rows
    ]


@router.get("/forecast")
def forecast(authorization: str | None = Header(default=None), db: OrmSession = Depends(get_db)):
    _operator_auth(authorization)
    from app.agents.analyst import latest_forecast, train_forecast
    out = latest_forecast(db)
    if out is None:
        out = train_forecast(db)
    return out


@router.get("/recommendations")
def recommendations(authorization: str | None = Header(default=None),
                   db: OrmSession = Depends(get_db)):
    _operator_auth(authorization)
    from app.agents.strategy import run_strategy
    items = run_strategy(db)
    return {"items": items}


# ---------------- dev/demo (DEMO_MODE + operator only; 404 otherwise) ----------------

def _demo_guard(request: Request, authorization: str | None) -> None:
    s = get_settings()
    if not (s.demo_mode and str(s.demo_mode).lower() != "false"):
        raise HTTPException(status_code=404, detail="Not found")
    try:
        _operator_auth(authorization)
    except HTTPException:
        raise HTTPException(status_code=404, detail="Not found")


@router.post("/dev/mock-payment/{session_id}")
def dev_mock_payment(session_id: str, outcome: str = "succeeded", request: Request = None,
                     authorization: str | None = Header(default=None),
                     db: OrmSession = Depends(get_db)):
    _demo_guard(request, authorization)
    from sqlalchemy import select
    from app.db.models import PaymentRow
    pay = db.execute(select(PaymentRow).where(PaymentRow.session_id == session_id)
                     .order_by(PaymentRow.id.desc())).scalars().first()
    if pay is None or pay.status != "pending":
        raise HTTPException(status_code=409, detail={"error": {"code": "NO_PENDING_PAYMENT", "message": "Aucun paiement en attente."}})
    provider = get_stripe()
    event = {
        "id": f"evt_dev_{pay.application_id}_{outcome}",
        "type": "checkout.session.completed" if outcome == "succeeded" else "payment_intent.payment_failed",
        "data": {"object": {"metadata": {"session_id": session_id,
                                         "application_id": pay.application_id}}},
    }
    payload = json.dumps(event)
    sig = provider.sign_webhook_payload(payload)
    # go through the REAL verification path (same code as production webhook)
    verified = provider.verify_webhook(payload, sig, tolerance_s=get_settings().webhook_tolerance_s)
    result = handle_payment_event(db, verified)
    return {"outcome": outcome, **result}
