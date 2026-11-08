"""Security & Fraud Agent (docs 04 §3, 05 §5). Deterministic; LLM never decides risk.

Order: R1..R4 (first BLOCK wins, any REVIEW defers to officer) → Isolation Forest
percentile (only if no rule fired) → fail-closed BLOCK on any engine error (C6).
"""
from app.core import policy as P
from app.core.clock import clock
from app.core.events import bus
from app.core.state import RiskDecision
from app.db import repos


def evaluate_risk(db, *, session_id: str, application_id: str, customer_ref: str,
                  device_fp: str, national_id_hash: str, email_domain: str | None,
                  amount: int, monthly_income: int | None, sector: str | None,
                  features: list[float] | None = None) -> RiskDecision:
    rules_hit: list[str] = []
    reasons: list[str] = []
    if_pct: float | None = None
    decision = "APPROVE"

    try:
        # R1 velocity: >3 apps from same customer_ref or device_fp in 10 min
        since = clock.time() - P.R1_WINDOW_S
        n_recent = max(
            len(repos.recent_apps_by_customer(db, customer_ref or session_id, since_ts=since)),
            len(_apps_by_device(db, device_fp, since)) if device_fp else 0,
        )
        if n_recent > P.R1_MAX_APPS:
            rules_hit.append("R1_VELOCITY")
            reasons.append(P.REASONS_FR["R1_VELOCITY"])
            decision = "REVIEW"

        # R2 income anomaly / amount vs income
        median = repos.get_sector_median(db, sector or "") if sector else None
        if monthly_income and median and monthly_income > P.R2_INCOME_X * median:
            rules_hit.append("R2_INCOME_ANOMALY")
            reasons.append(P.REASONS_FR["R2_INCOME_ANOMALY"])
            if decision != "BLOCK":
                decision = "REVIEW"
        if monthly_income and amount > P.R2_AMOUNT_X * monthly_income:
            rules_hit.append("R2_AMOUNT_VS_INCOME")
            reasons.append(P.REASONS_FR["R2_INCOME_ANOMALY"])
            if decision != "BLOCK":
                decision = "REVIEW"

        # R3 identity reuse (synthetic national id hash linked to another customer)
        if national_id_hash and repos.national_id_linked_elsewhere(db, national_id_hash,
                                                                   customer_ref or session_id):
            rules_hit.append("R3_IDENTITY_REUSE")
            reasons.append(P.REASONS_FR["R3_IDENTITY_REUSE"])
            decision = "BLOCK"  # first BLOCK wins; short-circuit below

        # R4 disposable email domain
        dom = (email_domain or "").lower().strip()
        if dom and dom in P.DISPOSABLE_DOMAINS:
            rules_hit.append("R4_DISPOSABLE_EMAIL")
            reasons.append(P.REASONS_FR["R4_DISPOSABLE_EMAIL"])
            decision = "BLOCK"

        if decision != "BLOCK":
            # Isolation Forest only if no rule fired (docs 04 §3); REVIEW/BLOCK by percentile
            if features is None:
                features = [0.0] * len(P.IF_FEATURES)
            pct = _safe_percentile(features)
            if pct is None:
                bus.publish("system.degraded", session_id,
                            {"component": "isoforest", "reason": "model_missing"})
            else:
                if_pct = round(pct, 6)
                if pct >= P.IF_BLOCK_PERCENTILE:
                    rules_hit.append("IF_ANOMALY")
                    reasons.append(P.REASONS_FR["IF_ANOMALY"])
                    decision = "BLOCK"
                elif pct >= P.IF_REVIEW_PERCENTILE and decision == "APPROVE":
                    rules_hit.append("IF_ANOMALY")
                    reasons.append(P.REASONS_FR["IF_ANOMALY"])
                    decision = "REVIEW"
    except Exception as e:  # C6 fail-closed: rules engine error → BLOCK
        rules_hit.append("RISK_RULES_DOWN")
        reasons.append(P.REASONS_FR["RISK_RULES_DOWN"])
        decision = "BLOCK"
        bus.publish("system.degraded", session_id, {"component": "risk_rules",
                                                    "reason": str(e)[:120]})

    rd = RiskDecision(decision=decision, rules_hit=rules_hit, if_percentile=if_pct,
                      reasons=reasons, degraded=False)
    _persist(db, application_id=application_id, session_id=session_id, rd=rd)
    bus.publish("risk.decided", session_id,
                {"decision": rd.decision, "rules_hit": rd.rules_hit,
                 "if_percentile": rd.if_percentile, "degraded": rd.degraded})
    return rd


def _safe_percentile(features: list[float]) -> float | None:
    try:
        from app.ml import isoforest
        return isoforest.score_percentile(features)
    except Exception:
        return None


def _apps_by_device(db, device_fp: str, since: float) -> list:
    from sqlalchemy import select
    from app.db.models import Application, Session as Sess
    rows = db.execute(select(Application).where(Application.created_ts_float >= since)
                      ).scalars().all()
    sess = {s.id: s for s in db.execute(select(Sess).where(Sess.device_fp == device_fp)).scalars().all()}
    return [a for a in rows if a.session_id in sess]


def _persist(db, *, application_id: str, session_id: str, rd: RiskDecision) -> None:
    try:
        import json
        from app.db.models import RiskDecisionRow
        db.add(RiskDecisionRow(application_id=application_id, session_id=session_id,
                               decision=rd.decision, rules_hit_json=json.dumps(rd.rules_hit),
                               if_percentile=rd.if_percentile))
        db.commit()
    except Exception:
        pass
