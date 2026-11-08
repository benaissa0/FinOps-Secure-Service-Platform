"""ML feature vector for fraud (docs 04 §3). Order matters; keep in sync with isoforest."""
from app.core.policy import IF_FEATURES


def build_features(*, amount: int, monthly_income: int | None, monthly_expenses: int | None,
                   existing_debt_payments: int | None, dsr: float | None,
                   activity_months: int | None, apps_10m: int, apps_24h: int,
                   hour_of_day: int) -> list[float]:
    income = max(int(monthly_income or 0), 1)
    return [
        float(amount),
        float(monthly_income or 0),
        float(monthly_expenses or 0),
        float(existing_debt_payments or 0),
        float(dsr if dsr is not None else 0.0),
        amount / income,
        float(activity_months or 0),
        float(apps_10m),
        float(apps_24h),
        float(hour_of_day % 24),
    ]


def feature_vector(state: dict, apps_10m: int, apps_24h: int) -> list[float]:
    el = state.get("eligibility") or {}
    profile = state.get("profile") or {}
    return build_features(
        amount=int(state.get("amount") or 0),
        monthly_income=profile.get("monthly_income"),
        monthly_expenses=profile.get("monthly_expenses"),
        existing_debt_payments=profile.get("existing_debt_payments"),
        dsr=el.get("dsr"),
        activity_months=profile.get("activity_months"),
        apps_10m=apps_10m, apps_24h=apps_24h,
        hour_of_day=_hour(state),
    )


def _hour(state: dict) -> int:
    import datetime
    ts = state.get("submitted_at")
    if isinstance(ts, str):
        try:
            return datetime.datetime.fromisoformat(ts.replace("Z", "+00:00")).hour
        except ValueError:
            pass
    return datetime.datetime.now(datetime.timezone.utc).hour


assert len(build_features(amount=1000, monthly_income=1000, monthly_expenses=0,
                          existing_debt_payments=0, dsr=0.1, activity_months=12,
                          apps_10m=0, apps_24h=0, hour_of_day=10)) == len(IF_FEATURES)
