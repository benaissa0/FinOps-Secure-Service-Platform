# 01 — Product Spec: "Conseiller Micro-Crédit Autonome"

Hackathon: TechX ENIT x ENICarthage 2026-2027, "The Autonomous FinTech Team". 14-hour prototype, jury demo.
Everything here is a **simulation** on **synthetic data**. No real credit is granted, no real payment is made.

## 1. Niche (and the two logic fixes made to it)

**Product**: an autonomous team of AI agents that advises micro-entrepreneurs (artisans, small shops, street vendors) on micro-credit: it presents products, understands needs and objections, pre-qualifies the borrower with explainable rules, screens for fraud, gets a **human loan officer** to validate, then runs a **sandbox** payment of the application fee, and finally analyses results and recommends improvements.

Fix 1 — **payment semantics.** Stripe cannot disburse loans and charging a fee *before* approval is the classic "advance-fee loan scam" pattern. So: the Stripe test-mode payment is the **frais de dossier**, and it can only be created **after the officer approves** (enforced by graph topology, constraint C2). Disbursement is a *simulated* status change after payment success.

Fix 2 — **two different gates.** Credit eligibility (can this person afford it?) is deterministic and explainable; fraud/risk (is this application suspicious?) is rules + Isolation Forest. They are separate services with separate reason codes. A human officer is the only one who can approve.

Language: the advisor speaks **French by default** (English on request). Currency shown in **TND**. Stripe test charges are converted to EUR at a fixed configured rate (`TND_PER_EUR`) because Stripe test mode does not support TND; the UI labels this clearly as a simulation.

## 2. Personas
- **Prospect** (informed, consenting volunteer or scripted simulation): micro-entrepreneur asking for a loan, via chat or voice.
- **Loan Officer / Operator**: approves or rejects on the dashboard (HITL).
- **Security Admin**: confirms or releases containment incidents (distinct role from the officer).
- **Jury**: watches the control tower.

## 3. Journey (happy path)
1. Prospect opens `/advisor`, sees disclaimer and gives consent. Session created.
2. Advisor presents the 3 products, asks activity / purpose / amount / term / declared monthly income, expenses, existing debt payments.
3. Customer Intelligence Agent extracts a structured profile, objections and sentiment from the transcript.
4. Advisor shows a **quote** computed by a deterministic tool (never by the LLM), and handles objections using catalogue facts only.
5. Prospect says yes → advisor calls `submit_application` → orchestrator graph starts.
6. Eligibility Engine → decision + reason codes + schedule.
7. Security & Fraud Agent → APPROVE / REVIEW / BLOCK.
8. HITL gate: the officer sees profile, quote, eligibility reasons, risk reasons, and approves/rejects (TTL then auto-reject).
9. Payment Agent creates a Stripe test Checkout Session for the fee; prospect pays with a test card (or mock page); webhook confirms.
10. Loan status becomes `DISBURSED_SIM`. Analyst updates KPIs and forecast; Strategy Agent emits recommendations.
11. Every step is audit-chained and visible live on the dashboard.

## 4. Scope
**In (must)**: 6 spec agents + supervisor + control plane (see 02), chat channel, Stripe sandbox (mock + real), HITL, fraud rules + Isolation Forest, prompt-injection shield with live demo, forecast, dashboard with all spec indicators, audit chain, admin console, synthetic seed data, tests, docker compose.
**In (should)**: voice via OpenAI Realtime (behind a flag, text fallback always works).
**Out**: real KYC, real credit bureau, real money, user accounts/registration, multi-tenant, mobile app, any real PII.

## 5. Products (fictional, illustrative; seed in DB)
| id | name_fr | amount TND | term months | APR | purpose |
|---|---|---|---|---|---|
| MA | Micro-Activité | 500–5 000 | 6–24 | 16 % | working capital, stock |
| EA | Équipement Artisan | 2 000–15 000 | 12–36 | 14 % | tools, machines |
| TE | Trésorerie Express | 300–2 000 | 3–9 | 19 % | short cash-flow gaps |

Application fee (frais de dossier): `max(20, min(150, round(1% of amount)))` TND, paid after approval.
Do not claim these rates reflect real Tunisian regulation.

## 6. Mapping to the cahier des charges
| Spec requirement | Where it lives |
|---|---|
| Agent 1 Voice Sales | `agents/advisor.py` (Conseiller) |
| Agent 2 Customer Intelligence | `agents/intelligence.py` |
| Agent 3 Payment | `agents/payment.py` |
| Agent 4 Financial Data Analyst | `agents/analyst.py` |
| Agent 5 Business Strategy | `agents/strategy.py` |
| Agent 6 Security & Fraud | `agents/security_fraud.py` |
| Orchestration, context sharing, error handling | `graph/`, `core/state.py`, Error Router |
| Min. 3 interconnected agents (4+ = superior) | all 6 wired in the happy path |
| Dashboard indicators (7 listed) | see 06 UI spec, table "Spec indicators" |
| Least privilege | 05 security, per-agent DB/tool scopes |
| No secrets / no real card data | Stripe-hosted page, `.env`, redaction |
| Consultable logs | audit chain + timeline |
| Prompt injection | shield + live demo scenario |
| Human validation before sensitive action | HITL gate; no payment without officer approval |
| Present prototype limits | "Limites du prototype" panel |
| Bonuses: voice, sentiment, sandbox API, fraud ML, injection, HITL, forecast, live dashboard | all eight mapped in 08 |

## 7. Responsible-lending rules (also jury material)
- Disclaimer at session start; explicit consent checkbox; "simulation, no real commitment".
- Eligibility uses only: amount, term, declared income/expenses/debt payments, activity seniority, borrower history. **Never** gender, religion, nationality, region, age, name. A test asserts the feature list.
- Every decline/refer has human-readable reason codes (FR) that the advisor can explain.
- The advisor must only quote numbers returned by tools. An output filter rejects replies with currency amounts or percentages not present in tool results of the same turn.
- Final decision is always a human's.

## 8. Success criteria
1. `make test` green; `make e2e` runs the 3 demo scenarios offline (mock mode) without keys.
2. Live: Stripe test payment completes end-to-end with a real test webhook.
3. Dashboard shows every spec indicator updating live.
4. Injection attempt visibly fails; velocity spike freezes a session; audit tamper is detected.
