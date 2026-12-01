"""Financial Data Analyst (docs 03 s5, 04 s6): KPIs exact + Ridge forecast lite.

Deterministic: all numbers from DB rows; forecast = sklearn Ridge on lag features,
CI-95 from residual sigma, 24 hourly points; thin data -> seeded baseline + note
"donnees insuffisantes"; drift = last-24h mean deviates > 2 sigma from training mean.
"""
import json

from sqlalchemy import select
from sqlalchemy.orm import Session as OrmSession

from app.core.clock import utcnow


def compute_kpis(db: OrmSession, audit_head: dict | None = None) -> dict:
    from app.db.models import IncidentRow, LoanRow, Message, PaymentRow, Session
    sessions = db.execute(select(Session)).scalars().all()
    sess_ids = {s.id for s in sessions}

    user_msg_sess = set(db.execute(
        select(Message.session_id).where(Message.role == "user")).scalars().all())
    interactions = len(user_msg_sess & sess_ids)

    _order = ["INQUIRY", "PROFILED", "QUOTED", "ELIGIBILITY_DONE", "RISK_CLEARED",
              "AWAITING_OFFICER", "APPROVED", "PAYMENT_PENDING", "PAID", "DISBURSED_SIM"]
    _R = {st: i for i, st in enumerate(_order)}

    def _reached(stage: str) -> int:
        return sum(1 for s in sessions if s.max_rank >= _R[stage])

    profiled = _reached("PROFILED")
    quoted = _reached("QUOTED")
    eligible = _reached("ELIGIBILITY_DONE")
    approved = _reached("APPROVED")
    paid = sum(1 for s in sessions if s.loan_status in ("PAID", "DISBURSED_SIM")
               or s.max_rank >= _R["PAID"])
    disbursed = sum(1 for s in sessions if s.loan_status == "DISBURSED_SIM"
                    or s.max_rank >= _R["DISBURSED_SIM"])

    loans = db.execute(select(LoanRow)).scalars().all()
    interested = len({l.session_id for l in loans if l.amount and l.amount > 0} & sess_ids)

    payments = db.execute(select(PaymentRow)).scalars().all()
    pay_counts = {"succeeded": 0, "failed": 0, "pending": 0}
    for p in payments:
        key = p.status if p.status in pay_counts else (
            "failed" if p.status in ("voided", "expired") else "pending")
        pay_counts[key] += 1

    fees = sum(l.fee_tnd for l in loans if l.status in ("PAID", "DISBURSED_SIM"))
    proj_int = round(sum(l.projected_interest or 0.0 for l in loans
                         if l.status == "DISBURSED_SIM"), 2)

    from collections import Counter
    obj_counter: Counter = Counter()
    sents: list[float] = []
    for l in loans:
        try:
            for o in json.loads(l.objections_json or "[]"):
                obj_counter[o] += 1
        except Exception:
            pass
        if l.sentiment is not None:
            sents.append(float(l.sentiment))
    n_obj = sum(obj_counter.values())
    top = [{"name": k, "count": v, "share": round(v / n_obj, 4) if n_obj else 0.0}
           for k, v in obj_counter.most_common(3)]

    incidents = db.execute(select(IncidentRow)).scalars().all()
    by_type = {"velocity": 0, "injection": 0, "identity_reuse": 0}
    for i in incidents:
        d = (i.detector or "").lower()
        if "velocity" in d or d in ("r1", "d10"):
            by_type["velocity"] += 1
        elif "inject" in d or d == "d9":
            by_type["injection"] += 1
        elif "identity" in d or d == "r3":
            by_type["identity_reuse"] += 1

    conversion = round(disbursed / interactions, 4) if interactions else 0.0
    head = audit_head or {"idx": 0, "hash": ""}
    return {
        "interactions": interactions,
        "interested": interested,
        "conversion_rate": conversion,
        "top_objections": top,
        "payments": pay_counts,
        "revenue_simulated_tnd": {"fees": fees, "projected_interest": proj_int,
                                  "total": round(fees + proj_int, 2)},
        "satisfaction": {"avg_sentiment": round(sum(sents) / len(sents), 4) if sents else 0.0,
                         "n": len(sents)},
        "security": {"alerts_total": len(incidents), "by_type": by_type},
        "funnel": {"sessions": len(sessions), "profiled": profiled,
                   "quoted": quoted, "eligible": eligible, "approved": approved,
                   "paid": paid, "disbursed_sim": disbursed},
        "audit_head": head,
        "restricted_mode": False,
    }


def _hourly_revenue(db: OrmSession) -> list[tuple[int, float]]:
    from app.db.models import LoanRow
    buckets: dict[int, float] = {}
    for l in db.execute(select(LoanRow)).scalars().all():
        ts = l.paid_at or l.disbursed_at or l.created_at
        if ts is None:
            continue
        rev = 0.0
        if l.status in ("PAID", "DISBURSED_SIM"):
            rev += float(l.fee_tnd or 0)
        if l.status == "DISBURSED_SIM":
            rev += float(l.projected_interest or 0.0)
        h = int(ts.timestamp() // 3600)
        buckets[h] = buckets.get(h, 0.0) + rev
    return sorted(buckets.items())


def _feats(series: list[float], i: int) -> list[float] | None:
    import datetime as dt
    if i < 24:
        return None
    epoch = i * 3600
    d = dt.datetime.fromtimestamp(epoch, tz=dt.timezone.utc)
    return [series[i - 1], series[i - 2], series[i - 24],
            sum(series[i - 6:i]) / 6.0, sum(series[i - 24:i]) / 24.0,
            float(d.hour), float(d.weekday())]


def train_forecast(db: OrmSession) -> dict:
    from app.db.models import ForecastRow
    from datetime import timedelta
    import math
    import statistics

    pairs = _hourly_revenue(db)
    out = {"generated_at": utcnow().isoformat(), "horizon_h": 24,
           "points": [], "drift": False}
    if not pairs:
        out["note"] = "données insuffisantes"
        return _persist_forecast(db, out)

    by_h = dict(pairs)
    h0, h1 = pairs[0][0], pairs[-1][0]
    series = [float(by_h.get(h, 0.0)) for h in range(h0, h1 + 1)]
    start = utcnow().replace(minute=0, second=0, microsecond=0)

    if len(series) < 48:
        mean = statistics.mean(series) if series else 0.0
        sigma = (statistics.pstdev(series) if len(series) > 1 else max(mean, 1.0)) or 1.0
        out["note"] = "données insuffisantes"
        for k in range(1, 25):
            ts = start + timedelta(hours=k)
            out["points"].append({"ts": ts.isoformat(), "yhat": round(mean, 2),
                                  "lo95": round(max(0.0, mean - 1.96 * sigma), 2),
                                  "hi95": round(mean + 1.96 * sigma, 2)})
        return _persist_forecast(db, out)

    X, y = [], []
    for i in range(len(series)):
        f = _feats(series, i)
        if f is not None:
            X.append(f)
            y.append(series[i])
    from sklearn.linear_model import Ridge
    model = Ridge(alpha=1.0)
    model.fit(X, y)
    preds = model.predict(X)
    resid = [yy - pp for yy, pp in zip(y, preds)]
    sigma = math.sqrt(sum(r * r for r in resid) / max(1, len(resid)))

    ext = list(series)
    base_i = len(ext)
    points = []
    for k in range(1, 25):
        i = base_i + k - 1
        f = _feats(ext, i)
        yhat = float(model.predict([f])[0]) if f else float(sum(ext[-6:]) / 6.0)
        yhat = max(0.0, yhat)
        ext.append(yhat)
        ts = start + timedelta(hours=k)
        points.append({"ts": ts.isoformat(), "yhat": round(yhat, 2),
                       "lo95": round(max(0.0, yhat - 1.96 * sigma), 2),
                       "hi95": round(yhat + 1.96 * sigma, 2)})
    out["points"] = points
    train_mean = statistics.mean(series)
    out["drift"] = bool(abs(statistics.mean(series[-24:]) - train_mean) > 2 * sigma)
    return _persist_forecast(db, out)


def _persist_forecast(db: OrmSession, out: dict) -> dict:
    from app.db.models import ForecastRow
    db.add(ForecastRow(horizon_h=24, points_json=json.dumps(out["points"]),
                       drift=bool(out.get("drift", False)),
                       note=(out.get("note") or "")[:255]))
    db.commit()
    from app.core.events import bus
    bus.publish("forecast.updated", None,
                {"points": len(out["points"]), "drift": out.get("drift", False),
                 "note": out.get("note")})
    return out


def latest_forecast(db: OrmSession) -> dict | None:
    from app.db.models import ForecastRow
    row = db.execute(select(ForecastRow).order_by(ForecastRow.id.desc())
                     ).scalars().first()
    if row is None:
        return None
    return {"generated_at": row.generated_at.isoformat(), "horizon_h": row.horizon_h,
            "points": json.loads(row.points_json), "drift": row.drift, "note": row.note}

def on_disbursed(state: dict) -> None:
    '''Graph hook (analyst node): emit kpi.updated; KPIs computed on read.'''
    from app.core.events import bus
    bus.publish('kpi.updated', state.get('session_id'),
                {'application_id': state.get('application_id'),
                 'status': state.get('loan_status', 'DISBURSED_SIM')})
