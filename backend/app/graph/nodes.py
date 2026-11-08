"""Application graph (docs 02 §3). Deterministic routing; C2 by topology + runtime assert.

Nodes: ingress → intelligence → eligibility → security_fraud → hitl_gate → payment
       → await_payment → disburse_sim → analyst → strategy → END
Side: decline_end, blocked_end, rejected_end, error_router.
"""
import json
from typing import Any

from app.agents.eligibility import eligibility as run_eligibility
from app.agents.eligibility import compute_quote
from app.agents.security_fraud import evaluate_risk as run_security_fraud
from app.config import get_settings
from app.db import repos
from app.core.clock import clock, utcnow
from app.core.errors import OutOfRange, PolicyViolation
from app.core.events import bus
from app.core.state import (LOAN_STATUSES, BorrowerProfile, CaseState, EligibilityResult,
                            GateRequest, PaymentRecord, RiskDecision, transition)

# Loan status machine steps used by nodes
STEP_AFTER = {
    "ingress": "INQUIRY", "intelligence": "PROFILED", "eligibility": "QUOTED",
}


def _emit(state: dict, type_: str, payload: dict) -> None:
    bus.publish(type_, state.get("session_id"), payload)


def _advance_status(state: dict, new_status: str) -> None:
    """Forward-only along the canonical chain (docs 02 §4). Backwards = invalid.

    Forward jumps (e.g. RISK_CLEARED→APPROVED on resume re-entry) are allowed:
    LangGraph re-executes the node from its last committed checkpoint, so the
    intermediate statuses set inside an interrupted node are never committed.
    """
    old = state.get("loan_status", "INQUIRY")
    if old == new_status:
        return
    if new_status in ("DECLINED", "BLOCKED", "REJECTED", "EXPIRED", "QUARANTINED", "ABANDONED"):
        transition(_pre_terminal(old), new_status)
        state["loan_status"] = new_status
        return
    chain = LOAN_STATUSES
    if new_status in chain and old in chain:
        if chain.index(new_status) < chain.index(old):
            raise ValueError(f"INVALID_STATUS_TRANSITION:{old}->{new_status}")
        state["loan_status"] = new_status
        return
    transition(old, new_status)  # raises on truly invalid
    state["loan_status"] = new_status


def _pre_terminal(old: str) -> str:
    return old


# ---------------- nodes ----------------

def node_ingress(state: dict) -> dict:
    # C13: quarantined sessions can never (re)enter the graph
    from app.graph.build import current_db
    db = current_db()
    if db is not None and repos.is_quarantined(db, state["session_id"]):
        raise PolicyViolation("SESSION_QUARANTINED")
    _emit(state, "application.submitted", {"session_id": state["session_id"]})
    _advance_status(state, "INQUIRY")
    return {"loan_status": state["loan_status"]}


def node_intelligence(state: dict) -> dict:
    profile = state.get("profile") or {}
    if not profile.get("activity"):
        profile.setdefault("degraded", True)
    _emit(state, "profile.updated", {"activity": profile.get("activity"),
                                     "purpose": profile.get("purpose")})
    _advance_status(state, "PROFILED")
    return {"profile": profile, "loan_status": state["loan_status"]}


def node_eligibility(state: dict) -> dict:
    profile = state.get("profile") or {}
    s = get_settings()
    result = run_eligibility(
        state["product_id"], state["amount"], state["term_months"],
        profile.get("monthly_income"), profile.get("monthly_expenses"),
        profile.get("existing_debt_payments"), profile.get("activity_months"),
        bool(profile.get("repeat_borrower")),
    )
    _emit(state, "eligibility.completed",
          {"decision": result.decision, "dsr": result.dsr,
           "reason_codes": result.reason_codes, "reasons_fr": result.reasons_fr})
    _advance_status(state, "ELIGIBILITY_DONE")
    return {"eligibility": result.model_dump(mode="json"), "loan_status": state["loan_status"]}


def node_security_fraud(state: dict) -> dict:
    """Security & Fraud agent (docs 04 §3): rules R1-R4 + Isolation Forest, fail-closed."""
    from app.graph.build import current_db
    from app.ml.features import feature_vector
    db = current_db()
    sess = repos.get_session(db, state["session_id"])
    profile = state.get("profile") or {}
    sector = profile.get("activity") or ""
    apps_10m, apps_24h = _velocity_counts(db, state["session_id"])
    feats = feature_vector(state, apps_10m=apps_10m, apps_24h=apps_24h)
    decision = run_security_fraud(
        db, session_id=state["session_id"], application_id=state["application_id"],
        customer_ref=(sess.customer_ref if sess else "") or state["session_id"],
        device_fp=(sess.device_fp if sess else "") or "",
        national_id_hash=(sess.national_id_hash if sess else "") or "",
        email_domain=(sess.email_domain if sess else "") or None,
        amount=int(state.get("amount") or 0),
        monthly_income=profile.get("monthly_income"),
        sector=sector, features=feats,
    )
    # surface fraud signals as security.alerts (containment creates incidents;
    # MED quarantines, HIGH also revokes/voids). Rules only; IF review included.
    if decision.decision in ("REVIEW", "BLOCK"):
        for hit in decision.rules_hit:
            severity = "HIGH" if decision.decision == "BLOCK" else "MED"
            bus.publish("security.alert", state["session_id"],
                        {"detector": hit, "severity": severity,
                         "evidence_idx": [], "application_id": state["application_id"]})
    _advance_status(state, "RISK_CLEARED")
    return {"risk": decision.model_dump(mode="json"), "loan_status": state["loan_status"]}


def _velocity_counts(db, session_id: str) -> tuple[int, int]:
    import time as _t
    now = _t.time()
    from sqlalchemy import select
    from app.db.models import Application
    rows = db.execute(select(Application).where(Application.session_id == session_id)).scalars().all()
    n10 = sum(1 for a in rows if now - a.created_ts_float <= 600)
    n24 = sum(1 for a in rows if now - a.created_ts_float <= 86400)
    return n10, n24


def node_hitl_gate(state: dict) -> dict:
    """interrupt(): creates a GateRequest, parks until resume_gate or TTL expiry."""
    from langgraph.types import interrupt

    from app.graph.build import current_db
    app_id = state.get("application_id")
    gate = state.get("gate") or {}
    db = current_db()

    if gate.get("status") in ("approved", "rejected", "expired"):
        # resumed: re-read gate from DB (written by resume_gate). The pre-interrupt
        # AWAITING_OFFICER was never committed, so walk forward first (02 §4 chain).
        _emit(state, "gate.resolved", {"gate_id": gate["gate_id"], "status": gate["status"]})
        _advance_status(state, "AWAITING_OFFICER")
        if gate["status"] == "approved":
            _advance_status(state, "APPROVED")
            return {"gate": gate, "loan_status": state["loan_status"]}
        _advance_status(state, "REJECTED" if gate["status"] == "rejected" else "EXPIRED")
        return {"gate": gate, "loan_status": state["loan_status"], "__goto__": "rejected_end"}

    if gate.get("status") in (None, "", "pending"):
        # first execution (no gate yet, or parked pre-creation): create DB row,
        # publish, set AWAITING_OFFICER, park. On LangGraph interrupt() the node's
        # return value is NOT committed, so the DB row + loan_status are written
        # directly here to keep /status and /hitl/pending correct while parked.
        import json as _json
        from app.core.clock import new_gate_id
        from app.core.state import GateRequest
        s = get_settings()
        deadline = utcnow() + __import__("datetime").timedelta(seconds=s.hitl_ttl_s)
        gate_id = gate.get("gate_id") or new_gate_id()
        el = state.get("eligibility") or {}
        reasons = el.get("reasons_fr") or []
        summary = {"amount": state.get("amount"), "term_months": state.get("term_months"),
                   "product_id": state.get("product_id"), "dsr": el.get("dsr"),
                   "risk": (state.get("risk") or {}).get("decision")}
        repos.create_gate(db, gate_id=gate_id, session_id=state["session_id"],
                          application_id=app_id, reasons=reasons, summary=summary,
                          deadline_ts=deadline)
        g = GateRequest(gate_id=gate_id, session_id=state["session_id"],
                        application_id=app_id, reasons=reasons, summary=summary,
                        deadline_ts=deadline, status="pending")
        _emit(state, "gate.requested", g.model_dump(mode="json"))
        _advance_status(state, "AWAITING_OFFICER")
        repos.set_loan_status(db, state["session_id"], "AWAITING_OFFICER")
        new_state = {"gate": g.model_dump(mode="json"), "loan_status": state["loan_status"]}
        state.update(new_state)
        verdict = interrupt({"question": "officer_approval", "gate_id": gate_id})
    else:
        verdict = interrupt({"question": "officer_approval", "gate_id": gate.get("gate_id")})

    # verdict dict: {"approved": bool, "reason": str} — set by resume via Command(resume=...)
    approved = bool(verdict.get("approved")) if isinstance(verdict, dict) else False
    gate = dict(gate)
    gate["status"] = "approved" if approved else "rejected"
    _emit(state, "gate.resolved", {"gate_id": gate.get("gate_id"), "status": gate["status"]})
    _advance_status(state, "AWAITING_OFFICER")
    if approved:
        _advance_status(state, "APPROVED")
        return {"gate": gate, "loan_status": state["loan_status"]}
    _advance_status(state, "REJECTED")
    return {"gate": gate, "loan_status": state["loan_status"], "__goto__": "rejected_end"}


def assert_c2(state: dict) -> None:
    """Runtime assert (C2): payment requires officer approval and risk != BLOCK."""
    risk = state.get("risk") or {}
    gate = state.get("gate") or {}
    if (risk.get("decision") == "BLOCK") or (gate.get("status") != "approved"):
        raise PolicyViolation("C2: payment attempted without approval or with BLOCK")


def node_payment(state: dict) -> dict:
    assert_c2(state)  # fail-closed runtime assert
    from app.agents.payment import create_checkout_for_application
    _advance_status(state, "PAYMENT_PENDING")
    payment = create_checkout_for_application(state)
    _advance_status(state, "PAYMENT_PENDING")
    return {"payment": payment, "loan_status": state["loan_status"]}


def node_await_payment(state: dict) -> dict:
    """interrupt(): resumed by webhook via resume_payment. On failure, retry
    INTERNALLY (new checkout + a second sequential interrupt) so that `payment`
    keeps exactly one inbound edge (hitl_gate) — C2 topology invariant."""
    from langgraph.types import interrupt
    from app.agents.payment import create_checkout_for_application

    payment = dict(state.get("payment") or {})
    while True:
        event = interrupt({"question": "payment_outcome"})
        status = event.get("status") if isinstance(event, dict) else None
        payment["last_event_id"] = event.get("event_id") if isinstance(event, dict) else None
        if status == "succeeded":
            payment["status"] = "succeeded"  # forward-only
            return {"payment": payment}
        attempts = payment.get("attempts", 0) + 1
        payment["attempts"] = attempts
        payment["status"] = "failed"
        _emit(state, "payment.failed", {"application_id": state.get("application_id"),
                                        "attempts": attempts})
        if attempts > get_settings().max_payment_retries:
            _advance_status(state, "REJECTED")
            return {"payment": payment, "loan_status": "REJECTED", "__goto__": "rejected_end"}
        # retry: new checkout session, wait again (same node, next interrupt index)
        _advance_status(state, "PAYMENT_PENDING")
        payment = create_checkout_for_application({**state, "payment": payment})
        payment = dict(payment)


def node_disburse_sim(state: dict) -> dict:
    _advance_status(state, "PAID")
    _advance_status(state, "DISBURSED_SIM")
    _emit(state, "loan.disbursed_sim", {"application_id": state.get("application_id"),
                                        "amount": state.get("amount"),
                                        "product_id": state.get("product_id")})
    # persist quote economics on the loan row so KPIs see live disbursements too
    from datetime import timedelta
    from app.graph.build import current_db
    db = current_db()
    if db is not None:
        now = utcnow()
        try:
            q = compute_quote(state.get("product_id") or "MA",
                              int(state.get("amount") or 0),
                              int(state.get("term_months") or 0))
            fee, proj = q.fee, float(q.total_cost - q.amount)
        except OutOfRange:
            fee, proj = 0, 0.0
        repos.upsert_loan(db, application_id=state["application_id"],
                          session_id=state["session_id"],
                          status="DISBURSED_SIM", amount=int(state.get("amount") or 0),
                          term_months=int(state.get("term_months") or 0),
                          product_id=state.get("product_id") or "MA",
                          fee_tnd=int(fee), projected_interest=proj,
                          paid_at=now - timedelta(seconds=1), disbursed_at=now)
    return {"loan_status": "DISBURSED_SIM"}


def node_analyst(state: dict) -> dict:
    from app.agents.analyst import on_disbursed
    on_disbursed(state)
    return {}


def node_strategy(state: dict) -> dict:
    from app.agents.strategy import run_strategy
    from app.graph.build import current_db
    db = current_db()
    if db is not None:
        run_strategy(db)
    return {}


def node_decline_end(state: dict) -> dict:
    _advance_status(state, "DECLINED")
    return {"loan_status": "DECLINED"}


def node_blocked_end(state: dict) -> dict:
    _advance_status(state, "BLOCKED")
    return {"loan_status": "BLOCKED"}


def node_rejected_end(state: dict) -> dict:
    if state.get("loan_status") not in ("REJECTED", "EXPIRED"):
        _advance_status(state, "REJECTED")
    return {"loan_status": state.get("loan_status")}


def node_error_router(state: dict) -> dict:
    _emit(state, "error.raised", {"node": state.get("__error_node__"), "fatal": True})
    state["errors"] = list(state.get("errors", [])) + ["error_router"]
    return {"errors": state["errors"], "loan_status": "ABANDONED"}


# ---------------- routing (pure functions of CaseState) ----------------

def route_after_eligibility(state: dict) -> str:
    el = state.get("eligibility") or {}
    if el.get("decision") == "DECLINE":
        return "decline_end"
    return "security_fraud"


def route_after_fraud(state: dict) -> str:
    risk = state.get("risk") or {}
    if risk.get("decision") == "BLOCK":
        return "blocked_end"
    return "hitl_gate"


def route_after_gate(state: dict) -> str:
    if state.get("__goto__") == "rejected_end" or state.get("loan_status") in ("REJECTED", "EXPIRED"):
        return "rejected_end"
    return "payment"


def route_after_await(state: dict) -> str:
    goto = state.get("__goto__")
    if goto in ("payment", "rejected_end"):
        return goto
    return "disburse_sim"


def route_after_error(state: dict) -> str:
    return "__end__"
