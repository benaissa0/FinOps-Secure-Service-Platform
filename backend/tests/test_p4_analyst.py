"""P4 tests (docs 09 s6): test_kpis_exact + forecast 24 points lo<yhat<hi.
Uses a fresh SQLite file DB so seeded rows don't pollute hand-computed values.
"""
import pytest
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient

from app.db.session import make_session_factory, init_schema


import os


@pytest.fixture()
def fresh_db():
    for suf in ("", "-wal", "-shm"):
        if os.path.exists(f"./test_p4.db{suf}"):
            os.remove(f"./test_p4.db{suf}")
    SessionLocal, engine = make_session_factory("sqlite:///./test_p4.db")
    init_schema(engine)
    yield SessionLocal
    engine.dispose()


def _mk(db, **kw):
    from app.db.models import LoanRow, Message, PaymentRow, Session
    from datetime import timedelta
    from app.core.clock import utcnow
    t0 = utcnow().replace(minute=0, second=0, microsecond=0)

    def ts(i):
        return t0 - timedelta(hours=50 - i)

    db.add(Session(id="s1", loan_status="DISBURSED_SIM", max_rank=9, consent=True,
                   seeded=False))
    db.add(Message(session_id="s1", role="user", text="bonjour", created_at=ts(1)))
    db.add(Session(id="s2", loan_status="QUOTED", max_rank=2, consent=True, seeded=False))
    db.add(Message(session_id="s2", role="user", text="devis?", created_at=ts(2)))
    db.add(Session(id="s3", loan_status="ABANDONED", max_rank=0, consent=True,
                   seeded=False))
    db.add(LoanRow(application_id="a1", session_id="s1", customer_ref="cus_0001",
                   status="DISBURSED_SIM", amount=1000, term_months=12, product_id="MA",
                   apr=12.0, installment=90.0, fee_tnd=25, projected_interest=120.5,
                   sentiment=0.5, objections_json='["mensualite_trop_haute"]',
                   sector="café", created_at=ts(1), paid_at=ts(1), disbursed_at=ts(1),
                   seeded=False))
    db.add(LoanRow(application_id="a2", session_id="s2", customer_ref="cus_0002",
                   status="PAID", amount=1500, term_months=6, product_id="MA",
                   apr=12.0, installment=262.5, fee_tnd=35, projected_interest=75.0,
                   sentiment=-0.2, objections_json='["mensualite_trop_haute","taux_trop_eleve"]',
                   sector="couture", created_at=ts(2), paid_at=ts(2), seeded=False))
    db.add(PaymentRow(application_id="a1", session_id="s1", status="succeeded",
                      fee_tnd=25, fee_eur_cents=700, idem_key="idem1", created_at=ts(1)))
    db.add(PaymentRow(application_id="a2", session_id="s2", status="failed",
                      fee_tnd=35, fee_eur_cents=800, idem_key="idem2", created_at=ts(2)))
    db.commit()


@pytest.mark.asyncio
async def test_kpis_exact(fresh_db):
    db = fresh_db()
    _mk(db)
    from app.agents.analyst import compute_kpis
    k = compute_kpis(db)
    # interactions: s1,s2 have user messages; s3 does not
    assert k["interactions"] == 2
    # interested: both loans have amount > 0 in distinct sessions
    assert k["interested"] == 2
    # conversion: disbursed (1) / interactions (2)
    assert k["conversion_rate"] == 0.5
    # revenue: fees 25+35=60; projected interest only DISBURSED_SIM: 120.5
    assert k["revenue_simulated_tnd"]["fees"] == 60
    assert k["revenue_simulated_tnd"]["projected_interest"] == 120.5
    assert k["revenue_simulated_tnd"]["total"] == 180.5
    # payments: 1 succeeded, 1 failed
    assert k["payments"] == {"succeeded": 1, "failed": 1, "pending": 0}
    # objections: 1 mensualite + 1 mensualite + 1 taux = 3 total
    assert k["top_objections"][0] == {"name": "mensualite_trop_haute", "count": 2,
                                      "share": round(2 / 3, 4)}
    # funnel: 3 sessions, 2 profiled+, 2 quoted+, 1 eligible+ (DISBURSED), 1 paid, 1 disbursed
    f = k["funnel"]
    assert f == {"sessions": 3, "profiled": 2, "quoted": 2, "eligible": 1,
                 "approved": 1, "paid": 1, "disbursed_sim": 1}
    # security counts incidents; none here
    assert k["security"]["alerts_total"] == 0
    # satisfaction avg (0.5 + -0.2)/2
    assert k["satisfaction"]["avg_sentiment"] == 0.15
    db.close()


@pytest.mark.asyncio
async def test_forecast_24_points(fresh_db):
    db = fresh_db()
    _mk(db)
    from app.agents.analyst import train_forecast
    out = train_forecast(db)
    assert len(out["points"]) == 24
    for p in out["points"]:
        assert p["lo95"] <= p["yhat"] <= p["hi95"]
        assert p["ts"] and p["yhat"] >= 0
    db.close()


@pytest.mark.asyncio
async def test_strategy_insufficient_and_evidence(fresh_db):
    db = fresh_db()
    from app.agents.strategy import run_strategy
    recs = run_strategy(db)  # no sessions -> insufficient
    assert len(recs) == 1 and recs[0]["title_fr"] == "Données insuffisantes"

    # now >= 20 sessions, 9 of them objecting about mensualite (share 9/12 = 0.75 > 0.25)
    from app.db.models import LoanRow, Session
    from datetime import timedelta
    from app.core.clock import utcnow
    t0 = utcnow()
    for i in range(20):
        db.add(Session(id=f"ss{i}", loan_status="QUOTED", max_rank=2, consent=True,
                       seeded=False))
    for i in range(9):
        db.add(LoanRow(application_id=f"aa{i}", session_id=f"ss{i}", customer_ref="cus_0001",
                       status="PAID", amount=1000, term_months=6, product_id="MA",
                       apr=12.0, installment=180.0, fee_tnd=25,
                       objections_json='["mensualite_trop_haute"]',
                       created_at=t0 - timedelta(hours=i + 1), seeded=False))
    for i in range(3):
        db.add(LoanRow(application_id=f"ab{i}", session_id=f"ss{i + 10}", customer_ref="cus_0001",
                       status="PAID", amount=1000, term_months=6, product_id="MA",
                       apr=12.0, installment=180.0, fee_tnd=25,
                       objections_json='["taux_trop_eleve"]',
                       created_at=t0 - timedelta(hours=i + 1), seeded=False))
    db.commit()
    recs = run_strategy(db)
    a1 = [r for r in recs if "mensualité" in r["title_fr"]]
    assert a1, "A1 rec expected"
    ev = a1[0]["evidence"]
    assert ev["share"] > 0.25 and ev["n"] == 12
    # evidence numbers ⊆ rationale text
    assert str(ev["share"]) in a1[0]["rationale_fr"] and str(ev["n"]) in a1[0]["rationale_fr"]
    db.close()
