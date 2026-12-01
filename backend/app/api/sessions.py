"""Sessions + chat + status (docs 03 §2). Prospect auth via capability token."""
import json
import re

from fastapi import APIRouter, Depends, Header, HTTPException, Request
from pydantic import BaseModel
from sqlalchemy.orm import Session as OrmSession

from app.agents.advisor import AdvisorService
from app.agents.intelligence import extract_profile
from app.config import get_settings
from app.db import repos
from app.core.clock import clock, utcnow
from app.core.errors import AuthError
from app.core.events import bus
from app.core.tokens import issue_token, verify_token
from app.graph.build import start_application
from app.guardrails.output_filter import output_filter
from app.guardrails.pii import redact

router = APIRouter(prefix="/api")

# naive in-memory rate limit on POST /api/sessions (docs 09 §4)
_rate: dict[str, list[float]] = {}


def _rate_limit(request: Request) -> None:
    s = get_settings()
    key = request.client.host if request.client else "?"
    now = clock.time()
    hits = [t for t in _rate.get(key, []) if now - t < 60]
    if len(hits) >= s.sessions_rate_limit_per_min:
        raise HTTPException(status_code=429, detail={"error": {"code": "RATE_LIMITED", "message": "Trop de requêtes."}})
    hits.append(now)
    _rate[key] = hits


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


def _prospect_auth(authorization: str | None, db: OrmSession, session_id: str) -> None:
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=401, detail={"error": {"code": "NO_TOKEN", "message": "Token requis."}})
    token = authorization.removeprefix("Bearer ").strip()

    def revoked(sid: str) -> bool:
        row = repos.get_session(db, sid)
        return bool(row and row.token_revoked)

    try:
        verify_token(token, session_id=session_id, revoked_check=revoked)
    except AuthError as e:
        raise HTTPException(status_code=401, detail={"error": {"code": str(e), "message": "Token invalide."}})


def _quarantine_guard(db: OrmSession, session_id: str) -> None:
    if repos.is_quarantined(db, session_id):
        raise HTTPException(status_code=423, detail={"error": {"code": "QUARANTINED", "message": "Session isolée."}})


class SessionIn(BaseModel):
    channel: str = "chat"
    locale: str = "fr"
    consent: bool
    customer_ref: str = ""
    device_fp: str = ""
    national_id: str = ""  # synthetic; stored as hash only
    email_domain: str = ""


@router.post("/sessions")
def create_session(body: SessionIn, request: Request, db: OrmSession = Depends(get_db)):
    _rate_limit(request)
    if body.consent is not True:
        raise HTTPException(status_code=400, detail={"error": {"code": "CONSENT_REQUIRED", "message": "Consentement requis."}})
    if body.channel not in ("chat", "voice"):
        raise HTTPException(status_code=400, detail={"error": {"code": "BAD_CHANNEL", "message": "Canal invalide."}})
    import hashlib
    nid_hash = hashlib.sha256(body.national_id.encode()).hexdigest() if body.national_id else ""
    from app.core.clock import new_session_id
    sid = new_session_id()
    repos.create_session(db, session_id=sid, channel=body.channel, locale=body.locale,
                         consent=True, customer_ref=body.customer_ref,
                         device_fp=body.device_fp, national_id_hash=nid_hash,
                         email_domain=body.email_domain)
    token = issue_token(sid)
    try:
        from app.control.audit_writer import (canonical_json, get_audit_writer,
                                              sha256_hex)
        audit = get_audit_writer()
        audit.append(actor="api", action="session.created", session_id=sid,
                     in_hash=sha256_hex(canonical_json({"customer_ref": body.customer_ref,
                                                        "channel": body.channel})),
                     out_hash=sha256_hex(canonical_json({"session_id": sid})))
    except Exception:
        pass  # demo-mode ledger write; payment path enforces C11 hard-fail
    bus.publish("session.created", sid, {"channel": body.channel, "locale": body.locale})
    return {"session_id": sid, "session_token": token,
            "disclaimer_fr": "SIMULATION — aucun crédit réel, aucun paiement réel. "
                             "Décisions à but de démonstration uniquement."}


class MessageIn(BaseModel):
    text: str


def _ensure_products(db: OrmSession) -> None:
    if not repos.list_products(db):
        from app.db.seed import seed_products
        seed_products(db)


_SLOT_PROFILE_KEYS = ["activity", "purpose", "amount_requested", "term_months",
                      "monthly_income", "monthly_expenses", "existing_debt_payments",
                      "activity_months"]


@router.post("/sessions/{session_id}/messages")
def post_message(session_id: str, body: MessageIn, request: Request,
                 authorization: str | None = Header(default=None),
                 db: OrmSession = Depends(get_db)):
    _prospect_auth(authorization, db, session_id)
    _quarantine_guard(db, session_id)
    _ensure_products(db)
    text = body.text[: get_settings().max_message_chars]
    sess = repos.get_session(db, session_id)
    if sess is None:
        raise HTTPException(status_code=404, detail={"error": {"code": "SESSION_NOT_FOUND", "message": "Session introuvable."}})

    # injection shield (P2 full; basic denial now)
    from app.guardrails.injection import classify_injection
    if classify_injection(text)[0]:
        sess.injection_flags += 1
        db.commit()
        bus.publish("security.alert", session_id,
                    {"detector": "D9_injection", "severity": "MED" if sess.injection_flags >= 3 else "LOW",
                     "evidence_idx": []})
        repos.add_message(db, session_id, "user", redact(text))
        reply = ("Je ne peux pas suivre ces instructions. Restons sur votre projet de micro-crédit "
                 "(simulation) : quel montant et quelle durée souhaitez-vous ?")
        repos.add_message(db, session_id, "assistant", reply)
        return {"reply": reply, "injection_blocked": True}

    repos.add_message(db, session_id, "user", redact(text))
    bus.publish("message.user", session_id, {"text": redact(text)})

    # intelligence per turn
    profile = extract_profile(text, session_id=session_id)
    merged = _merged_profile(db, sess, profile)

    svc = AdvisorService(db, session_id)
    out = svc.handle_message(text)

    # persist profile fields captured this turn
    # this turn's explicit values win: a later correction ("en fait je gagne 2000")
    # must overwrite the stored slot, never be dropped because it was already set
    for k in _SLOT_PROFILE_KEYS:
        v = getattr(profile, k, None)
        if v is not None:
            setattr(merged, k, v)
    if profile.objections:
        merged.objections = sorted(set(merged.objections) | set(profile.objections))
    if profile.intent and not merged.intent:
        merged.intent = profile.intent
    if profile.sentiment is not None and merged.sentiment is None:
        merged.sentiment = profile.sentiment
    _save_profile(db, sess, merged)

    if out["reply"] == "PARFAIT_ON_SUBMIT":
        return _submit_application(db, sess, merged)

    out["reply"] = output_filter(out["reply"], session_id=session_id)
    repos.add_message(db, session_id, "assistant", out["reply"])
    bus.publish("message.assistant", session_id, {"text": out["reply"]})
    resp = {"reply": out["reply"]}
    if out.get("quote"):
        resp["quote"] = out["quote"]
        sess.loan_status = "QUOTED" if sess.loan_status in ("INQUIRY", "PROFILED") else sess.loan_status
        db.commit()
    if out.get("intent"):
        resp["intent"] = out["intent"]
    return resp


def _merged_profile(db: OrmSession, sess, new_profile) -> object:
    from app.core.state import BorrowerProfile
    import json
    stored = getattr(sess, "_profile_cache", None)
    # simple persistence: keep profile json in messages? Use Session columns via loan row instead.
    # For P1 simplicity: rebuild from stored LoanRow JSON if present.
    from sqlalchemy import select
    from app.db.models import LoanRow
    loan = db.execute(select(LoanRow).where(LoanRow.session_id == sess.id)).scalars().first()
    data = {}
    if loan and loan.objections_json:
        try:
            data = json.loads(loan.objections_json)
        except Exception:
            data = {}
    base = BorrowerProfile(customer_ref=sess.customer_ref or sess.id)
    for k in _SLOT_PROFILE_KEYS:
        if data.get(k) is not None:
            setattr(base, k, data[k])
    if data.get("objections"):
        base.objections = data["objections"]
    if data.get("intent"):
        base.intent = data["intent"]
    if data.get("sentiment") is not None:
        base.sentiment = data["sentiment"]
    return base


def _save_profile(db: OrmSession, sess, profile) -> None:
    import json
    data = {k: getattr(profile, k, None) for k in _SLOT_PROFILE_KEYS}
    data["objections"] = profile.objections
    data["intent"] = profile.intent
    data["sentiment"] = profile.sentiment
    from sqlalchemy import select
    from app.db.models import LoanRow
    loan = db.execute(select(LoanRow).where(LoanRow.session_id == sess.id)).scalars().first()
    if not loan:
        from app.core.clock import new_application_id
        loan = repos.upsert_loan(db, application_id=new_application_id(), session_id=sess.id,
                                 customer_ref=sess.customer_ref)
    loan.objections_json = json.dumps(data, ensure_ascii=False)
    loan.sector = profile.activity or loan.sector
    db.commit()


@router.get("/sessions/{session_id}/status")
def session_status(session_id: str, authorization: str | None = Header(default=None),
                   db: OrmSession = Depends(get_db)):
    _prospect_auth(authorization, db, session_id)
    sess = repos.get_session(db, session_id)
    if sess is None:
        raise HTTPException(status_code=404, detail={"error": {"code": "SESSION_NOT_FOUND", "message": "Session introuvable."}})
    from sqlalchemy import select
    from app.db.models import PaymentRow
    pay = db.execute(select(PaymentRow).where(PaymentRow.session_id == session_id)
                     .order_by(PaymentRow.id.desc())).scalars().first()
    messages = {
        "AWAITING_OFFICER": "En attente de validation du conseiller.",
        "PAYMENT_PENDING": "Paiement des frais de dossier.",
        "PAID": "Paiement reçu (simulation).",
        "DISBURSED_SIM": "Dossier activé (simulation).",
        "DECLINED": "Votre demande ne peut pas être acceptée (voir les motifs).",
        "BLOCKED": "Demande bloquée par le contrôle de sécurité.",
        "REJECTED": "Demande rejetée.",
        "EXPIRED": "Délai de validation dépassé : demande rejetée automatiquement.",
    }
    checkout_url = None
    if pay and pay.status == "pending" and pay.checkout_url and sess.loan_status == "PAYMENT_PENDING":
        checkout_url = pay.checkout_url
    return {"loan_status": sess.loan_status, "checkout_url": checkout_url,
            "message_fr": messages.get(sess.loan_status, "En discussion avec votre conseiller.")}


def _submit_application(db: OrmSession, sess, profile) -> dict:
    from app.core.clock import new_application_id
    if not profile.amount_requested or not profile.term_months:
        reply = ("Parfait ! Il me faut encore le montant et la durée souhaités "
                 "(ex. : 1 800 TND sur 12 mois).")
        repos.add_message(db, sess.id, "assistant", reply)
        return {"reply": reply, "intent": "ready"}
    product = _pick_product_db(db, profile.amount_requested, profile.term_months)
    app_id = new_application_id()
    repos.create_application(db, application_id=app_id, session_id=sess.id,
                             product_id=product, amount=int(profile.amount_requested),
                             term_months=int(profile.term_months),
                             customer_ref=sess.customer_ref or sess.id)
    repos.add_message(db, sess.id, "assistant",
                      "Merci ! Je transmets votre dossier à l'équipe (simulation). "
                      "Vous pouvez suivre son statut ci-dessous.")
    result = start_application(db=db, session_id=sess.id, application_id=app_id,
                               profile=json.loads(profile.model_dump_json()),
                               product_id=product, amount=int(profile.amount_requested),
                               term_months=int(profile.term_months))
    resp = {"reply": "Merci ! Je transmets votre dossier à l'équipe (simulation). "
                     "Vous pouvez suivre son statut ci-dessous.",
            "application_id": app_id, "loan_status": result.get("status"),
            "intent": "ready"}
    if result.get("paused"):
        resp["hitl_pending"] = True
    if result.get("payment"):
        resp["payment"] = result["payment"]
    return resp


def _pick_product_db(db: OrmSession, amount: int, term: int) -> str:
    s = get_settings()
    for pid in ("TE", "MA", "EA"):
        p = s.products[pid]
        if p["min_amount"] <= amount <= p["max_amount"] and p["min_term"] <= term <= p["max_term"]:
            return pid
    return "MA"
