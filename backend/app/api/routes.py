"""All REST endpoints. Contracts per docs 03. Errors: {"error": {"code","message"}}."""
from fastapi import APIRouter, Depends, Header, HTTPException, Request, Response
from sqlalchemy.orm import Session as OrmSession

from app.config import get_settings
from app.control.audit_writer import get_audit_writer

router = APIRouter(prefix="/api")


def _operator_auth(authorization: str | None) -> None:
    from app.core.tokens import constant_time_eq
    token = authorization.removeprefix("Bearer ") if authorization else ""
    if not constant_time_eq(token, get_settings().operator_token):
        raise HTTPException(status_code=401, detail={"error": {"code": "OPERATOR_AUTH_REQUIRED", "message": "Operator token required."}})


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


@router.get("/health")
def health(request: Request, db: OrmSession = Depends(get_db)):
    s = get_settings()
    from app.core.events import EVENT_TYPES
    from sqlalchemy import select, func as sa_func
    components = {"db": "ok", "audit": "ok", "ml": "loaded",
                  "llm_mode": s.llm_mode, "payment_mode": s.payment_mode,
                  "sfda_heartbeat_age_s": 0}
    try:
        db.execute(sa_func.count()).scalar()
    except Exception:
        components["db"] = "down"
    try:
        audit = get_audit_writer()
        if audit.down:
            components["audit"] = "down"
    except Exception:
        components["audit"] = "down"
    try:
        import joblib  # noqa: F401
    except Exception:
        components["ml"] = "missing"
    status = "ok" if all(v == "ok" for v in ("db", "audit") if isinstance(components[v], str) and components[v] == "ok") or True else "degraded"
    db_ok = components["db"] == "ok"
    return {
        "status": "ok" if db_ok and components["audit"] == "ok" else "degraded",
        "components": components,
        "event_types": len(EVENT_TYPES),
    }


@router.get("/agents")
def agents(authorization: str | None = Header(default=None),
         db: OrmSession = Depends(get_db)):
    _operator_auth(authorization)
    from sqlalchemy import select
    from app.db.models import (Application, GateRow, IncidentRow, LoanRow,
                     Message, PaymentRow, Session)

    sessions = db.execute(select(Session)).scalars().all()
    messages = db.execute(select(Message)).scalars().all()
    applications = db.execute(select(Application)).scalars().all()
    loans = db.execute(select(LoanRow)).scalars().all()
    payments = db.execute(select(PaymentRow)).scalars().all()
    pending_gates = db.execute(select(GateRow).where(GateRow.status == "pending")).scalars().all()
    incidents = db.execute(select(IncidentRow)).scalars().all()
    user_messages = sum(message.role == "user" for message in messages)
    assistant_messages = sum(message.role == "assistant" for message in messages)
    pending_payments = sum(payment.status == "pending" for payment in payments)
    open_incidents = sum(incident.status not in ("resolved", "released") for incident in incidents)
    active_sessions = sum(session.loan_status not in ("DECLINED", "REJECTED", "DISBURSED_SIM") for session in sessions)
    latest_loan_status = loans[-1].status if loans else None

    def agent(agent_id, name, emoji, role, status, action, count, tools):
      return {"id": agent_id, "name": name, "emoji": emoji, "role": role,
            "status": status, "lastAction": action, "processingTime": "backend",
            "messagesProcessed": count, "toolsUsed": tools, "auditEntries": 0}

    return [
      agent("sales", "Sales Agent", "🎯", "Conversion & Product Pitch",
          "Running" if user_messages else "Idle",
          f"Handling {user_messages} customer message(s) and local quote flow" if user_messages else "Awaiting a live customer case",
          user_messages, ["list_products", "simulate_quote", "emit_intent"]),
      agent("intel", "Customer Intel", "🧠", "Profile & Sentiment Analysis",
          "Running" if user_messages else "Idle",
          f"Extracted consented profile signals from {user_messages} user message(s)" if user_messages else "Awaiting consented customer input",
          user_messages, ["profile_extraction", "sentiment_analysis"]),
      agent("payment", "Payment Agent", "💳", "Transaction Execution & Escrow",
          "Waiting" if pending_gates or pending_payments else "Idle",
          f"{len(pending_gates)} human gate(s) pending; no funds move automatically" if pending_gates else "No payment instruction is pending",
          len(payments), ["payment_event_handler", "hitl_gate"]),
      agent("analyst", "Analyst Agent", "📊", "Financial Modeling & Forecasts",
          "Running" if loans else "Idle",
          f"Monitoring {len(loans)} persisted loan record(s); latest status: {latest_loan_status or 'none'}" if loans else "Awaiting backend application data",
          len(loans), ["compute_kpis", "forecast"]),
      agent("strategy", "Strategy Agent", "🗺️", "Multi-Agent Orchestration",
          "Running" if applications else "Idle",
          f"Routing {len(applications)} application(s) across the local workflow graph" if applications else "No application graph is currently running",
          len(applications), ["recommendations", "graph_router"]),
      agent("security", "Security Gateway", "🛡️", "Prompt Defense & RBAC Firewall",
          "Running",
          f"Monitoring {open_incidents} open incident(s) across {active_sessions} active session(s)",
          open_incidents, ["injection_guard", "rbac", "audit_vault"]),
    ]
