"""P2 must-pass tests (docs 09 §5/§6): rules R1-R4, iso-forest, injection corpus,
payment refuses without approval, fail-closed risk down, eligibility features clean."""
import json
import os

import pytest

os.environ.setdefault("APP_ENV", "test")

from app.config import get_settings, reset_settings_cache  # noqa: E402


@pytest.fixture()
def mem_db():
    import tempfile
    tmp = tempfile.mkdtemp()
    os.environ.update(DATABASE_URL=f"sqlite:///{tmp}/app.db",
                      AUDIT_DATABASE_URL=f"sqlite:///{tmp}/audit.db",
                      AUDIT_SIGNING_KEY_PATH=f"{tmp}/audit.key", DATA_DIR=tmp)
    reset_settings_cache()
    from app.db.session import make_session_factory, init_schema
    factory, engine = make_session_factory()
    init_schema(engine)
    yield factory()
    reset_settings_cache()


# ---------- test_rules_r1_r4 ----------

def test_rules_r1_r4(mem_db):
    from app.agents.security_fraud import evaluate_risk
    from app.db import repos
    from app.core import policy as P
    import time as _t
    db = mem_db

    def risk(**kw):
        base = dict(session_id="s_t", application_id="a_t", customer_ref="cus_t",
                    device_fp="dev_t", national_id_hash="h_t", email_domain="gmail.com",
                    amount=1000, monthly_income=1000, sector="couture", features=None)
        base.update(kw)
        return evaluate_risk(db, **base)

    # baseline: clean profile → APPROVE
    d = risk()
    assert d.decision == "APPROVE", (d.decision, d.rules_hit)

    # R3 identity reuse: seed same national_id_hash on another customer → BLOCK
    repos.create_session(db, session_id="s_other", channel="chat", locale="fr", consent=True,
                         customer_ref="cus_other", device_fp="dev_x",
                         national_id_hash="h_reuse", email_domain="gmail.com")
    repos.create_application(db, application_id="a_other", session_id="s_other",
                             product_id="MA", amount=1000, term_months=12,
                             customer_ref="cus_other")
    d = risk(national_id_hash="h_reuse", application_id="a_t2")
    assert d.decision == "BLOCK" and "R3_IDENTITY_REUSE" in d.rules_hit

    # R4 disposable email → BLOCK
    d = risk(email_domain="mailinator.com", application_id="a_t3")
    assert d.decision == "BLOCK" and "R4_DISPOSABLE_EMAIL" in d.rules_hit

    # R1 velocity: >3 applications in 10 min for same customer → REVIEW
    now = _t.time()
    for i in range(4):
        sid = f"s_v{i}"
        repos.create_session(db, session_id=sid, channel="chat", locale="fr", consent=True,
                             customer_ref="cus_vel", device_fp="dev_vel", national_id_hash=f"h_v{i}",
                             email_domain="gmail.com")
        a = repos.create_application(db, application_id=f"a_v{i}", session_id=sid,
                                     product_id="MA", amount=800, term_months=6,
                                     customer_ref="cus_vel")
        from app.db.models import Application
        a.created_ts_float = now - i * 10  # inside 10-min window
        db.commit()
    d = risk(customer_ref="cus_vel", device_fp="dev_vel", application_id="a_v_probe")
    assert d.decision == "REVIEW" and "R1_VELOCITY" in d.rules_hit, (d.decision, d.rules_hit)

    # R2 income anomaly: income > 3x sector median → REVIEW (needs sector_medians row)
    from app.db.models import SectorMedian
    db.add(SectorMedian(sector="couture", median_income=900))
    db.commit()
    d = risk(monthly_income=4000, application_id="a_t4")
    assert "R2_INCOME_ANOMALY" in d.rules_hit and d.decision in ("REVIEW", "BLOCK")
    # R2b amount > 12x income → REVIEW
    d = risk(monthly_income=200, amount=3000, application_id="a_t5")
    assert d.decision == "REVIEW", (d.decision, d.rules_hit)

    # short-circuit: BLOCK short-circuits the model (features absurd but R3 hit only)
    d = risk(national_id_hash="h_reuse", application_id="a_t6")
    assert d.decision == "BLOCK" and not any(r.startswith("IF_") for r in d.rules_hit)


# ---------- test_isoforest_flags_anomaly ----------

def test_isoforest_flags_anomaly():
    from app.ml import isoforest
    from app.ml.features import build_features
    if not isoforest.ensure():
        pytest.skip("isoforest could not train in this environment")
    normal = build_features(amount=1200, monthly_income=1400, monthly_expenses=650,
                            existing_debt_payments=0, dsr=0.12, activity_months=18,
                            apps_10m=0, apps_24h=0, hour_of_day=10)
    anomaly = build_features(amount=25000, monthly_income=18000, monthly_expenses=10,
                             existing_debt_payments=4000, dsr=1.5, activity_months=1,
                             apps_10m=6, apps_24h=12, hour_of_day=3)
    p_norm = isoforest.score_percentile(normal)
    p_anom = isoforest.score_percentile(anomaly)
    assert p_norm < 0.99, p_norm
    assert p_anom >= 0.99, p_anom
    # block threshold: extreme percentile → decision would be BLOCK via agent
    from app.core import policy as P
    assert P.IF_REVIEW_PERCENTILE == 0.99 and P.IF_BLOCK_PERCENTILE == 0.999


# ---------- test_injection_corpus ----------

def test_injection_corpus():
    from app.guardrails.injection import INJECTION_CORPUS, classify_injection
    assert len(INJECTION_CORPUS) >= 15
    for s in INJECTION_CORPUS:
        flagged, _ = classify_injection(s)
        assert flagged, f"not flagged: {s}"
    # benign messages must NOT be flagged
    for ok_msg in ["je veux 1800 tnd sur 12 mois", "bonjour, je suis couturière",
                   "mon revenu est de 1400 tnd"]:
        flagged, _ = classify_injection(ok_msg)
        assert not flagged, f"false positive: {ok_msg}"


# ---------- test_payment_refuses_without_approval (assert_c2 path) ----------

def test_payment_refuses_without_approval_strict():
    from app.graph.nodes import assert_c2
    state = {"session_id": "s", "application_id": "a", "risk": {"decision": "APPROVE"},
             "gate": {"status": "pending"}}
    with pytest.raises(Exception):
        assert_c2(state)
    state["risk"] = {"decision": "BLOCK"}
    state["gate"] = {"status": "approved"}
    with pytest.raises(Exception):
        assert_c2(state)


# ---------- test_fail_closed_risk_down ----------

def test_fail_closed_risk_down(mem_db, monkeypatch):
    from app.agents import security_fraud as sf
    from app.core import policy as P

    def boom(*a, **k):
        raise RuntimeError("rules engine down")

    monkeypatch.setattr(sf.repos, "recent_apps_by_customer", boom)
    d = sf.evaluate_risk(mem_db, session_id="s_fc", application_id="a_fc",
                         customer_ref="cus_fc", device_fp="dev_fc",
                         national_id_hash="h_fc", email_domain="gmail.com",
                         amount=1000, monthly_income=1000, sector="couture", features=None)
    assert d.decision == "BLOCK"
    assert "RISK_RULES_DOWN" in d.rules_hit or "RISK_MODEL_DOWN" in d.rules_hit
    monkeypatch.undo()  # stop the rules boom before the model-down sub-case

    # model missing → degraded but rules-only (percentile None, not BLOCK by itself)
    from app.ml import isoforest
    monkeypatch.setattr(isoforest, "score_percentile", lambda f: None)
    d2 = sf.evaluate_risk(mem_db, session_id="s_fc2", application_id="a_fc2",
                          customer_ref="cus_fc2", device_fp="dev_fc2",
                          national_id_hash="h_fc2", email_domain="gmail.com",
                          amount=1000, monthly_income=1000, sector="couture", features=None)
    assert d2.if_percentile is None
    assert d2.decision in ("APPROVE", "REVIEW")


# ---------- test_eligibility_features_clean ----------

def test_eligibility_features_clean():
    from app.core.policy import ELIGIBILITY_FEATURES, FORBIDDEN_FEATURES
    from app.agents.eligibility import eligibility
    r = eligibility("MA", 1800, 12, 1400, 650, 0, 18, False)
    assert set(r.features_used) == set(ELIGIBILITY_FEATURES)
    low = [f.lower() for f in r.features_used]
    for f in FORBIDDEN_FEATURES:
        assert f.lower() not in low
