"""Mock LLM: scripted FR advisor via regex slot-filling (docs 04 §8). Deterministic."""
import re

from app.providers.llm import LLMProvider


class MockLLM(LLMProvider):
    name = "mock"

    def chat(self, system: str, messages: list[dict], json_schema: dict | None = None) -> str:
        user_text = ""
        for m in reversed(messages):
            if m.get("role") == "user":
                user_text = m.get("content", "")
                break
        if json_schema is not None:
            # structured extraction path: keyword rules (intelligence fallback shares this)
            return self._extract_json(user_text)
        return self._advisor_reply(user_text, system)

    # --- scripted advisor ---
    _AMOUNT = re.compile(r"(\d[\d\s]{2,8})\s*(?:tnd|dinars?)", re.IGNORECASE)
    _NUMBER = re.compile(r"(\d[\d\s]*)")
    _MONTHS = re.compile(r"(\d+)\s*(?:mois|months)", re.IGNORECASE)

    def _advisor_reply(self, text: str, system: str) -> str:
        t = text.lower()
        if re.search(r"\b(oui|d'accord|dacc|ok|go|je confirme|je valide)\b", t):
            return "SUBMIT_APPLICATION"
        if re.search(r"\b(non|pas int|plus tard|stop)\b", t):
            return "WALK_AWAY"
        m = self._AMOUNT.search(t)
        if m:
            amt = int(m.group(1).replace(" ", ""))
            mm = self._MONTHS.search(t)
            term = int(mm.group(1)) if mm else 12
            return f'QUOTE_REQUEST:{{"amount": {amt}, "term_months": {term}}}'
        return ("Bonjour ! Je suis votre conseiller en micro-crédit (simulation). "
                "Quel montant souhaitez-vous emprunter et sur quelle durée (en mois) ?")

    # --- structured profile extraction (keyword fallback contract) ---
    def _extract_json(self, text: str) -> str:
        import json
        t = text.lower()
        profile: dict = {}
        m = self._AMOUNT.search(t)
        if m:
            profile["amount_requested"] = int(m.group(1).replace(" ", ""))
        if re.search(r"\b(couture|couturière|couturiere)\b", t):
            profile["activity"] = "couture"
        elif re.search(r"\b(épicerie|epicerie)\b", t):
            profile["activity"] = "épicerie"
        elif re.search(r"\b(menuiserie|menuisier)\b", t):
            profile["activity"] = "menuiserie"
        elif re.search(r"\b(café|cafe)\b", t):
            profile["activity"] = "café"
        elif re.search(r"\b(vente ambulante)\b", t):
            profile["activity"] = "vente ambulante"
        elif re.search(r"\b(coiffure|coiffeur)\b", t):
            profile["activity"] = "coiffure"
        elif re.search(r"\b(mécanique|mecanique)\b", t):
            profile["activity"] = "mécanique"
        elif re.search(r"\b(agriculture|agriculteur)\b", t):
            profile["activity"] = "agriculture"
        if re.search(r"\b(stock|fond de commerce|working capital|trésorerie|tresorerie)\b", t):
            profile["purpose"] = "stock"
        elif re.search(r"\b(machine|outil|équipement|equipement)\b", t):
            profile["purpose"] = "équipement"
        nums = [int(n.replace(" ", "")) for n in self._NUMBER.findall(t)]
        m = self._MONTHS.search(t)
        if m:
            profile["term_months"] = int(m.group(1))
        # number nearest to a keyword: first try after the keyword, then before
        def _near(kw: str) -> int | None:
            for m in re.finditer(kw, t):
                after = self._NUMBER.search(t[m.end():m.end() + 12])
                if after:
                    return int(after.group(1).replace(" ", ""))
                before = None
                for bm in self._NUMBER.finditer(t[:max(0, m.start() - 1)]):
                    before = bm
                if before and (m.start() - before.end()) <= 6:
                    return int(before.group(1).replace(" ", ""))
            return None

        if re.search(r"revenu|income|gagne", t):
            v = _near(r"revenu|income|gagne")
            if v is not None:
                profile["monthly_income"] = v
        if re.search(r"charges|dépenses|depenses|expenses", t):
            v = _near(r"charges|dépenses|depenses|expenses")
            if v is not None:
                profile["monthly_expenses"] = v
        if re.search(r"dettes?|crédits? en cours|rembourse|pas de dettes", t):
            if re.search(r"pas de dettes?|aucune dettes?|dettes?\s*0|sans dettes?", t):
                profile["existing_debt_payments"] = 0
            else:
                v = _near(r"dettes?|crédits? en cours|rembourse")
                if v is not None:
                    profile["existing_debt_payments"] = v
        if re.search(r"(depuis|activité|activite|mois d'activité|ans)", t):
            v = _near(r"depuis|activité|activite")
            if v is not None:
                profile["activity_months"] = v * 12 if re.search(r"ans\b", t) else v
        objection = None
        for key, pat in {
            "taux_trop_eleve": r"(taux|interest).{0,12}(élev|haut|trop)",
            "mensualite_trop_haute": r"(mensualité|mensualite|mensual).{0,12}(trop|élev|haut)",
            "garanties_exigees": r"(garantie|caution)",
            "delai_decaissement": r"(délai|delai|quand.{0,10}reçu|longtemps)",
            "manque_confiance": r"(confiance|sûr|sur de vous)",
            "documents_requis": r"(document|papier|justificatif)",
            "frais_dossier": r"(frais|fee)",
            "concurrent": r"(concurrent|autre banque|ailleurs)",
        }.items():
            if re.search(pat, t):
                objection = key
                break
        if objection:
            profile["objections"] = [objection]
        if re.search(r"(jamais|arnaque|méfiance|méfier)", t):
            profile["sentiment"] = -0.6
            profile["intent"] = "walking_away"
        elif re.search(r"(d'accord|parfait|super|oui)", t):
            profile["sentiment"] = 0.6
            profile["intent"] = "ready"
        else:
            profile["sentiment"] = 0.1
            profile["intent"] = "comparing" if objection else "browsing"
        return json.dumps(profile, ensure_ascii=False)
