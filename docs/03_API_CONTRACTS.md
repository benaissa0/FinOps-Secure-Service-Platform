# 03 — API & Data Contracts

All JSON, UTF-8. Errors: `{ "error": {"code": "...", "message": "..."} }` with proper HTTP status. Never leak stack traces.

## 1. Auth
| Role | Credential | Used for |
|---|---|---|
| prospect | session capability token (`Authorization: Bearer <session_token>`, HMAC-signed, bound to `session_id`, TTL 30 min, revocable) | `/api/sessions/*` |
| operator | `Authorization: Bearer $OPERATOR_TOKEN` | events WS, KPIs, HITL |
| security_admin | `Authorization: Bearer $ADMIN_TOKEN` (+ `otp` for release) | `/api/admin/*`, `/api/audit/*` |
| stripe | `Stripe-Signature` header | `/api/webhooks/stripe` |
Operator token must NOT work on admin routes and vice versa. Constant-time comparison. Tokens come from env only.

## 2. REST endpoints
| Method & path | Auth | Request → Response |
|---|---|---|
| `POST /api/sessions` | none (rate-limited) | `{channel:"chat"\|"voice", locale:"fr"\|"en", consent:true}` → `{session_id, session_token, disclaimer_fr}`; 400 if consent false |
| `POST /api/sessions/{id}/messages` | prospect | `{text}` → `{reply, intent?, quote?, application_id?}` |
| `GET /api/sessions/{id}/status` | prospect | `{loan_status, checkout_url?, message_fr}` |
| `POST /api/realtime/session` | prospect | → `{client_secret, expires_at}`; 503 `voice_unavailable` when `VOICE_MODE=off` |
| `POST /api/realtime/tool` | prospect | `{name, args}` → tool result (same allow-list as chat) |
| `GET /api/events?since=<seq>&session_id=<id?>&limit=` | operator | `{events:[Envelope]}` |
| `WS /ws/events?last_event_id=<seq>` | operator (query `token=`) | stream of Envelope |
| `GET /api/kpis` | operator | KPI object (section 4) |
| `GET /api/forecast` | operator | `{generated_at, horizon_h:24, points:[{ts,yhat,lo95,hi95}], drift:bool, note?}` |
| `GET /api/recommendations` | operator | `{items:[Recommendation]}` |
| `GET /api/hitl/pending` | operator | `{gates:[GateRequest]}` |
| `POST /api/hitl/{gate_id}/verdict` | operator | `{approved:bool, reason?}` → `{status}`; 409 if resolved/expired |
| `POST /api/webhooks/stripe` | stripe | raw body; verify signature; 200 quickly, 400 bad sig, 401 stale |
| `GET /api/admin/incidents` | admin | `{incidents:[Incident]}` |
| `POST /api/admin/incidents/{id}/confirm` | admin | `{reason?}` → incident |
| `POST /api/admin/incidents/{id}/release` | admin | `{reason, otp, second_admin_token?}` → incident; 403 if rule C14 forbids |
| `GET /api/admin/incidents/{id}/report` | admin | signed JSON incident report (and `?format=md`) |
| `GET /api/audit/head` | admin or operator | `{idx, hash, ts}` |
| `GET /api/audit/verify` | admin | `{ok:bool, checked:int, first_bad_idx?}` |
| `GET /api/health` | none | `{status, components:{db,audit,ml,llm_mode,payment_mode,sfda_heartbeat_age_s}}` |
| `POST /api/dev/*` | `DEMO_MODE=true` AND operator | see 08; returns 404 when demo mode is off |

## 3. Event envelope v1 (C8, C10)
```json
{ "v": 1, "seq": 42, "ts": "2026-11-08T14:03:11.482Z",
  "type": "payment.succeeded", "session_id": "sess_7f3a",
  "payload": { } }
```
`seq` is monotonic **per session** (and a global `gseq` is kept internally for the WS stream; the WS uses `gseq` as `last_event_id`). Types are dotted-lowercase; payload schema registered per type and validated at publish time.

Registered types: `session.created, message.user, message.assistant, intent.detected, profile.updated, quote.issued, application.submitted, eligibility.completed, risk.decided, gate.requested, gate.resolved, payment.session_created, payment.succeeded, payment.failed, payment.pending_timeout, loan.disbursed_sim, kpi.updated, forecast.updated, recommendation.created, security.alert, containment.applied, admin.verdict, audit.head, error.raised, system.degraded`.
`message.*` payloads carry **redacted** text only.

## 4. Core Pydantic models (put in `core/state.py`; `model_config = ConfigDict(extra="forbid")`)
```python
class BorrowerProfile(BaseModel):
    activity: str | None; purpose: str | None
    amount_requested: int | None            # TND
    term_months: int | None
    monthly_income: int | None; monthly_expenses: int | None; existing_debt_payments: int | None
    activity_months: int | None
    customer_ref: str                        # synthetic pseudonym, never a real id
    email_domain: str | None
    objections: list[str] = []               # taxonomy in 04
    sentiment: float | None                  # -1..1
    intent: Literal["browsing","comparing","ready","walking_away"] | None
    degraded: bool = False

class Quote(BaseModel):
    product_id: Literal["MA","EA","TE"]; amount: int; term_months: int
    apr: float; installment: float; total_cost: float; fee: int
    schedule: list[ScheduleRow]              # n rows: k, due_in_months, principal, interest, balance
    issued_at: datetime; ttl_s: int = 600

class EligibilityResult(BaseModel):
    decision: Literal["RECOMMEND_APPROVE","REFER","DECLINE"]
    dsr: float; reason_codes: list[str]; reasons_fr: list[str]; features_used: list[str]

class RiskDecision(BaseModel):
    decision: Literal["APPROVE","REVIEW","BLOCK"]
    rules_hit: list[str]; if_percentile: float | None; reasons: list[str]; degraded: bool = False

class GateRequest(BaseModel):
    gate_id: str; session_id: str; application_id: str
    reasons: list[str]; summary: dict; deadline_ts: datetime; status: Literal["pending","approved","rejected","expired"]

class PaymentRecord(BaseModel):
    status: Literal["none","pending","succeeded","failed"]
    stripe_session_id: str | None; checkout_url: str | None
    fee_tnd: int; fee_eur_cents: int; idem_key: str; attempts: int = 0
    last_event_id: str | None

class Envelope(BaseModel): v: int = 1; seq: int; ts: datetime; type: str; session_id: str | None; payload: dict
class Recommendation(BaseModel):
    id: str; title_fr: str; rationale_fr: str; impact: Literal["low","medium","high"]
    evidence: list[dict]                      # e.g. {"metric":"objection_share","name":"mensualite_trop_haute","value":0.34,"n":120}
class Incident(BaseModel):
    id: str; session_id: str | None; detector: str; severity: Literal["LOW","MED","HIGH"]
    status: Literal["ISOLATED","CONFIRMED","RELEASED"]; evidence_idx: list[int]; opened_at: datetime; actions: list[str]
```

## 5. KPI object (`GET /api/kpis`)
```json
{ "interactions": 0, "interested": 0, "conversion_rate": 0.0,
  "top_objections": [{"name":"...","count":0,"share":0.0}],
  "payments": {"succeeded":0,"failed":0,"pending":0},
  "revenue_simulated_tnd": {"fees":0,"projected_interest":0,"total":0},
  "satisfaction": {"avg_sentiment":0.0,"n":0},
  "security": {"alerts_total":0,"by_type":{"velocity":0,"injection":0,"identity_reuse":0}},
  "funnel": {"sessions":0,"profiled":0,"quoted":0,"eligible":0,"approved":0,"paid":0,"disbursed_sim":0},
  "audit_head": {"idx":0,"hash":"..."}, "restricted_mode": false }
```
Definitions: interaction = session with ≥1 user message; interested = session with intent ∈ {ready, comparing} OR a quote issued; conversion = `DISBURSED_SIM` / interactions; revenue_simulated = Σ fees of PAID loans + Σ projected total interest of `DISBURSED_SIM` loans (always labelled "simulé / projeté").

## 6. Audit record (S14)
`{idx:int, ts:iso, actor:str, action:str, session_id:str|null, in_hash:hex, out_hash:hex, prev_hash:hex, sig:base64}`
- `hash = sha256(canonical_json({idx,ts,actor,action,session_id,in_hash,out_hash,prev_hash}))`, canonical = `json.dumps(sort_keys=True, separators=(",",":"), ensure_ascii=False)`.
- `sig = Ed25519(hash)`; genesis `prev_hash = "0"*64`.
- `in_hash/out_hash` = sha256 of the **redacted** canonical input/output (never raw PII).
- The Audit Writer exposes only `append(record_without_chain)`; no update/delete anywhere in code or DB role.

## 7. Webhook payload handling
Handle only `checkout.session.completed` and `payment_intent.payment_failed` (and `checkout.session.expired` → failed). Match by `metadata.session_id`/`application_id`. Dedupe by `event.id` in table `webhook_events`. Out-of-order or replayed events never move status backwards.
