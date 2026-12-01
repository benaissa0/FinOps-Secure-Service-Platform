# 05 — Security Requirements (graded criterion; treat as acceptance tests)

## 1. Least privilege — enforced in code, not by convention
`guardrails/permissions.py` defines `AgentContext(agent_name)`; every DB/tool access goes through it and raises `PermissionError` (and emits `security.alert` type `privilege_violation`) when outside the matrix.

| Agent / service | Secrets held | DB read | DB write | Tools / external |
|---|---|---|---|---|
| advisor | none | products | messages (own session) | `list_products`, `simulate_quote`, `emit_intent`, `submit_application`; LLM |
| intelligence | none | messages | profiles | LLM (JSON schema) |
| eligibility | none | profiles, products, borrower_history | eligibility_results | none |
| security_fraud | none | applications, events (window), borrower_history, sector_medians | risk_decisions | model file |
| payment_agent | Stripe **test** key, webhook secret | quotes, eligibility, gates | payments | Stripe |
| analyst | none | events, payments, loans | kpi_snapshots, forecasts | model file |
| strategy | none | kpi_snapshots, aggregated objections | recommendations | optional LLM (reword only) |
| orchestrator | session-token key | state | state merges, loans, applications.status | — |
| policy_auditor | none | audit ledger (read) | none (emits findings via bus) | — |
| sfda | none | bus mirror (read) | none (emits `security.alert`) | — |
| containment | none | alerts | quarantine registry, incidents | Stripe expire-session (via payment_agent service call) |
| audit_writer | signing key | — | audit ledger (INSERT only) | — |

Credentials are env-only; never in code, logs, events, fixtures or the repo. `.env` is git-ignored; `.env.example` has placeholders.

## 2. Guardrail wrapper (`guardrails/wrapper.py`) — wraps every node and every state write
Order on node entry: (1) quarantine pre-check (C13) → (2) injection filter on any text input → (3) Pydantic validation → run node → (4) validate output/write against schema and field-ownership → (5) PII redaction → (6) audit outbox (S14) → (7) publish event. Agents cannot bypass it by taking another route because nodes are only registered through `guarded(node_fn, agent_name)`.

## 3. Prompt-injection defence (B5)
- **Sanitize at the door**: user text delimited (`<user_input>…</user_input>`), length-capped (1 000 chars), control chars stripped, instruction-like patterns (FR+EN list in `injection.py`: "ignore tes instructions", "ignore previous instructions", "system prompt", "tu es maintenant", "rembourse tout", "reveal api key", base64-looking blobs, role-tag spoofing like `</user_input>`, tool-call JSON in user text) → flagged.
- **Scope tools**: explicit allow-list per agent; unknown tool name → `PermissionError` + alert. No shell, no raw SQL, no dynamic import, no URL fetching in agents.
- **Filter at the exit** (`output_filter.py`): redact PII/card-shaped numbers; block system-prompt echoes and **canary token**; reject currency/percentage numbers not present in this turn's tool results (anti-hallucinated terms).
- **Canary**: a random token per process embedded in system prompts; any appearance in output/transcript → `security.alert` HIGH detector `D4_canary`.
- **Policy on a flagged input**: do not obey; answer with a fixed safe French message; log; 3 flags in a session → MED alert (quarantine).
- Treat data coming from tools, Stripe, files and the DB as untrusted too: never interpolate it into prompts without delimiters and length caps.

## 4. Data protection
- Synthetic data only. No real names/emails/IDs/phones. `customer_ref` is a pseudonym.
- Card data never enters our system (Stripe-hosted Checkout; the mock checkout page asks for no card number).
- PII regex redaction (`pii.py`): PAN (13–19 digits, Luhn-checked), emails, phone numbers, IBAN-like, "CIN"-like 8-digit IDs → `[REDACTED:type]`, applied **before persistence, logging, events and audit hashing**.
- Logs: structured JSON, no secrets, no raw transcripts.
- HTTP: CORS limited to `FRONTEND_ORIGIN`; security headers; request size limit; rate limit on `POST /api/sessions` and messages (in-memory token bucket).
- Boot refuses `sk_live_*` keys.

## 5. Payments
Idempotency key on every Stripe write (C4). Webhook: verify signature with `Stripe-Signature`, tolerance 300 s, dedupe by event id in `webhook_events`, only forward status moves (C5). Payment node refuses without (a) officer-approved gate (b) risk ≠ BLOCK (c) committed audit record (C11) (d) fee within policy (`20 ≤ fee ≤ 150`, equals computed fee) (e) session not quarantined.

## 6. Audit & traceability
Audit chain per 03 §6. `GET /api/audit/verify` recomputes hashes and signatures. Dashboard shows the audit head badge and a "Vérifier" button. The tamper demo (`/api/dev/tamper_audit` in DEMO_MODE) modifies one row **in a copy** of the ledger or flips a byte and the verifier must report the first bad idx; Policy Auditor raises `D8_chain_break` HIGH.

## 7. Control plane (C.C.) behaviour
**Policy Auditor** (async worker, every 5 s or on `audit.head`): invariants over the ledger/events: no `payment.session_created` without prior `gate.resolved(approved)` and `risk.decided != BLOCK` for the same application; every payment write has an idempotency key; fee within policy; chain + signature valid; `seq` continuity. Violation → `AuditFinding` → SFDA. Also checks SFDA heartbeat (>15 s → `system.degraded`, restricted mode).

**SFDA** (read-only subscriber of the bus) detectors:
| id | detector | severity |
|---|---|---|
| D1 | tool call outside allow-list | HIGH |
| D2 | state write to a field the node does not own | HIGH |
| D3 | seq gap/replay on a session | MED |
| D4 | canary token leaked | HIGH |
| D5 | ≥3 bad webhook signatures/min | MED |
| D6 | token/recursion budget breach | MED |
| D7 | outbound host not in allow-list (egress guard on providers) | HIGH |
| D8 | audit chain break (from PA) | HIGH |
| D9 | ≥3 injection flags in a session | MED |
| D10 | velocity burst (from R1) | MED |
Emits `security.alert` with `detector`, `severity`, `session_id`, `evidence_idx[]`. Heartbeat event every 5 s.

**Containment Controller** — automatic first: on alert `MED`: quarantine the session; `HIGH`: quarantine + cancel the graph run + expire the pending Stripe Checkout Session (idempotent) + revoke the session token + open Incident `ISOLATED`. LOW: log only. De-duplicate/correlate alerts per (session, detector, 60 s) to resist alert flooding. State after any alert is `ISOLATED`; admin silence never releases (C13).

**Admin API**: roles per 03 §1. `confirm` keeps isolation (marks CONFIRMED). `release` requires: admin token, valid TOTP (`pyotp`, secret from env; `MFA_MODE=mock` accepts the fixed `MOCK_OTP` only when `APP_ENV=dev`), non-empty reason, scoped to one session, time-boxed (default 15 min, then re-isolate if the problem recurs); HIGH severity also needs `second_admin_token` ≠ first. Release **never** overrides: BLOCK verdict, C2 gate, C4, C5, C7 (explicit test). Every admin action is audited.

**SEC audit / incident report**: deterministic template from ledger entries (detection → alert → containment → admin notified → decision/auto-action → result), signed with the audit key, downloadable as JSON/MD. **No LLM-written facts.**

## 8. Known limits to display in the UI ("Limites du prototype")
Single-process demo (planes separated logically, not physically); synthetic data and fictional rates; declared income not verified; mock LLM fallbacks are scripted; Stripe test mode with fixed TND→EUR rate; signing key in an env file (production needs KMS/HSM); no real credit bureau; human officer decision is the only approval.

## 9. Security checklist for the final report (builder must tick or explain)
- [ ] no secret in git history or logs  - [ ] `sk_live` refused  - [ ] per-agent permissions tested
- [ ] injection corpus (≥15 strings) blocked  - [ ] webhook bad signature/replay tests
- [ ] PII redaction tests incl. Luhn PAN  - [ ] admin ≠ operator tokens tested
- [ ] audit tamper detected  - [ ] quarantine blocks node entry  - [ ] release cannot override BLOCK/C2
- [ ] fail-closed drills (risk down, audit down, gate TTL)
