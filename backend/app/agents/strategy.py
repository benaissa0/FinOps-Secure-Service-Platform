"""Business Strategy Agent (docs 04 s5): deterministic analyzers A1-A6 over
KPI/objection aggregates. n >= 20 sessions required, else one rec
"données insuffisantes". Evidence = exact numbers used; no LLM in the loop.
"""
import json

from sqlalchemy import select
from sqlalchemy.orm import Session as OrmSession

MIN_SESSIONS = 20
THR_MENSUALITE = 0.25   # A1
THR_TAUX = 0.20         # A2
THR_DOCS = 0.15         # A3
THR_FUNNEL_DROP = 0.40  # A4
THR_PAY_FAIL = 0.20     # A6

_REC = {
    "A1": {"title_fr": "Présenter la mensualité avant le taux; proposer un terme plus long",
           "impact": "HIGH"},
    "A2": {"title_fr": "Expliquer le coût total en TND, comparer EA vs MA",
           "impact": "MED"},
    "A3": {"title_fr": "Annoncer la liste de documents dès le début",
           "impact": "MED"},
    "A4": {"title_fr": "Pré-vérifier revenu/charges avant le devis",
           "impact": "MED"},
    "A6": {"title_fr": "Simplifier la page de paiement / rappeler que seuls les frais de dossier sont dus",
           "impact": "HIGH"},
}


def run_strategy(db: OrmSession) -> list[dict]:
    from app.db.models import LoanRow, Session
    from app.agents.analyst import compute_kpis

    n_sessions = len(db.execute(select(Session)).scalars().all())
    recs: list[dict] = []
    if n_sessions < MIN_SESSIONS:
        recs.append({"title_fr": "Données insuffisantes",
                     "rationale_fr": f"Seulement {n_sessions} sessions collectées; "
                                     f"il en faut au moins {MIN_SESSIONS} pour une "
                                     f"recommandation fiable.",
                     "impact": "LOW",
                     "evidence": {"n_sessions": n_sessions, "min_required": MIN_SESSIONS}})
        return _persist(db, recs)

    kpis = compute_kpis(db)
    loans = db.execute(select(LoanRow)).scalars().all()
    obj_counts: dict[str, int] = {}
    for l in loans:
        try:
            for o in json.loads(l.objections_json or "[]"):
                obj_counts[o] = obj_counts.get(o, 0) + 1
        except Exception:
            pass
    n_obj = sum(obj_counts.values())

    def _share(name: str) -> float:
        return (obj_counts.get(name, 0) / n_obj) if n_obj else 0.0

    if _share("mensualite_trop_haute") > THR_MENSUALITE:
        recs.append(_mk("A1", {"objection": "mensualite_trop_haute",
                               "share": round(_share("mensualite_trop_haute"), 4),
                               "threshold": THR_MENSUALITE, "n": n_obj}))
    if _share("taux_trop_eleve") > THR_TAUX:
        recs.append(_mk("A2", {"objection": "taux_trop_eleve",
                               "share": round(_share("taux_trop_eleve"), 4),
                               "threshold": THR_TAUX, "n": n_obj}))
    if _share("documents_requis") > THR_DOCS:
        recs.append(_mk("A3", {"objection": "documents_requis",
                               "share": round(_share("documents_requis"), 4),
                               "threshold": THR_DOCS, "n": n_obj}))

    f = kpis["funnel"]
    if f["quoted"]:
        drop = 1.0 - f["eligible"] / f["quoted"]
        if drop > THR_FUNNEL_DROP:
            recs.append(_mk("A4", {"quoted": f["quoted"], "eligible": f["eligible"],
                                   "drop": round(drop, 4), "threshold": THR_FUNNEL_DROP}))
    pays = kpis["payments"]
    pay_total = pays["succeeded"] + pays["failed"]
    if pay_total and pays["failed"] / pay_total > THR_PAY_FAIL:
        recs.append(_mk("A6", {"failed": pays["failed"], "total": pay_total,
                               "rate": round(pays["failed"] / pay_total, 4),
                               "threshold": THR_PAY_FAIL}))

    recs.sort(key=lambda r: (r["impact"] == "HIGH", r["impact"] == "MED"), reverse=True)
    return _persist(db, recs)


def _mk(code: str, evidence: dict) -> dict:
    r = _REC[code]
    return {"title_fr": r["title_fr"],
            "rationale_fr": f"{code}: seuil dépassé — preuves: "
                            + json.dumps(evidence, sort_keys=True, ensure_ascii=False),
            "impact": r["impact"], "evidence": evidence}


def _persist(db: OrmSession, recs: list[dict]) -> list[dict]:
    from app.db.models import RecommendationRow
    db.query(RecommendationRow).delete()
    out = []
    for r in recs:
        rid = ("rec_" + str(abs(hash(r["title_fr"])) % 10 ** 10))[:32]
        db.merge(RecommendationRow(id=rid, title_fr=r["title_fr"][:255],
                                   rationale_fr=r["rationale_fr"], impact=r["impact"][:8],
                                   evidence_json=json.dumps(r["evidence"], ensure_ascii=False)))
        out.append(r)
    db.commit()
    from app.core.events import bus
    for r in out:
        bus.publish("recommendation.created", None,
                    {"title_fr": r["title_fr"], "impact": r["impact"]})
    return out
