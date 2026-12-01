"""Isolation Forest wrapper (docs 04 §3): score → ECDF percentile via stored calibration.

Model + calibration scores are persisted under DATA_DIR/ml/ by train(); at runtime the
model file missing → degraded rules-only (caller decides); scores computed with the
same feature order as ml/features.py (IF_FEATURES).
"""
import json
import os

_MODEL_FILE = "isoforest.joblib"
_META_FILE = "isoforest_meta.json"


def model_dir() -> str:
    from app.config import get_settings
    return os.path.join(get_settings().data_dir, "ml")


def model_path() -> str:
    return os.path.join(model_dir(), _MODEL_FILE)


def meta_path() -> str:
    return os.path.join(model_dir(), _META_FILE)


def available() -> bool:
    return os.path.exists(model_path()) and os.path.exists(meta_path())


def train(n_normal: int = 5000, n_anomalies: int = 50, seed: int = 7) -> dict:
    """Train on synthetic normal applications + ~1% injected anomalies (deterministic)."""
    import numpy as np
    from sklearn.ensemble import IsolationForest

    rng = np.random.RandomState(seed)
    # normal synthetic applications (roughly the seeded population shape)
    income = rng.gamma(6.0, 200.0, n_normal)                # ~300..3000 TND
    expenses = income * rng.uniform(0.2, 0.6, n_normal)
    debt = income * rng.uniform(0.0, 0.15, n_normal)
    amount = income * rng.uniform(0.5, 3.0, n_normal)       # up to ~3x income
    activity = rng.uniform(3, 120, n_normal)
    apps_10m = rng.poisson(0.1, n_normal)
    apps_24h = rng.poisson(0.5, n_normal) + apps_10m
    hour = rng.randint(0, 24, n_normal)
    r = rng.uniform(0.01, 0.02, n_normal)
    n = 12.0
    pmt = amount * r / (1 - (1 + r) ** (-n))
    dsr = (debt + pmt) / np.maximum(income, 1.0)

    X = np.column_stack([
        amount, income, expenses, debt, dsr, amount / np.maximum(income, 1.0),
        activity, apps_10m, apps_24h, hour,
    ])

    # ~1% anomalies: extreme income claims, huge amounts, velocity bursts
    a_income = rng.uniform(8000, 40000, n_anomalies)
    a_amount = a_income * rng.uniform(10, 30, n_anomalies)
    a_expenses = rng.uniform(0, 100, n_anomalies)
    a_debt = rng.uniform(0, 5000, n_anomalies)
    a_activity = rng.uniform(0, 3, n_anomalies)
    a_apps10 = rng.randint(4, 10, n_anomalies).astype(float)
    a_apps24 = a_apps10 + rng.randint(2, 10, n_anomalies).astype(float)
    a_hour = rng.randint(0, 24, n_anomalies)
    a_pmt = a_amount * 0.015 / (1 - 1.015 ** (-12))
    a_dsr = (a_debt + a_pmt) / a_income
    Xa = np.column_stack([
        a_amount, a_income, a_expenses, a_debt, a_dsr,
        a_amount / a_income, a_activity, a_apps10, a_apps24, a_hour,
    ])

    Xall = np.vstack([X, Xa])
    model = IsolationForest(contamination=0.01, random_state=seed)
    model.fit(Xall)
    scores = -model.score_samples(X)  # calibration ECDF on normals only

    os.makedirs(model_dir(), exist_ok=True)
    import joblib
    joblib.dump(model, model_path())
    meta = {"n_normal": n_normal, "n_anomalies": n_anomalies, "seed": seed,
            "calibration_scores_sorted": sorted(float(s) for s in scores)}
    with open(meta_path(), "w") as f:
        json.dump(meta, f)
    return {"status": "trained", "n": int(Xall.shape[0]), "path": model_path()}


_loaded = None


def ensure() -> bool:
    """Train once (deterministic seed) if missing; True when a model is loadable."""
    if not available():
        try:
            train()
        except Exception:
            return False
    return True


def _load():
    global _loaded
    if _loaded is None:
        if not ensure():
            return None
        import joblib
        model = joblib.load(model_path())
        with open(meta_path()) as f:
            meta = json.load(f)
        _loaded = (model, meta["calibration_scores_sorted"])
    return _loaded


def reset_cache() -> None:
    global _loaded
    _loaded = None


def score_percentile(features: list[float]) -> float | None:
    """Return ECDF percentile of the anomaly score, or None if model unavailable."""
    loaded = _load()
    if loaded is None:
        return None
    model, calib = loaded
    import numpy as np
    s = -float(model.score_samples(np.asarray([features]))[0])
    lo, hi = 0, len(calib)
    while lo < hi:
        mid = (lo + hi) // 2
        if calib[mid] < s:
            lo = mid + 1
        else:
            hi = mid
    return lo / len(calib)
