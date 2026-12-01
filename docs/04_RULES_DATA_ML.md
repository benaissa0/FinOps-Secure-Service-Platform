# 04 — Rules, Synthetic Data, ML

All thresholds live in `backend/app/config.py` (`Settings`) or `policy.yaml`-style constants module `core/policy.py`. Never hard-code numbers in agents; tests import the same constants.

## 1. Quote math (`agents/eligibility.py::compute_quote`) — deterministic, unit-tested
- `r = apr/12`; installment `pmt = P*r / (1 - (1+r)**-n)` (annuity), rounded to 2 decimals; if `r == 0`, `P/n`.
- Schedule: for k in 1..n: interest = balance*r; principal = pmt - interest; last row absorbs rounding so final balance = 0.
- `total_cost = pmt*n`; `fee = max(20, min(150, round(0.01*P)))`.
- Validate product ranges (see 01 §5); out-of-range → `ValueError("OUT_OF_RANGE")` mapped to a friendly advisor reply.
- Test vector: P=2000, n=12, apr=0.16 → pmt ≈ 181.46 (±0.01).

## 2. Eligibility rules (all inputs declared, synthetic)
Inputs: amount, term, product, `monthly_income`, `monthly_expenses`, `existing_debt_payments`, `activity_months`, borrower history flag (`repeat_borrower`, from seed table).
```
installment = compute_quote(...).installment
dsr = (existing_debt_payments + installment) / monthly_income
E1  amount/term inside product range            else DECLINE  code OUT_OF_RANGE
E2  monthly_income > 0 and declared fields present else REFER   code MISSING_DATA   (advisor asks again; max 2 times then DECLINE)
E3  dsr <= 0.40 pass | 0.40 < dsr <= 0.50 REFER code DSR_HIGH | dsr > 0.50 DECLINE code DSR_TOO_HIGH
E4  activity_months >= 6 pass | 3..5 REFER code SENIORITY_LOW | <3 DECLINE code SENIORITY_TOO_LOW
E5  disposable = income - expenses - existing_debt_payments; require disposable >= 1.2 * installment else REFER code DISPOSABLE_LOW
E6  first-time borrower and amount > 3000 -> REFER code FIRST_LOAN_CAP
```
Decision: any DECLINE → `DECLINE`; else any REFER → `REFER`; else `RECOMMEND_APPROVE`.
`reasons_fr`: one clear French sentence per code (table `core/policy.py::REASONS_FR`).
`features_used` is a fixed list: `["amount","term","product","monthly_income","monthly_expenses","existing_debt_payments","activity_months","repeat_borrower"]`. **Test asserts it contains none of** gender, religion, nationality, region, age, name.

## 3. Fraud & risk rules (`agents/security_fraud.py`), evaluated in order; first BLOCK wins, any REVIEW defers to the officer
| id | condition | window | action |
|---|---|---|---|
| R1 | >3 applications/sessions from same `customer_ref` or `device_fp` | 10 min sliding (SQL on `events`) | REVIEW |
| R2 | `monthly_income` > 3x sector median (seed table `sector_medians`) OR `amount` > 12x monthly_income | per application | REVIEW |
| R3 | synthetic `national_id_hash` already linked to a different `customer_ref` | all time | BLOCK |
| R4 | disposable email domain (`DISPOSABLE_DOMAINS` list) | per application | BLOCK |
| R5 | ≥2 other active applications/loans for same `customer_ref` | 30 days | REVIEW |
Rules short-circuit: on BLOCK do not call the model.

Isolation Forest (only if no rule fired): features from `ml/features.py` =
`[amount, monthly_income, monthly_expenses, existing_debt_payments, dsr, amount_to_income, activity_months, apps_10m, apps_24h, hour_of_day]`.
Train on 5 000 synthetic normal applications + ~1 % injected anomalies (`ml/train_isoforest.py`, `contamination=0.01`, `random_state=7`). Calibrate: store the sorted training anomaly scores; `if_percentile` = ECDF of the new score. **REVIEW if percentile ≥ 0.99, BLOCK if ≥ 0.999.** (Raw IF scores are not probabilities, hence percentiles; this replaces the 0.85/0.95 numbers of the diagram.)
If the model file is missing at boot: log `system.degraded`, run rules-only; if the rules engine itself errors → BLOCK (C6).
Output: `RiskDecision` with `rules_hit`, `if_percentile`, human-readable `reasons`.

## 4. Objection taxonomy (Customer Intelligence output; fixed enum)
`taux_trop_eleve, mensualite_trop_haute, garanties_exigees, delai_decaissement, manque_confiance, documents_requis, frais_dossier, concurrent, autre`.
Intent enum: `browsing, comparing, ready, walking_away`. Sentiment −1..1.
Extraction contract: LLM returns JSON validated against `BorrowerProfile` (+ objections list). Violation → retry once → mark `degraded=true` and fall back to keyword rules (FR/EN keyword map in `agents/intelligence.py`). Verbatim quotes are stored redacted.

## 5. Strategy rules (`agents/strategy.py`) — evidence-cited, deterministic first
Analyzers over KPI/objection aggregates (need n ≥ 20 sessions else emit one "données insuffisantes" recommendation, never invent a trend):
- A1 objection share > 25 % for `mensualite_trop_haute` → "Présenter la mensualité avant le taux; proposer un terme plus long" (impact high).
- A2 `taux_trop_eleve` > 20 % → "Expliquer le coût total en TND, comparer EA vs MA".
- A3 `documents_requis` > 15 % → "Annoncer la liste de documents dès le début".
- A4 funnel drop quoted→eligible > 40 % → "Pré-vérifier revenu/charges avant le devis".
- A5 REFER share high → "Ajouter une question d'ancienneté d'activité plus tôt".
- A6 payment failure rate > 20 % → "Simplifier la page de paiement / rappeler que seuls les frais de dossier sont dus".
Rank by `impact` then by objection share. Optional: an LLM may only **reword** `title_fr/rationale_fr` (cannot add numbers); a test checks numbers in the output ⊆ evidence.

## 6. Forecast (`agents/analyst.py`, `ml/train_forecast.py`)
- Target: simulated revenue per hour (fees collected + projected interest recognised at disbursement).
- Features: lag 1h, 2h, 24h, rolling 6h mean, rolling 24h mean, hour_of_day, day_of_week.
- Model: LightGBM regressor trained offline on seeded 14 days (`models/lgbm_forecast.txt`) — **no training during runtime**. 24h horizon by recursive prediction. CI-95 = prediction ± 1.96·σ of validation residuals per horizon step (stored in `models/forecast_meta.json`). `drift=true` if last-24h mean deviates >2σ from the training mean.
- Trigger: after each `loan.disbursed_sim`, debounced 30 s or every 5 sales. Inference budget ≤500 ms. If fewer than 24 h of data exist, serve the seeded baseline and set `note="données insuffisantes"`.
- Optional S20 exogenous feed: numeric features (calendar/holiday flag, seasonality index) only; default = seeded replay file `data/external_signals.csv`. Pass through `dq_gate()`: schema, range clip, staleness ≤ 24 h, else drop and fall back (C15).

## 7. Synthetic data (`db/seed.py`, `scripts/seed.py`; fixed `random.seed(7)`, Faker fr_FR only for fake names; no real data ever)
- 300 historic customers (`customer_ref` like `cus_0001`), ~40 % repeat borrowers, sectors: épicerie, couture, menuiserie, café, vente ambulante, coiffure, mécanique, agriculture.
- `sector_medians` table (income by sector).
- 14 days of hourly historic sessions/applications/payments (≈ 1 200 events/day pattern with daytime peak) so the dashboard is alive at minute zero. Seeded history is flagged `seeded=true` and shown as such.
- `scripts/demo_scenarios.py` creates the 5 live demo personas (see 08).
- A boot check refuses to start if `APP_ENV=production`-like flags exist with non-test Stripe keys (`sk_live_`): **abort**.

## 8. Mock LLM (`providers/mock_llm.py`) — must make the whole demo work offline
Scripted advisor FR flow driven by regex slot-filling (activity, purpose, amount, term, income, expenses, debts, months) → asks the next missing slot → calls `simulate_quote` → offers → on "oui/d'accord/ok" calls `submit_application`. Objection keywords map to catalogue-based answers. Injection strings are not obeyed (the shield blocks first). Deterministic: same input → same output.
