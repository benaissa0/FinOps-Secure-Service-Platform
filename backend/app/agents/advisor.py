"""Advisor (Voice Sales Agent) + Customer Intelligence (docs 02 §2, 04 §4/8).

AdvisorService.handle_message(): guardrails → LLM with tools → output filter.
Chat turns are NOT in the graph. The LLM never computes money/terms: quote numbers
come only from compute_quote via the simulate_quote tool.
"""
from sqlalchemy.orm import Session as OrmSession

from app.agents.eligibility import compute_fee, compute_quote
from app.config import get_settings
from app.db import repos
from app.core.errors import OutOfRange
from app.core.events import bus
from app.providers.llm import get_llm

TOOL_ALLOW_LIST = ["list_products", "simulate_quote", "emit_intent", "submit_application"]

_OBS_TAXONOMY = [
    "taux_trop_eleve", "mensualite_trop_haute", "garanties_exigees", "delai_decaissement",
    "manque_confiance", "documents_requis", "frais_dossier", "concurrent", "autre",
]


def tool_list_products(db: OrmSession) -> list[dict]:
    return [
        {"id": p.id, "name_fr": p.name_fr, "min_amount": p.min_amount, "max_amount": p.max_amount,
         "min_term": p.min_term, "max_term": p.max_term, "apr": p.apr}
        for p in repos.list_products(db)
    ]


def tool_simulate_quote(db: OrmSession, product_id: str, amount: int, term_months: int) -> dict:
    q = compute_quote(product_id, amount, term_months)
    return q.model_dump(mode="json")


def tool_emit_intent(session_id: str, intent: str) -> None:
    if intent not in ("browsing", "comparing", "ready", "walking_away"):
        intent = "browsing"
    bus.publish("intent.detected", session_id, {"intent": intent})


class AdvisorService:
    """Handles chat turns (outside the graph). Tools enforced by allow-list."""

    def __init__(self, db: OrmSession, session_id: str) -> None:
        self.db = db
        self.session_id = session_id
        self.llm = get_llm()

    # --- tool dispatch (allow-list; unknown tool -> PermissionError per 05 §3) ---
    def call_tool(self, name: str, args: dict) -> dict:
        if name not in TOOL_ALLOW_LIST:
            raise PermissionError(f"TOOL_NOT_ALLOWED:{name}")
        if name == "list_products":
            return {"products": tool_list_products(self.db)}
        if name == "simulate_quote":
            q = tool_simulate_quote(self.db, args["product_id"], int(args["amount"]),
                                    int(args["term_months"]))
            bus.publish("quote.issued", self.session_id,
                        {"product_id": q["product_id"], "amount": q["amount"],
                         "term_months": q["term_months"], "installment": q["installment"],
                         "total_cost": q["total_cost"], "fee": q["fee"]})
            return {"quote": q}
        if name == "emit_intent":
            tool_emit_intent(self.session_id, args.get("intent", "browsing"))
            return {"ok": True}
        if name == "submit_application":
            return {"ok": True}  # actual submission handled by sessions.chat flow
        raise PermissionError(f"TOOL_NOT_ALLOWED:{name}")

    def handle_message(self, text: str) -> dict:
        """Return a guarded conversational reply while keeping finance decisions local."""
        s = get_settings()
        profile = _extract_profile(text)
        from app.guardrails.pii import redact
        clean = redact(text)

        # 1. consent/affirmative → submit
        lowered = clean.lower()
        if profile.get("intent") == "ready" or lowered.strip() in ("oui", "ok", "d'accord", "je confirme"):
            return {"reply": "PARFAIT_ON_SUBMIT", "intent": "ready"}

        # 2. objection handling from catalogue facts only
        objections = profile.get("objections") or []
        quote = None
        if objections:
            products = tool_list_products(self.db)
            ma = next(p for p in products if p["id"] == "MA")
            longer_term = min(ma["max_term"], 24)
            try:
                amount = profile.get("amount_requested") or 1800
                q = compute_quote("MA", int(amount), longer_term)
                quote = q.model_dump(mode="json")
                reply = (
                    f"Je comprends. Pour réduire la mensualité, on peut allonger la durée : "
                    f"sur {longer_term} mois pour {q.amount} TND, la mensualité serait de "
                    f"{q.installment} TND (TAEG {q.apr*100:.0f} %, coût total {q.total_cost} TND, "
                    f"frais de dossier {q.fee} TND). Souhaitez-vous ce devis ?"
                )
                bus.publish("quote.issued", self.session_id,
                            {"product_id": q.product_id, "amount": q.amount,
                             "term_months": q.term_months, "installment": q.installment,
                             "total_cost": q.total_cost, "fee": q.fee})
                return {"reply": reply, "objections": objections, "intent": "comparing", "quote": quote}
            except OutOfRange:
                pass
            return {"reply": ("Je note votre objection. Nos taux : Micro-Activité 16 %, "
                              "Équipement Artisan 14 %, Trésorerie Express 19 %. "
                              "Puis-je vous proposer un devis adapté ?"),
                    "objections": objections, "intent": "comparing"}

        # 3. explicit quote request "X tnd sur N mois"
        if profile.get("amount_requested"):
            amount = int(profile["amount_requested"])
            term = int(profile.get("term_months") or 12)
            product_id = _pick_product(amount, term)
            try:
                q = compute_quote(product_id, amount, term)
            except OutOfRange:
                prods = tool_list_products(self.db)
                lines = [f"- {p['name_fr']} ({p['id']}) : {p['min_amount']}–{p['max_amount']} TND, "
                         f"{p['min_term']}–{p['max_term']} mois, TAEG {p['apr']*100:.0f} %" for p in prods]
                return {"reply": "Ce montant ou cette durée est hors gamme. Voici nos produits :\n" + "\n".join(lines)}
            bus.publish("quote.issued", self.session_id,
                        {"product_id": q.product_id, "amount": q.amount,
                         "term_months": q.term_months, "installment": q.installment,
                         "total_cost": q.total_cost, "fee": q.fee})
            reply = (f"Voici votre devis (simulation) : {q.amount} TND sur {q.term_months} mois, "
                     f"mensualité {q.installment} TND, coût total {q.total_cost} TND, "
                     f"frais de dossier {q.fee} TND. Cela vous convient-il ? (oui/non)")
            return {"reply": reply, "quote": q.model_dump(mode="json"), "intent": "comparing"}

        # 4. profile info without explicit ask → acknowledge captured slots
        if profile.get("activity") or profile.get("monthly_income") is not None:
            reply = self._conversational_reply(
                text,
                context=("The customer shared profile information. Acknowledge only what was "
                         "provided and ask one useful next question about amount or term."),
                fallback=("Merci ! J'ai bien noté votre profil (simulation). "
                          "Quel montant souhaitez-vous et sur quelle durée ?"),
            )
            return {"reply": reply, "intent": profile.get("intent") or "comparing"}

        # 5. walking away
        if profile.get("intent") == "walking_away":
            return {"reply": ("Merci pour votre temps. Nous restons disponibles — "
                              "cette discussion est une simulation sans engagement."),
                    "intent": "walking_away"}

        # 5. default: ask slots / present products
        prods = tool_list_products(self.db)
        lines = [f"- {p['name_fr']} ({p['id']}) : {p['min_amount']}–{p['max_amount']} TND, "
                 f"{p['min_term']}–{p['max_term']} mois, TAEG {p['apr']*100:.0f} %" for p in prods]
        reply = self._conversational_reply(
            text,
            context=("The customer has not provided enough information for a quote. Explain the "
                     "available products briefly and ask what they are trying to finance."),
            fallback=("Bonjour ! Je suis votre conseiller micro-crédit (simulation). "
                      "Nos produits :\n" + "\n".join(lines) +
                      "\nQuel montant souhaitez-vous, sur quelle durée (mois) ?"),
        )
        return {"reply": reply, "intent": profile.get("intent") or "browsing"}

    def _conversational_reply(self, text: str, context: str, fallback: str) -> str:
        """Use the configured language provider without granting it financial authority."""
        if self.llm.name != "openrouter":
            return fallback

        system = (
            "Tu es le conseiller conversationnel de FinGET, une simulation de micro-crédit. "
            "Réponds en français, avec un ton naturel et concis. "
            "Tu peux clarifier le besoin, reformuler et poser une question. "
            "Ne crée jamais de taux, montant, mensualité, décision d'éligibilité ou promesse "
            "qui ne figure pas dans le contexte. Les devis et décisions sont calculés localement. "
            f"Contexte: {context}"
        )
        try:
            reply = self.llm.chat(system, [{"role": "user", "content": text}]).strip()
            if reply and reply not in {"SUBMIT_APPLICATION", "WALK_AWAY"}:
                return reply
        except Exception:
            pass
        return fallback


def _pick_product(amount: int, term: int) -> str:
    s = get_settings()
    for pid in ("TE", "MA", "EA"):
        p = s.products[pid]
        if p["min_amount"] <= amount <= p["max_amount"] and p["min_term"] <= term <= p["max_term"]:
            return pid
    return "MA"


def _extract_profile(text: str) -> dict:
    """Keyword extraction shared with intelligence fallback (deterministic)."""
    llm = get_llm()
    import json
    try:
        data = json.loads(llm.chat("extract", [{"role": "user", "content": text}], json_schema={}))
        if not isinstance(data, dict):
            raise ValueError
    except Exception:
        data = {}
    return data
