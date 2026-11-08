"""Policy constants: reason codes FR (docs 04 §2). Never hard-code numbers in agents."""
REASONS_FR = {
    "OUT_OF_RANGE": "Le montant ou la durée n'est pas dans la gamme du produit choisi.",
    "MISSING_DATA": "Il nous manque des informations sur vos revenus ou vos charges.",
    "DSR_HIGH": "Votre taux d'endettement projeté est un peu élevé ; un dossier humain doit l'examiner.",
    "DSR_TOO_HIGH": "Votre taux d'endettement projeté dépasse 50 % de vos revenus : nous ne pouvons pas accepter ce dossier.",
    "SENIORITY_LOW": "Votre activité est trop récente (entre 3 et 5 mois) : un examen humain est nécessaire.",
    "SENIORITY_TOO_LOW": "Votre activité a moins de 3 mois d'ancienneté : nous ne pouvons pas accepter ce dossier.",
    "DISPOSABLE_LOW": "Votre reste à vivre ne couvre pas suffisamment la mensualité ; un examen humain est nécessaire.",
    "FIRST_LOAN_CAP": "Pour un premier prêt, le montant est limité à 3 000 TND : un examen humain est nécessaire.",
    "R1_VELOCITY": "Plusieurs demandes rapprochées détectées : vérification humaine requise.",
    "R2_INCOME_ANOMALY": "Revenu déclaré ou montant anormal par rapport aux références : vérification humaine requise.",
    "R3_IDENTITY_REUSE": "Cette pièce d'identité (synthétique) est déjà liée à un autre dossier : demande bloquée.",
    "R4_DISPOSABLE_EMAIL": "Adresse e-mail jetable détectée : demande bloquée.",
    "IF_ANOMALY": "Le profil s'écarte fortement des dossiers normaux (modèle de détection d'anomalies).",
    "RISK_MODEL_DOWN": "Le moteur de risque est indisponible : par prudence, la demande est bloquée.",
    "RISK_RULES_DOWN": "Erreur du moteur de règles : par prudence, la demande est bloquée.",
}

ELIGIBILITY_FEATURES = [
    "amount", "term", "product", "monthly_income", "monthly_expenses",
    "existing_debt_payments", "activity_months", "repeat_borrower",
]

FORBIDDEN_FEATURES = ["gender", "religion", "nationality", "region", "age", "name",
                      "genre", "religion", "nationalite", "region", "age", "nom"]

SECTORS = ["épicerie", "couture", "menuiserie", "café", "vente ambulante",
           "coiffure", "mécanique", "agriculture"]

IF_FEATURES = ["amount", "monthly_income", "monthly_expenses", "existing_debt_payments",
               "dsr", "amount_to_income", "activity_months", "apps_10m", "apps_24h",
               "hour_of_day"]

# docs 04 §3
DISPOSABLE_DOMAINS = ["mailinator.com", "tempmail.com", "10minutemail.com", "guerrillamail.com",
                      "yopmail.com", "trashmail.com", "getnada.com", "dispostable.com",
                      "maildrop.cc", "sharklasers.com", "throwawaymail.com", "temp-mail.org"]

IF_REVIEW_PERCENTILE = 0.99
IF_BLOCK_PERCENTILE = 0.999

R1_WINDOW_S = 600        # 10 min sliding
R1_MAX_APPS = 3
R2_INCOME_X = 3.0        # income > 3x sector median
R2_AMOUNT_X = 12.0       # amount > 12x monthly income
