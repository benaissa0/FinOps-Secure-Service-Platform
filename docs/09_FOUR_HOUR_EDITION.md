# 09 — FOUR-HOUR EDITION (binding; overrides 07 wherever they differ)

The real budget is **4 hours wall-clock** for build + integration + rehearsal. Docs 01–06 stay the contracts; this document says what to **cut, simplify and parallelise**. When 07 and 09 disagree, **09 wins**.

## 1. Principles
1. A working, demoable, secure vertical slice beats breadth. Every cut below is deliberate and is presented as "perspectives" in the pitch, not hidden.
2. **Mock-first**: everything runs offline with zero keys. Live providers only if time remains.
3. Two parallel build tracks over the frozen contracts (03 API, 06 UI): **Track A backend**, **Track B frontend**. The human runs **Track C** (pitch, rehearsal, keys) at the same time.
4. Feature freeze at **T+3:30**. After that: integration, bug fixes, rehearsal only.

## 2. Clock (T = moment you paste the first prompt)
| When | Track A — backend | Track B — frontend | Track C — human |
|---|---|---|---|
| T+0:00–0:25 | **P0** scaffold, contracts, spike | wait (or write static layout only) | create repo/pack, check keys, start pitch outline |
| T+0:25–1:15 | **P1** core journey (chat→graph→HITL→mock payment) | **P5a** scaffold + `/advisor` + `/mock-checkout` against the contract | review P0 output, start deck |
| T+1:15–2:00 | **P2** security & fraud + guardrails (lite) | **P5b** control tower panels (live events, KPIs placeholders, HITL queue) | pitch deck, architecture diagram v2 |
| T+2:00–2:35 | **P3** audit chain + control plane (lite) | **P5c** admin page, audit badge, limits panel | run review prompt on P3 |
| T+2:35–3:00 | **P4** KPIs, seed, strategy, forecast (lite) | wire real endpoints, fix contract drift | rehearsal #1 prep |
| T+3:00–3:30 | **P6 (optional)**: real Stripe test → then live LLM. Else polish & fix | polish, projector readability | rehearsal #1 |
| T+3:30–4:00 | **P7** integration, `make e2e` 3 scenarios, README | freeze, bug fixes | rehearsal #2, backup recording |

If Track A is behind at a checkpoint: **do not extend** the phase; apply the cuts in §4 and move on.

## 3. Scope that MUST be in (jury-critical)
- Agents wired in the happy path: Advisor, Customer Intelligence, Eligibility (service), Security & Fraud, Payment, Financial Data Analyst, Business Strategy, Supervisor (graph).
- HITL officer gate with TTL auto-reject; payment only after approval (C2 topology + runtime assert).
- Mock Stripe through the **same webhook verification path** (HMAC, dedupe, forward-only) (C5); idempotency key (C4).
- Fraud: rules R1, R2, R3, R4 + Isolation Forest (percentile mapping); fail-closed (C6).
- Prompt-injection shield + canary + live demo scenario; PII redaction (C7).
- Audit hash chain (+ Ed25519 signature) with verify endpoint and tamper demo (C11); no audit → no payment.
- SFDA (lite detectors) + automatic quarantine + admin console with separate token (C13, C14-lite).
- Dashboard with all 7 spec indicators + timeline + approval queue + audit badge + limits panel.
- Seeded data so the dashboard is alive at minute zero.

## 4. Cuts and simplifications (apply from the start, not "if late")
| Area | 4-hour version |
|---|---|
| Voice (Realtime) | **Cut.** Text chat only. Say "voice = next step" in the pitch. (Bonus B1 sacrificed knowingly.) |
| S20 external feed, C15, `dq_gate` | **Cut.** |
| Forecast model | `sklearn` **Ridge** on lag features instead of LightGBM; CI-95 from residual σ; 24 points; seeded baseline when data is thin. |
| Rules | R5 (loan stacking) **cut**; R1–R4 only. Eligibility E1–E6 kept (cheap). |
| Strategy | analyzers A1, A2, A3 + "données insuffisantes" only; no LLM rewording. |
| Policy Auditor | invariants: (a) payment requires approved gate + risk≠BLOCK, (b) chain valid. Run on demand + every 10 s. |
| SFDA detectors | D1 tool allow-list, D4 canary, D8 chain break, D9 injection count, D10 velocity. Others cut. Heartbeat + restricted-mode banner kept only if trivial. |
| Containment | quarantine session + void pending payment + revoke session token. No cancel-graph-run beyond marking `QUARANTINED`. |
| Admin | separate `ADMIN_TOKEN`, `MFA_MODE=mock` OTP, reason required, cannot override BLOCK/C2. Two-admin rule **cut**; time-boxing **cut** (document as limit). |
| C3/C1/C9 | no latency tests, no token budget; keep `recursion_limit=25` and per-call timeouts only. |
| C10 | `seq` + `GET /api/events?since=`; WS reconnect does gap-fill. No special tests beyond one. |
| Permissions matrix | implement for the **DB tables and tools** listed in 05 §1 via a simple dict + `AgentContext`; no extra audit of it. |
| Rate limiting, security headers | CORS + request size limit only; rate limit only on `POST /api/sessions`. |
| Tests | only the **must-pass list** below. No coverage target. No Docker. No lint gate (run `ruff` only if it is free). |
| Demo scenarios | **3**: (1) happy + price objection, (2) attack (injection + admin release refused + tamper), (3) fraud (velocity REVIEW + identity reuse BLOCK). Decline = Q&A backup. |
| Frontend | no session drawer; satisfaction = number + small bar; forecast = Recharts area; no responsive work beyond desktop/projector. |

## 5. Must-pass test list (the only gates)
`test_c2_topology`, `test_payment_refuses_without_approval`, `test_journey_happy`, `test_journey_decline`, `test_gate_ttl_expiry`, `test_quote_vector` (2000/12/0.16 → 181.46), `test_eligibility_features_clean`, `test_rules_r1_r4`, `test_isoforest_flags_anomaly`, `test_pii_redaction` (incl. Luhn), `test_injection_corpus` (≥15 strings), `test_webhook_signature_and_replay`, `test_idempotency_replay`, `test_audit_tamper_detected`, `test_no_audit_no_payment`, `test_quarantine_blocks_node`, `test_release_cannot_override`, `test_admin_rbac`, `test_kpis_exact`, `test_fail_closed_risk_down`.
Everything else is optional.

## 6. Phase gates (replace 07 gates)
- **P0** `make install && make test` (spike + bus + config) and `/api/health` OK. Record spike result.
- **P1** `test_journey_happy`, `test_journey_decline`, `test_gate_ttl_expiry`, `test_c2_topology`, `test_quote_vector`, `test_webhook_signature_and_replay`, `test_idempotency_replay`.
- **P2** `test_rules_r1_r4`, `test_isoforest_flags_anomaly`, `test_pii_redaction`, `test_injection_corpus`, `test_payment_refuses_without_approval`, `test_fail_closed_risk_down`, `test_eligibility_features_clean`.
- **P3** `test_audit_tamper_detected`, `test_no_audit_no_payment`, `test_quarantine_blocks_node`, `test_admin_rbac`, `test_release_cannot_override`.
- **P4** `test_kpis_exact`; forecast returns 24 points.
- **P5** `npm run build` passes; manual smoke: chat → quote → apply → officer approves in UI → mock pay → status "activé".
- **P6** (optional) real Stripe test payment works once, manually; live LLM extraction works once, manually; mock mode still green.
- **P7** `make test` green; `make e2e` (3 scenarios) green; README with run steps, demo script, limits.

## 7. Parallel-track rules (avoid collisions)
- Track A touches only `backend/`, `scripts/`, `Makefile`, `.env.example`; Track B touches only `frontend/`. `docs/` is read-only for both.
- Contract changes (endpoint/field) are written to `PROGRESS.md > Contract changes` by whoever changes them; the other track reads it before each session. Prefer **adding** fields over renaming.
- Use two OpenHands conversations on two checkouts (`git worktree` or two clones) merging into `main` at each phase end; Track B rebases before starting a phase.
- Track B develops against a tiny **mock server**: `frontend/mock-api.ts` (Next route handlers or `msw`) that serves the 03 contracts with canned data, switched by `NEXT_PUBLIC_USE_MOCK=1`, so it is never blocked on backend progress.

## 8. Human checklist (Track C)
Before T+0 (10 min): repo created, pack copied, OpenHands pointed at the GLM endpoint, Python 3.11 and Node 20 installed, `.env` created from `.env.example` (leave live keys empty), Stripe test keys and webhook CLI ready only if you want P6.
During: prepare the deck around the architecture diagram v2 + the demo script; write 5 Q&A answers (limits, security, why human in the loop, why deterministic decisions, what is simulated); record a backup video at T+3:30.
Run the **review prompt** (PHASE_PROMPTS) once after P3.

## 9. What to say about cuts (pitch honesty)
Voice, external signals, two-admin release and full latency SLOs are **designed (diagram + spec) but not built** in the 4 h window; every one is behind an interface or a flag. This is scored positively when stated plainly (the grid rewards presenting prototype limits).
