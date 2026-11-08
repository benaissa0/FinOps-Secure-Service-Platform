"""P4 (docs 09 cut): offline Ridge forecast trainer -> forecast_meta.json.
Model coefficients persisted for observability only; runtime forecast is trained
on-DB by app.agents.analyst.train_forecast (same feature spec). Deterministic.
"""
import json


def main() -> None:
    import numpy as np
    from app.agents.analyst import _feats, _hourly_revenue
    from app.db.session import init_schema, make_session_factory
    SessionLocal, engine = make_session_factory()
    init_schema(engine)
    db = SessionLocal()
    try:
        pairs = _hourly_revenue(db)
        by_h = dict(pairs)
        if pairs:
            series = [float(by_h.get(h, 0.0)) for h in range(pairs[0][0], pairs[-1][0] + 1)]
        else:
            series = []
        meta = {"model": "ridge", "alpha": 1.0, "horizon_h": 24,
                "features": ["lag1", "lag2", "lag24", "roll6", "roll24", "hour", "dow"],
                "n_series": len(series), "trained_at_rows": len(pairs)}
        if len(series) >= 48:
            Xy = [(f, series[i]) for i in range(len(series))
                  if (f := _feats(series, i)) is not None]
            X = np.array([x for x, _ in Xy])
            y = np.array([t for _, t in Xy])
            from sklearn.linear_model import Ridge
            m = Ridge(alpha=1.0).fit(X, y)
            meta["coef"] = [round(float(c), 4) for c in m.coef_]
            meta["intercept"] = round(float(m.intercept_), 4)
        meta["note"] = "runtime trains on-DB; this file documents feature spec"
        with open("ml/forecast_meta.json", "w") as fh:
            json.dump(meta, fh, indent=2)
        print("forecast meta written:", meta["n_series"], "hours")
    finally:
        db.close()


if __name__ == "__main__":
    main()
