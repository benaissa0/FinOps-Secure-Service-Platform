"""P3 must-pass tests (docs 09 §6): audit tamper, no-audit-no-payment, quarantine
blocks node, admin RBAC, release cannot override."""
import os

import pytest

os.environ.setdefault("APP_ENV", "test")


@pytest.fixture()
def env(tmp_path, monkeypatch):
    monkeypatch.setenv("APP_ENV", "test")
    monkeypatch.setenv("PAYMENT_MODE", "mock")
    monkeypatch.setenv("LLM_MODE", "mock")
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{tmp_path}/app.db")
    monkeypatch.setenv("AUDIT_DATABASE_URL", f"sqlite:///{tmp_path}/audit.db")
    monkeypatch.setenv("AUDIT_SIGNING_KEY_PATH", f"{tmp_path}/audit.key")
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    from app.config import reset_settings_cache
    reset_settings_cache()
    import app.main as main_mod
    import app.graph.build as gb
    import app.control.audit_writer as aw
    from app.db import session as db_session
    from app.db.session import init_schema
    db_session.reset_engine()
    aw._writer = None
    gb._graph = None
    gb._DB_PATH = f"{tmp_path}/ckpt.sqlite"
    factory, engine = db_session.make_session_factory()
    init_schema(engine)
    main_mod.app.state.db_factory = factory
    from fastapi.testclient import TestClient as TC
    yield TC(main_mod.app)
    reset_settings_cache()


def _session(client, **kw):
    body = {"channel": "chat", "locale": "fr", "consent": True,
            "customer_ref": kw.get("customer_ref", "cus_p3"),
            "device_fp": kw.get("device_fp", "devp3"),
            "national_id": kw.get("national_id", "20000001"),
            "email_domain": kw.get("email_domain", "gmail.com")}
    r = client.post("/api/sessions", json=body)
    assert r.status_code == 200, r.text
    return r.json()


def _to_pending_gate(client, sid, tok):
    for text in ["je veux 1500 tnd sur 12 mois",
                 "menuisier, revenu 1200, charges 400, dettes 0, activité depuis 24 mois, stock",
                 "oui"]:
        r = client.post(f"/api/sessions/{sid}/messages", json={"text": text},
                        headers={"Authorization": f"Bearer {tok}"})
        assert r.status_code == 200, r.text
        if "application_id" in r.json():
            break
    else:
        raise AssertionError(f"no submit: {r.json()}")
    r = client.get("/api/hitl/pending",
                   headers={"Authorization": "Bearer operator-demo-token"})
    gates = r.json()["gates"]
    assert gates, "no pending gate"
    return gates[0]["gate_id"]


# ---------- test_audit_tamper_detected ----------

def test_audit_tamper_detected(env):
    OP = {"Authorization": "Bearer operator-demo-token"}
    s = _session(env)
    r = env.get("/api/audit/head", headers=OP)
    assert r.status_code == 200, r.text
    assert r.json()["idx"] >= 1, f"audit head empty: {r.json()}"
    # admin-only verify: operator token must NOT work
    r = env.get("/api/audit/verify", headers=OP)
    assert r.status_code == 403
    r = env.get("/api/audit/verify",
                headers={"Authorization": "Bearer admin-demo-token"})
    assert r.status_code == 200 and r.json()["ok"] is True
    # tamper drill flips a byte in a ledger row
    r = env.post("/api/dev/tamper_audit", headers=OP)
    assert r.status_code == 200 and r.json()["tampered"] is True
    ver = r.json()["verify"]
    assert ver["ok"] is False and ver.get("first_bad_idx", 0) >= 1


# ---------- test_no_audit_no_payment ----------

def test_no_audit_no_payment(env, monkeypatch):
    from app.control.audit_writer import get_audit_writer
    from app.core.errors import PolicyViolation
    from app.graph.nodes import assert_c2
    from app.graph.build import set_current_db
    s = _session(env, customer_ref="cus_na", device_fp="devna")
    sid = s["session_id"]
    db = env.app.state.db_factory()
    try:
        state = {"session_id": sid, "application_id": "a_na",
                 "amount": 1500, "term_months": 12,
                 "risk": {"decision": "APPROVE"}, "gate": {"status": "approved"}}
        assert_c2(state)  # C2 passes; audit down must still refuse payment
        set_current_db(db)
        audit = get_audit_writer()
        audit.set_down(True)
        from app.agents.payment import create_checkout_for_application
        with pytest.raises(PolicyViolation):
            create_checkout_for_application(state)
        audit.set_down(False)
    finally:
        db.close()


# ---------- test_quarantine_blocks_node ----------

def test_quarantine_blocks_node(env):
    from app.control.containment import quarantine_session
    from app.core.errors import PolicyViolation
    from app.graph.nodes import node_ingress
    s = _session(env, customer_ref="cus_q", device_fp="devq")
    sid = s["session_id"]
    db = env.app.state.db_factory()
    try:
        quarantine_session(db, sid, reason="test", severity="MED")
        state = {"session_id": sid, "application_id": "a_q",
                 "loan_status": "INQUIRY", "errors": []}
        from app.graph.build import set_current_db
        set_current_db(db)
        with pytest.raises(PolicyViolation):
            node_ingress(state)
    finally:
        db.close()


# ---------- test_admin_rbac ----------

def test_admin_rbac(env):
    OP = {"Authorization": "Bearer operator-demo-token"}
    ADM = {"Authorization": "Bearer admin-demo-token"}
    # operator token must NOT list incidents / verify / release
    assert env.get("/api/admin/incidents", headers=OP).status_code == 403
    assert env.get("/api/audit/verify", headers=OP).status_code == 403
    # operator must NOT work on admin release either
    r = env.post("/api/admin/incidents/x/release", json={"reason": "r", "otp": "123456"},
                 headers=OP)
    assert r.status_code == 403
    # admin token must NOT work on operator routes (hitl verdict)
    r = env.post("/api/hitl/gx/verdict", json={"approved": True, "reason": "r"}, headers=ADM)
    assert r.status_code == 403
    # admin can list incidents (even empty)
    r = env.get("/api/admin/incidents", headers=ADM)
    assert r.status_code == 200 and "incidents" in r.json()


# ---------- test_release_cannot_override ----------

def test_release_cannot_override(env):
    from app.control.containment import (open_incident, quarantine_session,
                                         release_incident)
    from app.core.errors import PolicyViolation
    from app.db import repos
    s = _session(env, customer_ref="cus_rel", device_fp="devrel")
    sid = s["session_id"]
    db = env.app.state.db_factory()
    try:
        iid = open_incident(db, session_id=sid, detector="D9_injection", severity="MED")
        quarantine_session(db, sid, reason="D9", incident_id=iid, severity="MED")
        # wrong OTP -> refused (APP_ENV=test, mock OTP only valid in dev)
        with pytest.raises(PolicyViolation):
            release_incident(db, iid, otp="123456", reason="oops")
        # empty reason -> refused
        with pytest.raises(PolicyViolation):
            release_incident(db, iid, otp="x", reason="  ")
        # valid release (reason + otp accepted path monkeypatched below)
        # dev env accepts the fixed MOCK_OTP (MFA_MODE=mock)
        import app.config as cfg
        import app.control.containment as cont
        real = cfg.get_settings
        real2 = cont.get_settings
        cfg.get_settings = lambda: real().model_copy(update={"app_env": "dev",
                                                             "mock_otp": "123456"})
        cont.get_settings = cfg.get_settings
        try:
            out = release_incident(db, iid, otp="123456", reason="client legitime")
            assert out["status"] == "RELEASED"
            # but a BLOCK verdict can never be released
            from app.db.models import Session as Sess
            sess_row = db.get(Sess, sid)
            sess_row.loan_status = "BLOCKED"
            db.commit()
            iid2 = open_incident(db, session_id=sid, detector="D10_velocity", severity="MED")
            try:
                release_incident(db, iid2, otp="123456", reason="try override")
                raise AssertionError("release overrode BLOCK")
            except PolicyViolation:
                pass
        finally:
            cont.get_settings = real2
            cfg.get_settings = real
    finally:
        db.close()


# ---------- permissions matrix smoke ----------

def test_permissions_matrix():
    from app.control.permissions import AgentContext
    ctx = AgentContext("advisor")
    assert ctx.can_write("messages") and ctx.can_read("products")
    with pytest.raises(PermissionError):
        ctx.write("payments")
    pay = AgentContext("payment_agent")
    with pytest.raises(PermissionError):
        pay.tool("drop_table")
    assert pay.tool("create_checkout")
