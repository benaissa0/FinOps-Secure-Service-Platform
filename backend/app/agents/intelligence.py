"""Customer Intelligence Agent (docs 04 §4): profile, objections, sentiment, intent.
LLM JSON validated against BorrowerProfile; violation → retry once → keyword fallback, degraded=true.
"""
from app.core.events import bus
from app.core.state import BorrowerProfile
from app.providers.llm import get_llm


def extract_profile(text: str, session_id: str | None = None) -> BorrowerProfile:
    llm = get_llm()
    for attempt in (0, 1):
        try:
            raw = llm.chat(
                "Tu es un extracteur JSON. Retourne UNIQUEMENT du JSON valide.",
                [{"role": "user", "content": text}],
                json_schema={"schema": "BorrowerProfile"},
            )
            import json
            data = json.loads(raw)
            profile = BorrowerProfile(
                activity=data.get("activity"),
                purpose=data.get("purpose"),
                amount_requested=data.get("amount_requested"),
                term_months=data.get("term_months"),
                monthly_income=data.get("monthly_income"),
                monthly_expenses=data.get("monthly_expenses"),
                existing_debt_payments=data.get("existing_debt_payments"),
                activity_months=data.get("activity_months"),
                objections=data.get("objections") or [],
                sentiment=data.get("sentiment"),
                intent=data.get("intent"),
                degraded=False,
            )
            profile.objections = [o for o in profile.objections
                                  if o in ("taux_trop_eleve", "mensualite_trop_haute",
                                           "garanties_exigees", "delai_decaissement",
                                           "manque_confiance", "documents_requis",
                                           "frais_dossier", "concurrent", "autre")]
            if session_id and (profile.objections or profile.intent):
                bus.publish("profile.updated", session_id,
                            {"objections": profile.objections, "intent": profile.intent,
                             "sentiment": profile.sentiment})
            return profile
        except Exception:
            continue
    # fallback: keyword rules (same engine as advisor extraction)
    from app.agents.advisor import _extract_profile
    data = _extract_profile(text)
    profile = BorrowerProfile(
        activity=data.get("activity"), purpose=data.get("purpose"),
        amount_requested=data.get("amount_requested"), term_months=data.get("term_months"),
        monthly_income=data.get("monthly_income"), monthly_expenses=data.get("monthly_expenses"),
        existing_debt_payments=data.get("existing_debt_payments"),
        activity_months=data.get("activity_months"),
        objections=data.get("objections") or [], sentiment=data.get("sentiment"),
        intent=data.get("intent"), degraded=True,
    )
    if session_id:
        bus.publish("profile.updated", session_id,
                    {"objections": profile.objections, "intent": profile.intent,
                     "sentiment": profile.sentiment, "degraded": True})
    return profile
