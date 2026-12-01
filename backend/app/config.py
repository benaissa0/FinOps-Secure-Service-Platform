"""Central settings. All thresholds/constants live here (docs 04)."""
from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings

BASE_DIR = Path(__file__).resolve().parent.parent  # backend/app -> backend

APP_DIR = BASE_DIR / "app"
DATA_DIR = BASE_DIR
MODELS_DIR = APP_DIR / "ml" / "models"


class Settings(BaseSettings):
    model_config = {"env_file": ".env", "env_file_encoding": "utf-8", "extra": "ignore"}

    # --- modes (mock-first, offline) ---
    app_env: str = "dev"  # dev | test | production
    llm_mode: str = "mock"  # mock | live
    payment_mode: str = "mock"  # mock | stripe
    voice_mode: str = "off"  # off | realtime
    demo_mode: bool = True
    mfa_mode: str = "mock"  # mock OTP accepted only when app_env == dev

    # --- auth (env-only; placeholders acceptable for dev/test) ---
    operator_token: str = "operator-demo-token"
    admin_token: str = "admin-demo-token"
    second_admin_token: str = "admin2-demo-token"
    mock_otp: str = "123456"
    session_secret: str = "dev-session-secret-change-me"
    totp_secret: str = ""

    # --- stripe / providers ---
    stripe_api_key: str = ""
    stripe_webhook_secret: str = "whsec_mock_secret"
    mock_webhook_secret: str = "whsec_mock_secret"
    tnd_per_eur: float = 0.30  # fixed sim rate
    llm_base_url: str = ""
    llm_api_key: str = ""
    llm_model_fast: str = "gpt-4o-mini"
    llm_model_reason: str = "gpt-4o"
    openrouter_base_url: str = "https://openrouter.ai/api/v1"
    openrouter_api_key: str = ""
    openrouter_advisor_model: str = "meta-llama/llama-3.1-8b-instruct:free"
    openrouter_intelligence_model: str = "google/gemma-3-4b-it:free"
    openrouter_timeout_s: float = 12.0
    # --- bundled security control plane ---
    microcredit_root: str = ""
    bmo_root: str = ""
    aisoc_alert_url: str = ""
    audit_dir: str = ""
    security_standby_interval_seconds: int = 60
    quarantine_ttl_seconds: int = 120

    # --- paths ---
    database_url: str = f"sqlite:///{DATA_DIR / 'app.db'}"
    audit_database_url: str = f"sqlite:///{DATA_DIR / 'audit.db'}"
    audit_signing_key_path: str = str(DATA_DIR / "audit_signing.key")
    data_dir: str = str(DATA_DIR)
    models_dir: str = str(MODELS_DIR)

    # --- product catalogue (docs 01 §5) ---
    products: dict = {
        "MA": {"name_fr": "Micro-Activité", "min_amount": 500, "max_amount": 5000,
               "min_term": 6, "max_term": 24, "apr": 0.16},
        "EA": {"name_fr": "Équipement Artisan", "min_amount": 2000, "max_amount": 15000,
               "min_term": 12, "max_term": 36, "apr": 0.14},
        "TE": {"name_fr": "Trésorerie Express", "min_amount": 300, "max_amount": 2000,
               "min_term": 3, "max_term": 9, "apr": 0.19},
    }
    fee_min: int = 20
    fee_max: int = 150

    # --- policy thresholds (docs 04) ---
    dsr_pass: float = 0.40
    dsr_refer: float = 0.50
    disposable_margin: float = 1.2
    first_loan_cap: int = 3000
    seniority_pass_months: int = 6
    seniority_refer_months: int = 3
    velocity_window_min: int = 10
    velocity_max_apps: int = 3
    income_vs_sector_median: float = 3.0
    amount_to_income_max: float = 12.0
    if_review_percentile: float = 0.99
    if_block_percentile: float = 0.999
    hitl_ttl_s: int = 300
    max_payment_retries: int = 2
    recursion_limit: int = 25
    webhook_tolerance_s: int = 300
    max_transcript_messages: int = 20
    max_message_chars: int = 1000
    injection_session_alert_threshold: int = 3
    sfda_heartbeat_s: int = 5
    sfda_heartbeat_stale_s: int = 15
    policy_audit_interval_s: int = 10
    sessions_rate_limit_per_min: int = 30
    disposable_domains: list = [
        "mailinator.com", "guerrillamail.com", "10minutemail.com", "tempmail.com",
        "yopmail.com", "trashmail.com", "sharklasers.com", "getnada.com",
    ]
    objection_taxonomy: list = [
        "taux_trop_eleve", "mensualite_trop_haute", "garanties_exigees",
        "delai_decaissement", "manque_confiance", "documents_requis",
        "frais_dossier", "concurrent", "autre",
    ]
    forecast_horizon_h: int = 24

    def refuse_live_keys(self) -> None:
        """Boot guard (docs 04 §7, 05): production-like env with live Stripe keys -> abort."""
        if self.stripe_api_key.startswith("sk_live_"):
            raise RuntimeError("REFUSING TO START: sk_live_ key present (test/sandbox only).")
        if self.app_env == "production" and self.payment_mode == "stripe":
            if not self.stripe_api_key.startswith("sk_test_"):
                raise RuntimeError("REFUSING TO START: production stripe mode requires sk_test_ key.")


@lru_cache
def get_settings() -> Settings:
    s = Settings()
    if s.app_env != "production":
        s.refuse_live_keys()
    return s


def reset_settings_cache() -> None:
    get_settings.cache_clear()
