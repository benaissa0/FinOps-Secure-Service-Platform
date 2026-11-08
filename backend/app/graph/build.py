"""Graph builder + runner (docs 02 §3). Exposes start_application, resume_gate, resume_payment."""
import json
import os
import tempfile

from app.config import get_settings
from app.db import repos
from app.core.clock import as_aware, clock, utcnow
from app.core.events import bus
from app.graph import nodes as N

_CHECKPOINT_DIR = os.path.join(get_settings().data_dir, "checkpoints")
os.makedirs(_CHECKPOINT_DIR, exist_ok=True)
_DB_PATH = os.path.join(_CHECKPOINT_DIR, "graph_ckpt.sqlite")


def _state_schema(state: dict) -> dict:
    return state


def build_graph():
    from langgraph.graph import END, StateGraph
    from typing_extensions import TypedDict

    class GS(TypedDict, total=False):
        session_id: str
        application_id: str
        channel: str
        locale: str
        profile: dict
        product_id: str
        amount: int
        term_months: int
        eligibility: dict
        risk: dict
        gate: dict
        payment: dict
        loan_status: str
        errors: list[str]

    g = StateGraph(GS)
    g.add_node("ingress", N.node_ingress)
    g.add_node("intelligence", N.node_intelligence)
    g.add_node("eligibility", N.node_eligibility)
    g.add_node("security_fraud", N.node_security_fraud)
    g.add_node("hitl_gate", N.node_hitl_gate)
    g.add_node("payment", N.node_payment)
    g.add_node("await_payment", N.node_await_payment)
    g.add_node("disburse_sim", N.node_disburse_sim)
    g.add_node("analyst", N.node_analyst)
    g.add_node("strategy", N.node_strategy)
    g.add_node("decline_end", N.node_decline_end)
    g.add_node("blocked_end", N.node_blocked_end)
    g.add_node("rejected_end", N.node_rejected_end)

    g.set_entry_point("ingress")
    g.add_edge("ingress", "intelligence")
    g.add_edge("intelligence", "eligibility")
    g.add_conditional_edges("eligibility", N.route_after_eligibility,
                            {"decline_end": "decline_end", "security_fraud": "security_fraud"})
    g.add_conditional_edges("security_fraud", N.route_after_fraud,
                            {"blocked_end": "blocked_end", "hitl_gate": "hitl_gate"})
    g.add_conditional_edges("hitl_gate", N.route_after_gate,
                            {"payment": "payment", "rejected_end": "rejected_end"})
    g.add_edge("payment", "await_payment")
    g.add_conditional_edges("await_payment", N.route_after_await,
                            {"disburse_sim": "disburse_sim", "rejected_end": "rejected_end"})
    g.add_edge("disburse_sim", "analyst")
    g.add_edge("analyst", "strategy")
    g.add_edge("strategy", END)
    g.add_edge("decline_end", END)
    g.add_edge("blocked_end", END)
    g.add_edge("rejected_end", END)
    return g


_graph = None
_saver_cm = None
_current_db = None


def current_db():
    return _current_db


def set_current_db(db) -> None:
    global _current_db
    _current_db = db


def get_app():
    global _graph, _saver_cm
    if _graph is None:
        from langgraph.checkpoint.sqlite import SqliteSaver
        _saver_cm = SqliteSaver.from_conn_string(_DB_PATH)
        saver = _saver_cm.__enter__()
        _graph = build_graph().compile(checkpointer=saver)
    return _graph


def _thread_cfg(session_id: str, application_id: str) -> dict:
    return {"configurable": {"thread_id": f"{session_id}:{application_id}"}}


# ---------------- public API (docs 02 §3) ----------------

def start_application(*, db, session_id: str, application_id: str, profile: dict,
                      product_id: str, amount: int, term_months: int) -> dict:
    set_current_db(db)
    app = get_app()
    state = {
        "session_id": session_id, "application_id": application_id,
        "profile": profile, "product_id": product_id,
        "amount": amount, "term_months": term_months,
        "loan_status": "INQUIRY", "errors": [],
    }
    cfg = _thread_cfg(session_id, application_id)
    cfg["recursion_limit"] = get_settings().recursion_limit
    result = app.invoke(state, cfg)
    snap = app.get_state(cfg)
    _sync_db_status(db, session_id, application_id, result, snap)
    return {"status": result.get("loan_status"), "gate": result.get("gate"),
            "payment": result.get("payment"), "eligibility": result.get("eligibility"),
            "risk": result.get("risk"), "paused": bool(snap.next)}


def resume_gate(db, gate_id: str, verdict: dict) -> dict:
    set_current_db(db)
    from langgraph.types import Command
    gate = repos.get_gate(db, gate_id)
    if not gate:
        raise ValueError("GATE_NOT_FOUND")
    if gate.status != "pending":
        raise PermissionError("GATE_ALREADY_RESOLVED")
    approved = bool(verdict.get("approved"))
    status = "approved" if approved else "rejected"
    repos.resolve_gate(db, gate_id, status, reason=verdict.get("reason", ""))
    app = get_app()
    cfg = _thread_cfg(gate.session_id, gate.application_id)
    snap = app.get_state(cfg)
    # refresh gate dict inside state before resume
    current = dict(snap.values or {})
    current["gate"] = {"gate_id": gate_id, "session_id": gate.session_id,
                       "application_id": gate.application_id, "status": status,
                       "reasons": json.loads(gate.reasons_json or "[]"),
                       "summary": json.loads(gate.summary_json or "{}")}
    app.update_state(cfg, current)
    result = app.invoke(Command(resume={"approved": approved, "reason": verdict.get("reason", "")}), cfg)
    snap = app.get_state(cfg)
    _sync_db_status(db, gate.session_id, gate.application_id, result, snap)
    return {"status": result.get("loan_status"), "paused": bool(snap.next),
            "payment": result.get("payment")}


def resume_payment(db, session_id: str, application_id: str, event: dict) -> dict:
    set_current_db(db)
    from langgraph.types import Command
    app = get_app()
    cfg = _thread_cfg(session_id, application_id)
    snap = app.get_state(cfg)
    if not snap.next:
        # already terminal; reconcile only forward
        return {"status": (snap.values or {}).get("loan_status", "?"), "paused": False,
                "ignored": True}
    result = app.invoke(Command(resume=event), cfg)
    snap = app.get_state(cfg)
    _sync_db_status(db, session_id, application_id, result, snap)
    return {"status": result.get("loan_status"), "paused": bool(snap.next),
            "payment": result.get("payment")}


def expire_gate(db, gate_id: str, force: bool = False) -> dict | None:
    """TTL auto-reject (C6). Called by the TTL sweep when deadline passed."""
    set_current_db(db)
    from langgraph.types import Command
    gate = repos.get_gate(db, gate_id)
    if not gate or gate.status != "pending":
        return None
    if not force and gate.deadline_ts and as_aware(gate.deadline_ts) > utcnow():
        return None
    repos.resolve_gate(db, gate_id, "expired", reason="TTL")
    app = get_app()
    cfg = _thread_cfg(gate.session_id, gate.application_id)
    snap = app.get_state(cfg)
    if not snap.next:
        return {"session_id": gate.session_id, "status": "EXPIRED", "parked": False}
    current = dict(snap.values or {})
    current["gate"] = {"gate_id": gate_id, "status": "expired"}
    app.update_state(cfg, current)
    bus.publish("gate.resolved", gate.session_id, {"gate_id": gate_id, "status": "expired"})
    result = app.invoke(Command(resume={"approved": False, "reason": "expired"}), cfg)
    _sync_db_status(db, gate.session_id, gate.application_id, result, app.get_state(cfg))
    return {"session_id": gate.session_id, "status": "EXPIRED", "parked": True}


def graph_topology_edges() -> list[tuple[str, str]]:
    """For test_c2_topology: inspect compiled graph edges."""
    app = get_app()
    g = app.get_graph()
    edges = set()
    for e in g.edges:
        if e.source and e.target:
            edges.add((e.source, e.target))
    return sorted(edges)


def _sync_db_status(db, session_id: str, application_id: str, result: dict, snap) -> None:
    from app.core.state import LOAN_STATUSES
    status = result.get("loan_status")
    sess = repos.get_session(db, session_id)
    if status and sess is not None:
        cur = sess.loan_status
        # forward-only sync: never downgrade DB status; terminals always apply
        if status in LOAN_STATUSES and cur in LOAN_STATUSES:
            if LOAN_STATUSES.index(status) >= LOAN_STATUSES.index(cur):
                repos.set_loan_status(db, session_id, status)
        else:
            repos.set_loan_status(db, session_id, status)
        loan = repos.upsert_loan(db, application_id=application_id, session_id=session_id,
                                 status=status, amount=result.get("amount") or 0,
                                 term_months=result.get("term_months") or 0,
                                 product_id=result.get("product_id") or "MA")
        app_row = repos.get_application(db, application_id)
        if app_row:
            app_row.status = status
            db.commit()
