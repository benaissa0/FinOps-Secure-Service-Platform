# PROGRESS — Track A (backend)

## Format of reports
Track A report format (5 lines, after each phase in chat + here):
```
Track A — P<n>: <one-line status>
GATE: <pass/fail + command>
DONE: <key deliverables>
DECISIONS: <notable decisions/cuts>
NEXT: <next phase focus>
```

## Done
- P0: repo layout per 02 §10, requirements, config (Settings + sk_live refusal), core (state/events/errors/clock/ids), db (models/session/repos), providers (llm/mock_llm/stripe_client/mock_stripe/real_stripe), audit_writer (separate audit.db, Ed25519, hash chain), /api/health, Makefile, .env.example, .gitignore.
- P0 spike: **LangGraph native interrupt()/Command(resume=...) works** with SqliteSaver on installed version (test_spike_langgraph green) → no park/resume fallback needed.

## Gate status
- P0 GATE: PASS — `make install` OK (pip, Python 3.13 sandbox note below), `pytest -q tests` 8/8 green (spike, bus seq, envelope, config refuses sk_live), `GET /api/health` → 200 ok.
- P3 GATE: PASS — 44/44 (`make test`); all 5 P3 must-pass by exact name: test_audit_tamper_detected, test_no_audit_no_payment, test_quarantine_blocks_node, test_admin_rbac, test_release_cannot_override (+ permissions matrix smoke).
- P2 GATE: PASS — 38/38 (`make test`), all 7 P2 must-pass by exact name: test_rules_r1_r4, test_isoforest_flags_anomaly, test_pii_redaction, test_injection_corpus, test_payment_refuses_without_approval, test_fail_closed_risk_down, test_eligibility_features_clean.
- P1 GATE: PASS — full suite 31/31 green (`make test`), incl. all 7 P1 must-pass: test_journey_happy, test_journey_decline, test_gate_ttl_expiry, test_c2_topology, test_quote_vector, test_webhook_signature_and_replay, test_idempotency_replay. Bonus green: officer-reject path, payment-refuses-without-approval, PII redaction suite.

## Done (P1)
- Core journey works end-to-end: chat (scripted mock LLM advisor) -> quote (deterministic annuity) -> profile extraction -> submit -> LangGraph (ingress->intelligence->eligibility->security_fraud(stub)->hitl_gate->payment->await_payment->disburse_sim->analyst->strategy), HITL interrupt() parks graph + GateRow in DB + TTL auto-reject, officer verdict via /api/hitl, mock Stripe checkout with idempotency (C4) + HMAC webhook via real verification path (C5), analyst/strategy stubs wired.
- API: /api/sessions, /api/sessions/{id}/messages, /api/sessions/{id}/status, /api/hitl/pending, /api/hitl/{gate_id}/verdict, /api/webhooks/stripe, /api/events, /api/kpis, /api/dev/mock-payment/{id} (DEMO_MODE+operator only), /api/health.
- LangGraph fixes (for the 6 failing journey tests):
  1. interrupt() never commits the node's pre-interrupt return value -> park-time side effects (GateRow, AWAITING_OFFICER) are written to DB inside the node before interrupt(); resume paths forward-walk statuses.
  2. Resume re-enters the node with the last COMMITTED loan_status -> strict adjacency broke; _advance_status now allows forward jumps along the canonical chain, rejects backwards (state machine invariant preserved).
  3. Payment retry moved INSIDE node_await_payment (sequential interrupts) so `payment` keeps exactly one inbound edge (hitl_gate) — C2 topology test passes.
  4. HMAC verify order: MAC first, then staleness (bad MAC -> 400 even with old ts; valid MAC but stale -> 401).
  5. Mock LLM extraction now takes the number each nearest keyword (revenu/charges/dettes/activite) instead of list positions; "pas de dettes" -> 0.
  6. TTL expiry enforced in /api/hitl/pending via created_at + current hitl_ttl_s (fail-closed even if sweep disabled); expire_gate(force=True) from sweep.
  7. SQLite datetimes come back naive -> as_aware() normalizer before comparisons.
  8. hitl get_db dependency had annotation 'object' -> FastAPI treated it as query param (422); now Request.
  9. PII phone regex got digit-run boundaries so Luhn-invalid 16-digit refs are not eaten as phones.

## Done (P2)
- Real Security & Fraud agent replaces the P1 stub: R1 velocity (10 min, customer_ref/device_fp), R2 income-vs-sector-median & amount-vs-income, R3 national_id reuse (BLOCK), R4 disposable email (BLOCK), then Isolation Forest percentile (calibration ECDF; >=0.99 REVIEW, >=0.999 BLOCK); rules engine error -> BLOCK (C6); BLOCK short-circuits the model; decisions persisted + risk.decided events.
- ml/features.py (10 IF features per docs 04 §3) + ml/isoforest.py (contamination=0.01, random_state=7, ECDF calibration scores, lazy deterministic train() on first use -> whole flow works offline with zero manual steps).
- Injection corpus (18 strings, all flagged) + output_filter.py with per-process canary (D4_canary HIGH) and system-prompt echo guard; wired into chat replies.
- Test infra: SQLAlchemy engine cache with reset_engine(); journey fixture now isolates DB per test (was silently sharing engine #1 -> cross-test R3/R1 hits and gate cross-picks once the real fraud engine landed).

## Done (P3)
- Audit chain drills: /api/audit/head (admin OR operator), /api/audit/verify (admin), POST /api/dev/tamper_audit (DEMO_MODE) flips a ledger byte -> verifier reports first_bad_idx; session.created now writes a ledger entry so the chain is non-empty at minute zero.
- C11 hard: payment agent wraps audit.append -> PolicyViolation(AUDIT_UNAVAILABLE_NO_PAYMENT); audit sink drill (set_down) refuses any checkout creation.
- Containment (C13-lite): bus subscriber on security.alert -> MED quarantine session (+ incident), HIGH + revoke token + void pending payment; quarantined sessions cannot (re)enter the graph (ingress guard, PolicyViolation).
- Admin API: /api/admin/incidents [list/confirm/release/report]; separate ADMIN_TOKEN, operator token rejected 403 on all admin routes and admin rejected on operator routes; MFA_MODE=mock OTP (dev only), reason required; release lifts quarantine only, never overrides BLOCK (explicit PolicyViolation RELEASE_CANNOT_OVERRIDE_BLOCK).
- Permissions: AgentContext with WRITE/READ matrix + tool allow-list per agent; violations raise PermissionError + security.alert (D1/D2).
- Policy auditor lite: invariants (a) payments need approved gate + non-BLOCK risk, (b) chain verify; on-demand + background thread every 10 s.

## Done (P4)
- Analyst agent real: compute_kpis() exact per docs 03 s5 (interactions, interested, conversion_rate, top_objections w/ share, payments counts, revenue_simulated_tnd {fees, projected_interest, total}, satisfaction.avg_sentiment, security.alerts by_type, funnel) — all from DB rows, deterministic.
- Funnel semantics fixed: sessions.max_rank (additive column) tracks furthest LOAN_STATUS reached via set_loan_status; terminal states never erase progress. Seeded rows carry explicit max_rank.
- Forecast per docs 09 s4 cut: sklearn Ridge (alpha=1.0) on [lag1, lag2, lag24, roll6, roll24, hour, dow], recursive 24h horizon, CI-95 from train residual sigma, drift flag (last-24h mean vs training mean > 2 sigma), thin data (<48h) -> seeded baseline + note "données insuffisantes". GET /api/forecast returns 24 points {ts, yhat, lo95, hi95}; persisted to forecasts table; forecast.updated event.
- Strategy agent real: deterministic analyzers A1–A6 (docs 04 s5) on objection shares / funnel drop / payment failure rate, thresholds in code constants; n<20 sessions -> single "Données insuffisantes" rec; every rec carries evidence {numbers used} and rationale embeds them (numbers ⊆ evidence). GET /api/recommendations returns {items}; recommendation.created events.
- GET /api/kpis now includes audit_head (chain idx/hash) and restricted_mode=false.
- Seed (docs 04 s7): 300 customers cus_0001..0300 (seed(7), ~39% repeat), 8 sectors + sector_medians, 14 days hourly history (06–22h with daytime peak) -> 1324 sessions, 804 loans, payments, objections + sentiment on loans; make seed works via scripts/seed.py (also trains forecast + runs strategy). ml/train_forecast.py writes ml/forecast_meta.json (docs 07 named lgbm_forecast.txt — replaced by Ridge per doc 09 s4).

## Tests added (P4)
- tests/test_p4_analyst.py: test_kpis_exact (hand-computed fixture: interactions=2, conversion=0.5, fees=60, projected_interest=120.5, funnel {3,2,2,1,1,1,1}, payments 1/1/0, top_objection share 2/3, satisfaction 0.15), test_forecast_24_points (24 pts, lo<=yhat<=hi), test_strategy_insufficient_and_evidence (insufficient for n=0; A1 fires at share 9/12 with evidence numbers in rationale). Suite: 47 passed.

## Contract changes (P4, additive only)
- GET /api/forecast -> {generated_at, horizon_h, points[{ts,yhat,lo95,hi95}], drift, note?}
- GET /api/recommendations -> {items[{title_fr, rationale_fr, impact, evidence}]}
- kpis payload adds audit_head + restricted_mode; sessions.max_rank internal column (no API change).

## Decisions
- D-env: sandbox has Python 3.13.15 (spec asked 3.11). All libs installed fine; noted as environment deviation, code is 3.11-compatible (no 3.12+ syntax except `X | None` which is 3.10+).
- D-realfile: real Stripe client lives in `providers/real_stripe.py` (02 layout named it `stripe_client.py` for the interface; kept interface there, impl split). Backend-only change, contract unchanged.
- D-table: `eligibility_results` table name (typo fixed from initial migration).
- Spike recorded: native interrupts (02 §3 first option) — park/resume pattern NOT implemented.
- Bus: seq per session starting at 1; global gseq used for WS last_event_id (03 §3).
- Audit db is separate file `audit.db` (C12) with INSERT-only append API.

## Contract changes
- (none yet — 03 followed verbatim)

## Not done / stubs (honesty)
- security_fraud node is a P1 STUB (always APPROVE, degraded=true) — replaced in P2.
- analyst/strategy nodes are wired but minimal stubs — real logic in P4.
- Mock LLM extraction is keyword-level only (by design, docs 04 §8).
- Rate limiting: naive per-IP in-memory limiter on POST /api/sessions only (per docs 09 §4).
- Payment retry loop re-uses interrupt() sequentially (max_payment_retries); no separate retry API — by design for C2 topology.
