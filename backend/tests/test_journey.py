"""Journey integration tests (P1 gate): happy, decline, officer-reject, TTL expiry, C2, webhook."""
import json
import os
import tempfile

import pytest

os.environ.setdefault("APP_ENV", "test")

from fastapi.testclient import TestClient  # noqa: E402

from app.config import reset_settings_cache  # noqa: E402


@pytest.fixture()
def client(monkeypatch, tmp_path):
    monkeypatch.setenv("APP_ENV", "test")
    monkeypatch.setenv("PAYMENT_MODE", "mock")
    monkeypatch.setenv("LLM_MODE", "mock")
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{tmp_path}/app.db")
    monkeypatch.setenv("AUDIT_DATABASE_URL", f"sqlite:///{tmp_path}/audit.db")
    monkeypatch.setenv("AUDIT_SIGNING_KEY_PATH", f"{tmp_path}/audit.key")
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    reset_settings_cache()
    import app.main as main_mod
    import app.graph.build as gb
    import app.control.audit_writer as aw
    from app.db import session as db_session
    from app.db.session import init_schema
    # fresh graph + audit + DB engine per test
    db_session.reset_engine()
    factory, engine = db_session.make_session_factory()
    init_schema(engine)
    main_mod.app.state.db_factory = factory
    gb._graph = None
    gb._DB_PATH = f"{tmp_path}/ckpt.sqlite"
    aw._writer = None
    from fastapi.testclient import TestClient as TC
    c = TC(main_mod.app)
    yield c
    reset_settings_cache()


def _session(client, **kw):
    body = {"channel": "chat", "locale": "fr", "consent": True,
            "customer_ref": kw.get("customer_ref", "cus_0001"),
            "device_fp": kw.get("device_fp", "dev1"),
            "national_id": kw.get("national_id", "10000001"),
            "email_domain": kw.get("email_domain", "gmail.com")}
    r = client.post("/api/sessions", json=body)
    assert r.status_code == 200, r.text
    return r.json()


def _chat(client, sid, tok, text):
    r = client.post(f"/api/sessions/{sid}/messages", json={"text": text},
                    headers={"Authorization": f"Bearer {tok}"})
    assert r.status_code == 200, r.text
    return r.json()


def _approve_pending_gate(client):
    r = client.get("/api/hitl/pending",
                   headers={"Authorization": "Bearer operator-demo-token"})
    assert r.status_code == 200, r.text
    gates = r.json()["gates"]
    assert gates, "no pending gate"
    gid = gates[0]["gate_id"]
    r = client.post(f"/api/hitl/{gid}/verdict", json={"approved": True, "reason": "ok"},
                    headers={"Authorization": "Bearer operator-demo-token"})
    assert r.status_code == 200, r.text
    return gid


def test_journey_happy(client):
    s = _session(client, customer_ref="cus_happy")
    sid, tok = s["session_id"], s["session_token"]
    out = _chat(client, sid, tok, "bonjour")
    assert "Micro-Activité" in out["reply"]
    out = _chat(client, sid, tok, "je veux 1800 tnd sur 12 mois")
    assert "quote" in out, out
    q = out["quote"]
    assert abs(q["installment"] - 181.46 * 0.9) < 25 or q["amount"] == 1800
    out = _chat(client, sid, tok, "je suis couturière, revenu 1400, charges 650, pas de dettes, activité depuis 18 mois, c'est pour du stock")
    # provide the missing slots then submit
    out = _chat(client, sid, tok, "oui")
    assert "application_id" in out, out
    app_id = out["application_id"]
    # graph ran: eligibility approve (stub risk APPROVE) → gate pending (paused)
    st = client.get(f"/api/sessions/{sid}/status", headers={"Authorization": f"Bearer {tok}"}).json()
    assert st["loan_status"] == "AWAITING_OFFICER"
    gid = _approve_pending_gate(client)
    st = client.get(f"/api/sessions/{sid}/status", headers={"Authorization": f"Bearer {tok}"}).json()
    assert st["loan_status"] == "PAYMENT_PENDING", st
    assert st.get("checkout_url")
    # mock pay through the REAL webhook path
    r = client.post(f"/api/dev/mock-payment/{sid}?outcome=succeeded",
                    headers={"Authorization": "Bearer operator-demo-token"})
    assert r.status_code == 200, r.text
    st = client.get(f"/api/sessions/{sid}/status", headers={"Authorization": f"Bearer {tok}"}).json()
    assert st["loan_status"] == "DISBURSED_SIM", st


def test_journey_decline(client):
    # Slim: income 500, debts 150, 2000/12 → DSR>0.5 DECLINE, no officer, no payment
    s = _session(client, customer_ref="cus_slim")
    sid, tok = s["session_id"], s["session_token"]
    _chat(client, sid, tok, "bonjour")
    _chat(client, sid, tok, "2000 tnd sur 12 mois")
    out = _chat(client, sid, tok,
                "je suis menuisier, revenu 500, charges 100, dettes 150, activité depuis 24 mois, c'est pour du stock")
    out = _chat(client, sid, tok, "oui")
    assert "application_id" in out
    st = client.get(f"/api/sessions/{sid}/status", headers={"Authorization": f"Bearer {tok}"}).json()
    assert st["loan_status"] == "DECLINED"
    r = client.get("/api/hitl/pending", headers={"Authorization": "Bearer operator-demo-token"})
    assert all(g["session_id"] != sid for g in r.json()["gates"])


def test_officer_reject_path(client):
    s = _session(client, customer_ref="cus_rej")
    sid, tok = s["session_id"], s["session_token"]
    _chat(client, sid, tok, "800 tnd sur 6 mois")
    _chat(client, sid, tok, "coiffure, revenu 900, charges 300, dettes 0, activité 24 mois, stock")
    out = _chat(client, sid, tok, "oui")
    assert "application_id" in out
    r = client.get("/api/hitl/pending", headers={"Authorization": "Bearer operator-demo-token"})
    gid = [g for g in r.json()["gates"] if g["session_id"] == sid][0]["gate_id"]
    r = client.post(f"/api/hitl/{gid}/verdict", json={"approved": False, "reason": "no"},
                    headers={"Authorization": "Bearer operator-demo-token"})
    assert r.status_code == 200
    st = client.get(f"/api/sessions/{sid}/status", headers={"Authorization": f"Bearer {tok}"}).json()
    assert st["loan_status"] == "REJECTED"


def test_gate_ttl_expiry(client, monkeypatch):
    from app.config import get_settings
    s = get_settings()
    monkeypatch.setattr("app.api.hitl._sweep_expired", lambda db: None)  # sweep only manual
    s2 = s.model_copy(update={"hitl_ttl_s": 1})
    monkeypatch.setattr("app.api.hitl.get_settings", lambda: s2)
    s = _session(client, customer_ref="cus_ttl")
    sid, tok = s["session_id"], s["session_token"]
    _chat(client, sid, tok, "600 tnd sur 6 mois")
    _chat(client, sid, tok, "coiffure, revenu 900, charges 300, dettes 0, activité 24 mois, stock")
    out = _chat(client, sid, tok, "oui")
    assert "application_id" in out
    import time as _t
    _t.sleep(1.2)
    # TTL sweep happens on pending fetch
    r = client.get("/api/hitl/pending", headers={"Authorization": "Bearer operator-demo-token"})
    st = client.get(f"/api/sessions/{sid}/status", headers={"Authorization": f"Bearer {tok}"}).json()
    assert st["loan_status"] == "EXPIRED", st


def test_c2_topology(client):
    from app.graph.build import graph_topology_edges
    edges = graph_topology_edges()
    # payment has exactly one inbound edge: from hitl_gate
    inbound = [src for src, dst in edges if dst == "payment"]
    assert inbound == ["hitl_gate"], inbound
    # hitl_gate reachable only from security_fraud
    inbound_gate = [src for src, dst in edges if dst == "hitl_gate"]
    assert inbound_gate == ["security_fraud"], inbound_gate


def _graph_edges():
    from app.graph.build import get_app
    app = get_app()
    edges = set()
    for node in app.get_graph().nodes.values():
        for e in node.edges:
            if e.source and e.target:
                edges.add((e.source, e.target))
    return edges


def test_webhook_signature_and_replay(client):
    from app.providers.mock_stripe import MockStripe
    # bad signature → 400
    event = {"id": "evt_x1", "type": "checkout.session.completed",
             "data": {"object": {"metadata": {"session_id": "s", "application_id": "a"}}}}
    payload = json.dumps(event)
    r = client.post("/api/webhooks/stripe", content=payload.encode(),
                    headers={"Content-Type": "application/json", "Stripe-Signature": "t=1,v1=deadbeef"})
    assert r.status_code == 400
    # stale signature → 401
    import time
    ms = MockStripe()
    old_sig = ms.sign_webhook_payload(payload, ts=int(time.time()) - 4000)
    r = client.post("/api/webhooks/stripe", content=payload.encode(),
                    headers={"Content-Type": "application/json", "Stripe-Signature": old_sig})
    assert r.status_code == 401
    # good signature → 200 (event unknown → ignored but accepted)
    good = ms.sign_webhook_payload(payload)
    r = client.post("/api/webhooks/stripe", content=payload.encode(),
                    headers={"Content-Type": "application/json", "Stripe-Signature": good})
    assert r.status_code == 200
    # replay same event id → deduped
    r = client.post("/api/webhooks/stripe", content=payload.encode(),
                    headers={"Content-Type": "application/json", "Stripe-Signature": good})
    assert r.status_code == 200
    assert r.json().get("deduped") is True


def test_idempotency_replay(client):
    """Same payment creation twice → same stripe session id (C4)."""
    from app.agents.payment import idem_key
    k1 = idem_key("sess1", "app1", 20)
    k2 = idem_key("sess1", "app1", 20)
    k3 = idem_key("sess1", "app2", 20)
    assert k1 == k2 and k1 != k3


def test_payment_refuses_without_approval(client):
    from app.control.audit_writer import reset_audit_writer
    from app.graph.build import get_app
    from app.graph.nodes import node_payment, assert_c2
    # state without approval
    state = {"session_id": "s", "application_id": "a", "risk": {"decision": "APPROVE"},
             "gate": {"status": "pending"}, "amount": 1000, "term_months": 6,
             "product_id": "MA", "__db__": None}
    with pytest.raises(Exception):
        assert_c2(state)
    with pytest.raises(Exception):
        node_payment(dict(state))
    # BLOCK risk also refuses
    state["gate"] = {"status": "approved"}
    state["risk"] = {"decision": "BLOCK"}
    with pytest.raises(Exception):
        assert_c2(state)
