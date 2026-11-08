# 07 — Build Plan (phases with exit gates)

> **The team has 4 hours, not 14. `docs/09_FOUR_HOUR_EDITION.md` is binding and overrides this file's scope, gates and timing. Use this file only for phase task detail.**

Rules: work one phase at a time. A phase is DONE only when its **gate commands pass**. After each phase: update `PROGRESS.md`, `git commit -m "P<n>: <title>"`. Do not start the next phase if a gate fails; fix first. If something in the docs is ambiguous, pick the simplest option consistent with docs, note it in `PROGRESS.md` under "Decisions", and continue. If a library API differs from what the docs assume, check the installed version (`pip show`, `python -c "help(...)"`), adapt, and note it.

Standard commands (create the Makefile in P0):
```
make install      # pip install -r backend/requirements.txt ; cd frontend && npm ci
make seed         # python scripts/seed.py (db, models, history)
make test         # pytest -q backend/tests
make run-backend  # uvicorn app.main:app --reload --port 8000  (from backend/)
make run-frontend # cd frontend && npm run dev
make e2e          # python scripts/demo_scenarios.py --check   (offline, mock mode)
make lint         # ruff check backend && (cd frontend && npm run lint)
```

## P0 — Scaffold, contracts, spikes  (docs: 02, 03)
Tasks
1. Create the repo layout (02 §10), `requirements.txt` (python 3.11: fastapi, uvicorn[standard], pydantic>=2, pydantic-settings, sqlalchemy>=2, langgraph, langgraph-checkpoint-sqlite, httpx, stripe, openai, scikit-learn, lightgbm, pandas, numpy, joblib, faker, cryptography, pyotp, pytest, pytest-asyncio, ruff), `.env.example`, `.gitignore` (`.env`, `*.db`, `*.key`, `models/*.joblib`? keep models committed only if small), `Makefile`.
2. `config.py` (Settings from env, with safe dev defaults and the `sk_live` boot refusal), `core/` (state models from 03 §4, errors, ids, clock with injectable time), `db/` (models for all tables in 02/03, session factory, repos), `core/bus.py` + `core/events.py` (envelope v1, per-session `seq`, global `gseq`, schema registry, in-process pub/sub, WS-ready async queue).
3. `providers/llm.py` interface + `mock_llm.py` skeleton; `providers/stripe_client.py` + `mock_stripe.py` interfaces.
4. **Spike** `backend/tests/test_spike_langgraph.py`: a 3-node graph with `interrupt()` and `Command(resume=...)` using the SQLite checkpointer. Record in `PROGRESS.md` whether native interrupts work; if not, implement park/resume (02 §3).
5. `GET /api/health`.
Gate: `make install && make test` green (spike, event bus seq ordering, envelope validation, config refuses `sk_live_`), `curl localhost:8000/api/health` returns ok.

## P1 — Core journey, deterministic, offline  (docs: 01, 02, 03, 04 §1-2,4,8)
Tasks
1. `eligibility.py`: `compute_quote`, eligibility rules E1–E6, reason codes FR. Unit tests with the test vector.
2. `mock_llm.py` scripted advisor; `advisor.py` (`AdvisorService.handle_message`) with the 4 tools; `intelligence.py` (keyword fallback + LLM JSON path stub).
3. `sessions` + `chat` + `status` API with session capability tokens.
4. `graph/` full graph with **stub** security (always APPROVE), real HITL gate (TTL, `HITL_TTL_S`), payment via `mock_stripe`, `await_payment`, `disburse_sim`; runner exposing `start_application`, `resume_gate`, `resume_payment`.
5. `payments.py` webhook endpoint using the **same** verification code path as real Stripe (HMAC with `MOCK_WEBHOOK_SECRET` in mock mode); dev endpoint `/api/dev/mock-payment/{session}`.
6. `hitl.py` endpoints; events emitted for each step.
Gate: `pytest backend/tests/test_journey.py` runs the full happy path via HTTP (session → chat slots → quote → yes → gate pending → operator approve → payment pending → mock pay → `DISBURSED_SIM`), plus decline path (DSR too high) and officer-reject path and gate-TTL-expiry path (use small TTL). `test_c2_topology` passes.

## P2 — Security & Fraud, guardrails  (docs: 04 §3, 05 §1-5)
Tasks
1. `ml/train_isoforest.py` + `features.py`; produce model + ECDF file; `security_fraud.py` with R1–R5 and IF percentile mapping; fail-closed behaviours.
2. `guardrails/`: `pii.py` (Luhn PAN etc.), `injection.py` (≥15-string corpus in `tests/injection_corpus.txt`), `output_filter.py` (numbers ⊆ tool results, canary), `permissions.py` (AgentContext matrix), `quarantine.py` (registry + cache), `wrapper.py` (`guarded()` applied to every node and service).
3. Replace the stub security node in the graph; wire advisor/intelligence through the wrapper.
Gate: tests for each rule R1–R5, IF scoring on normal vs anomalous vectors (anomaly percentile ≥0.99), risk latency p95 ≤300 ms, injection corpus all flagged and none obeyed, PII redaction (incl. Luhn), permission violations raise, quarantine blocks node entry, payment refuses without approval (`test_payment_refuses_without_approval`). `make e2e` scenario "injection" and "velocity" behave per 08.

## P3 — Audit & control plane  (docs: 03 §6, 05 §6-7)
Tasks
1. `control/audit_writer.py` (separate `audit.db`, INSERT-only API, Ed25519, key generated on first boot into `AUDIT_SIGNING_KEY_PATH` if absent in dev), wire guardrail outbox (S14) with synchronous commit on money-moving nodes (C11) and async otherwise.
2. `policy_auditor.py` (invariants), `sfda.py` (D1–D10, heartbeat), `containment.py` (auto-isolate, Stripe session expiry via payment service, token revocation, correlation/dedupe).
3. `admin.py` API: incidents, confirm, release (TOTP, reason, scoped, time-boxed, two-admin for HIGH, cannot override), report endpoint; `audit/head`, `audit/verify`; RBAC with separate tokens.
Gate: `test_audit_tamper_detected`, `test_no_audit_no_payment`, `test_control_plane_readonly`, `test_quarantine_blocks_node`, `test_admin_silence_keeps_isolation`, `test_admin_rbac`, `test_release_cannot_override`, SFDA detects each of D1,D2,D3,D4,D9 in unit tests, incident report is deterministic (same ledger → same bytes except signature timestamp).

## P4 — Analyst, Strategy, KPIs, seed data  (docs: 03 §5, 04 §5-7)
Tasks
1. `db/seed.py` + `scripts/seed.py` (14 days history, customers, sector medians, borrower history); `ml/train_forecast.py` producing `lgbm_forecast.txt` + `forecast_meta.json`.
2. `analyst.py` (SQL rollups + pandas cross-checks; KPI definitions exact per 03 §5; forecast with CI and drift; debounce), `strategy.py` (A1–A6 + insufficient-data rule), `kpis` API, S20 `dq_gate` with test.
Gate: KPI values on a seeded fixture equal hand-computed expected values in tests (`test_kpis_exact`); forecast returns 24 points with lo<yhat<hi; strategy emits evidence-cited recs from a crafted fixture and "données insuffisantes" for tiny n; numbers in recs ⊆ evidence.

## P5 — Frontend  (docs: 06)
Tasks: Next.js app per 06 (three pages, mock-checkout page), `lib/api|ws|types`, WS gap-fill, HITL countdown, admin console, limits panel.
Gate: `npm run build` and `npm run lint` pass; Playwright or a scripted smoke test (`frontend/tests/smoke.spec.ts` or a Python httpx+WS smoke) proves: advisor chat works against the running backend, operator page receives live events, HITL approve from the UI path works at API level. Manual checklist in `PROGRESS.md`.

## P6 — Real providers  (docs: 05 §5, 02 §8)
Tasks
1. `LLM_MODE=live`: OpenAI-compatible client (`LLM_BASE_URL`, `LLM_API_KEY`, models `LLM_MODEL_FAST`/`LLM_MODEL_REASON`), JSON-schema extraction, tool calling, timeouts, retries x2, fallback to mock on failure. Prompts live in `agents/prompts.py` (French), with delimiters and canary.
2. `PAYMENT_MODE=stripe`: Checkout Session (EUR cents via `TND_PER_EUR`), idempotency key, success/cancel URLs, real webhook endpoint with `stripe.Webhook.construct_event`, REST poll fallback after 90 s.
3. `VOICE_MODE=realtime` (**optional; do last; if the OpenAI Realtime API shape is uncertain or docs are unreachable, implement the stub + clear TODO and report, do not guess**): ephemeral session endpoint, tool relay with the same allow-list, text fallback.
Gate: all earlier tests still pass in mock mode; live-mode code is covered by unit tests with `httpx.MockTransport`/stubbed SDK; a documented manual check (`docs/` section in README) for real keys. Never request or write real keys.

## P7 — Hardening, drills, docs  (docs: 05 §9, 08)
Tasks: failure drills (risk model removed, audit sink failing, gate TTL, webhook missing, SFDA heartbeat lost, budget breach) as tests; rate limiting, security headers, request size limit; Docker Compose (backend, frontend), `README.md` (run, env, demo, limits); `scripts/verify_audit.py`; fill the security checklist.
Gate: `make test` green with coverage report ≥ 70 % on `app/`; `docker compose build` succeeds (if Docker available, else note); security checklist complete or explained.

## P8 — Demo polish  (docs: 08)
Tasks: `DEMO_MODE` dev endpoints, `scripts/demo_scenarios.py --check`, seeded personas, UI scenario menu, final README demo script, `PROGRESS.md` final report.
Gate: `make e2e` passes all five scenarios offline.

## Cut-lines if running out of budget (in this order)
1. Voice (P6.3)  2. S20 external feed  3. LLM reword in strategy  4. Docker  5. Frontend polish.
**Never cut**: C2, C4, C5, C6, C7, C11, C13, HITL, audit chain, injection shield, mock mode.
