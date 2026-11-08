# 02 — Architecture

Based on "Agentic FinTech Platform v2 (control & audit plane)". Read this fully before P0. Names here are binding: use them verbatim in code, events and tests.

## 1. Planes
- **Data plane**: FastAPI app hosting a LangGraph `application_graph`, the 6 agents, guardrails, event bus.
- **Control plane (C.C. = Control Core)**: Audit Writer, Policy Auditor, SFDA, Containment Controller, Admin API. Read-only on the data plane; its only write path into it is `ContainmentCommand` (S19) which writes the quarantine registry.
- **Channels**: Next.js frontend (3 pages), optional OpenAI Realtime voice.

## 2. Roster
| Component | Class | Notes |
|---|---|---|
| Orchestrator / Supervisor | LangGraph StateGraph, **deterministic routing** | LLM never chooses the next node. (Deviation D3 from v2 "LLM router".) |
| Advisor (Voice Sales Agent) | LLM + tools | tools: `list_products`, `simulate_quote`, `emit_intent`, `submit_application`. No DB/payment access. |
| Customer Intelligence Agent | LLM → JSON schema | profile, objections, sentiment, intent; runs per turn, async |
| Eligibility Engine | deterministic service | not an LLM agent; reason codes |
| Security & Fraud Agent | rules R1–R5 + Isolation Forest | decision APPROVE/REVIEW/BLOCK |
| Payment Agent | deterministic | Stripe test Checkout + webhook; only agent holding a Stripe key |
| Financial Data Analyst | SQL + pandas + LightGBM | KPIs and 24h forecast |
| Business Strategy Agent | rules over aggregates (+ optional LLM wording) | ranked, evidence-cited recommendations |
| Guardrails | wrapper on every node and state write | PII redaction, injection filter, schema validation, quarantine pre-check, audit outbox |
| Error Router | deterministic | backoff x2, fallbacks, fail-closed |
| Event Bus | in-process + WS fan-out | envelope v1 |
| Audit Writer + Ledger | control plane | hash chain, Ed25519 |
| Policy Auditor (PA) | control plane, async | policy-as-code replay of the ledger |
| SFDA | control plane | read-only flux monitor |
| Containment Controller | control plane | automatic isolate, admin-confirmed |

Naming caution: "PA" in the diagram is the **Policy Auditor**; the spec's Payment Agent is `payment_agent`. In code always write the full module names.

## 3. Graph (`graph/build.py`)
Nodes: `ingress` → `intelligence` → `eligibility` → `security_fraud` → `hitl_gate` → `payment` → `await_payment` → `disburse_sim` → `analyst` → `strategy` → END. Side nodes: `decline_end`, `blocked_end`, `rejected_end`, `error_router`.

Edges (all conditional edges are pure functions of `CaseState`):
```
ingress -> intelligence -> eligibility
eligibility: DECLINE -> decline_end | RECOMMEND_APPROVE|REFER -> security_fraud
security_fraud: BLOCK -> blocked_end | APPROVE|REVIEW -> hitl_gate
hitl_gate (interrupt): approved -> payment | rejected/expired -> rejected_end
payment -> await_payment (interrupt, resumed by webhook) : succeeded -> disburse_sim | failed -> payment (retry<=2) else rejected_end
disburse_sim -> analyst -> strategy -> END
any node exception -> error_router -> (retry | fallback | END)
```
**C2 by topology**: `payment` has exactly one inbound edge (from `hitl_gate` approved). `hitl_gate` is reachable only from `security_fraud` with decision in {APPROVE, REVIEW}. A test inspects the compiled graph edges. `payment` also re-asserts at runtime (`risk.decision != BLOCK and gate.approved`), raising `PolicyViolation` otherwise.

HITL implementation: use LangGraph `interrupt()` + `Command(resume=...)` with a SQLite checkpointer **if the installed version supports it** (verify with the spike in P0). If not, use the park/resume pattern: persist state with status `AWAITING_OFFICER`, end the run, and start a continuation run from `hitl_gate` when the verdict arrives. Both must expose the same functions: `start_application(state)`, `resume_gate(gate_id, verdict)`, `resume_payment(payment_event)`.

Chat turns are **not** in the graph: they go through `AdvisorService.handle_message()` (guardrails → LLM with tools → output filter). The graph starts only on `submit_application`.

## 4. State (`core/state.py`)
`CaseState` (TypedDict + Pydantic models, see 03): `session_id, channel, locale, consent, transcript[<=20], profile, product_id, amount, term_months, quote, eligibility, risk, gate, payment, loan_status, events (additive), errors (additive), quarantined`.
Rules: one writer per field (table in 05); `events` and `errors` use `operator.add`; `payment.status` moves forward only (`pending -> succeeded|failed`); every write validated by Pydantic in the guardrail wrapper.

Loan status machine: `INQUIRY → PROFILED → QUOTED → ELIGIBILITY_DONE → RISK_CLEARED → AWAITING_OFFICER → APPROVED → PAYMENT_PENDING → PAID → DISBURSED_SIM`; terminals: `DECLINED, BLOCKED, REJECTED, EXPIRED, QUARANTINED, ABANDONED`. Invalid transitions raise.

## 5. Signals (S0–S20) mapped to code
| ID | Meaning | Implemented as |
|---|---|---|
| S0 | realtime/chat session | `/api/sessions`, chat or Realtime relay |
| S1 | DealIntentSignal | advisor tool `emit_intent` → `intent.detected` |
| S2 | RiskQuery | `security_fraud.assess(app, ctx)` call |
| S3 | RiskDecision | `risk.decided` event + state.risk |
| S4 | GateRequest | `gate.requested` |
| S5 | GateVerdict | `POST /api/hitl/{gate_id}/verdict` → `gate.resolved` |
| S6 | CheckoutCommand | `hitl_gate → payment` edge payload |
| S7 | CreateSession | Stripe Checkout Session create |
| S8 | PaymentEvent | Stripe webhook |
| S9 | PaymentStatus | `payment.*` events → advisor message to prospect |
| S10 | SaleClosed | `loan.disbursed_sim` |
| S11 | ForecastUpdate | `forecast.updated` |
| S12 | StateDelta | every event on the bus |
| S13 | ErrorSignal | `error.raised` → Error Router |
| S14 | AuditRecord | guardrail outbox → Audit Writer |
| S15 | FluxTap | read-only subscriber for SFDA |
| S16 | AuditFinding | Policy Auditor → SFDA |
| S17 | ThreatAlert | `security.alert` → Containment |
| S18 | AdminVerdict | admin API |
| S19 | ContainmentCommand | writes quarantine registry |
| S20 | ExternalSignal | optional exogenous feature feed (seeded replay default) |

## 6. Constraints C1–C15 (each needs an enforcing mechanism AND a test)
| ID | Guarantee | Enforcement | Test |
|---|---|---|---|
| C1 | chat/voice turn ≤1.2 s p95 (mock LLM) | no LLM hop in audio loop; output filter ≤50 ms | `test_latency_budget` (soft) |
| C2 | risk gate and officer approval precede payment | graph topology + runtime assert | `test_c2_topology`, `test_payment_refuses_without_approval` |
| C3 | risk decision ≤300 ms p95 | rules short-circuit ML; model loaded at boot | `test_risk_latency` |
| C4 | Stripe writes idempotent | `Idempotency-Key = sha256(session_id|application_id|fee_cents)` | `test_idempotency_replay` |
| C5 | webhooks authentic and fresh | HMAC verify, 5-min tolerance, dedupe by event id | `test_webhook_*` |
| C6 | fail-closed | risk down→BLOCK; gate TTL→reject; SFDA lost→restricted mode | `test_fail_closed_*` |
| C7 | no card data; PII redacted | Stripe-hosted page; regex redaction before persistence | `test_pii_redaction` |
| C8 | stable envelope; additive logs | envelope v1, `operator.add`, Pydantic | `test_event_envelope` |
| C9 | bounded runs | `recursion_limit=25`, token budget 30k/session, node timeouts | `test_budget_breach_parks_session` |
| C10 | ordered events and replay | monotonic `seq` per session, `Last-Event-ID`, `/api/events?since=` | `test_gap_fill` |
| C11 | audit tamper-evident; no audit, no money | hash chain + Ed25519; payment refuses if audit commit fails | `test_audit_tamper_detected`, `test_no_audit_no_payment` |
| C12 | control plane read-only on data plane | separate DB file/role; only write is quarantine registry | `test_control_plane_readonly` |
| C13 | containment fail-closed | quarantine checked at every node entry; default ISOLATED | `test_quarantine_blocks_node`, `test_admin_silence_keeps_isolation` |
| C14 | separation of duties | admin token ≠ operator token; TOTP on release; HIGH needs 2 admins; release cannot override C2/C4/C5/C7 or BLOCK | `test_admin_rbac`, `test_release_cannot_override` |
| C15 | external data untrusted | allow-list, schema/range/staleness gate, numeric only | `test_dq_gate` |

## 7. Latency budget (mock mode must meet the p95s; live is best effort)
chat turn orchestration ≤150 ms (excl. LLM) · guardrails ≤50 ms · risk ≤300 ms · Stripe session create ≤800 ms · event fan-out ≤50 ms · audit commit on payment ≤30 ms.

## 8. Error routing / degradation
| Failure | Action | User-visible |
|---|---|---|
| LLM timeout | retry x2 backoff, then scripted fallback reply | none/"un instant" |
| Realtime voice down | switch to text chat | banner |
| Risk model not loaded | rules-only; if rules also fail → BLOCK | polite refusal |
| Stripe 5xx/timeout | idempotent retry x2 → `payment.failed` | clean message |
| Webhook missing >90 s | REST poll Stripe (or mock store) and reconcile | none |
| Audit sink down | money-moving nodes refuse | polite refusal |
| SFDA heartbeat lost >15 s | **restricted mode**: every gate requires HITL (already) and new sessions banner | dashboard banner |
| Budget/recursion breach | park session, alert operator | operator takes over |
| Dashboard WS drop | reconnect + gap-fill by seq | tiles catch up |
Principle: no failure path ever widens authority.

## 9. Deviations from the v2 diagram (deliberate; keep)
- D1: SQLite (WAL) via SQLAlchemy + a separate `audit.db` instead of Redis+Postgres (fewer moving parts for an autonomous builder; repository layer keeps Postgres a URL change). Velocity counters are SQL window queries. Quarantine registry = table + in-memory cache invalidated on write.
- D2: Isolation Forest persisted with `joblib` (not ONNX); score calibrated by ECDF percentile (see 04).
- D3: Deterministic routing instead of LLM router.
- D4: Mock providers (`LLM_MODE=mock`, `PAYMENT_MODE=mock`, `VOICE_MODE=off`) are first-class so everything runs and tests offline.

## 10. Repository layout (create exactly this)
```
microcredit/
  AGENTS.md  PROGRESS.md  Makefile  docker-compose.yml  .env.example
  .openhands/microagents/repo.md
  docs/                      # these docs (read-only for the builder)
  backend/
    requirements.txt  pytest.ini
    app/
      main.py config.py
      core/    state.py events.py bus.py errors.py ids.py clock.py
      db/      models.py session.py repos.py seed.py
      agents/  advisor.py intelligence.py eligibility.py security_fraud.py payment.py analyst.py strategy.py
      graph/   build.py nodes.py routing.py runner.py
      guardrails/ pii.py injection.py wrapper.py quarantine.py permissions.py output_filter.py
      control/ audit_writer.py policy_auditor.py sfda.py containment.py admin.py
      providers/ llm.py mock_llm.py stripe_client.py mock_stripe.py realtime.py
      ml/      train_isoforest.py train_forecast.py features.py models/
      api/     sessions.py chat.py events.py ws.py hitl.py payments.py kpis.py admin.py realtime.py dev.py
    tests/
  frontend/  (Next.js 14 app router + Tailwind + Recharts)
  scripts/   seed.py demo_scenarios.py verify_audit.py
```
