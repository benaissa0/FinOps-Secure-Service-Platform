# Project: Autonomous Micro-Credit Security Platform

Unified source tree for the hackathon application. It combines Backend-1 as the canonical FastAPI backend, microcredit as the bundled security control plane, and hackathon_techx as the Vite frontend.

The repository is source-only: generated builds, dependency directories, local databases, private keys, caches, and model binaries are excluded.

## Capabilities

### Prospect and advisor workflow

- Consent-first synthetic prospect sessions.
- French-first advisor conversation with offline mock mode.
- Optional OpenRouter advisor model for live conversation.
- Product catalogue for Micro-Activite, Equipement Artisan, and Tresorerie Express.
- Deterministic quote, installment schedule, total cost, and application fee.
- No LLM authority over money calculations or graph routing.

### Customer intelligence

- Structured borrower profile extraction.
- Objection taxonomy, sentiment, and intent extraction.
- Mock structured extraction for offline operation.
- Optional OpenRouter intelligence model with schema validation and fallback.

### Local agents

Eligibility, fraud/risk, payment, analyst, strategy, graph routing, guardrails, permissions, and audit controls remain local. The local agents retain their existing task-specific permissions and cannot be replaced by the external model provider.

### Human control

- Operator HITL approval before payment/disbursement.
- Separate operator and administrator credentials.
- Administrator quarantine review, approve/replay, deny/freeze, and timeout handling.
- 120-second fail-closed quarantine deadline.

### Security control plane

- Inbound request and backend-event monitoring.
- Registered `service` and `agent` security targets.
- Local/private target enforcement.
- BMODetector offensive scanning for individual or batched targets.
- Immediate capability revocation for suspicious sources and parties.
- Interception before a suspicious request reaches its handler.
- Source and party freezing after denial or timeout.
- Digital footprint capture and preliminary damage assessment.
- Encrypted append-only audit records using AES-GCM and RSA-OAEP.
- Standby security agent checking enabled targets.
- Optional normalized alert export to AiSOC.

## Architecture

```text
Vite frontend
      |
      v
FastAPI Backend-1
  |       |       |
  |       |       +--> OpenRouter adapter (advisor/intelligence only)
  |       +----------> Local agents, graph, DB, HITL, payments
  +------------------> Bundled microcredit security control plane
                              |
                              +--> traffic monitor and quarantine
                              +--> encrypted audit and revocation
                              +--> BMODetector adapter
                              +--> optional AiSOC alert receiver
```

Backend-1 is the only application entry point. The microcredit modules are bundled under `backend/app/integrations/microcredit/`.

## Repository layout

```text
Project/
  backend/
    app/
      agents/                 local advisor/intelligence/finance/security agents
      api/                    FastAPI routes
      control/                audit, containment, permissions, microcredit bridge
      core/                   state, events, policy, tokens
      db/                     SQLAlchemy models, repositories, seed
      graph/                  deterministic application graph
      guardrails/             PII, injection, and output controls
      integrations/microcredit/
                              bundled security monitor and BMO adapter
      providers/              mock and OpenRouter provider boundaries
  frontend/                   Vite React source
  docs/                       product and security contracts
  scripts/                    demo and seed tooling
```

## Quick start

### Backend

```bash
cd Project
python3 -m venv .venv
. .venv/bin/activate
pip install -r backend/requirements.txt
cp .env.example .env
export PYTHONPATH=backend
python3 -m uvicorn app.main:app --host 127.0.0.1 --port 8010
```

### Frontend

```bash
cd Project/frontend
npm install
npm run dev
```

Configure the frontend API base URL according to the existing Vite source.

## Configuration

Copy `.env.example` to `.env`. Never commit `.env`.

| Variable | Default | Purpose |
|---|---:|---|
| `APP_ENV` | `dev` | Runtime environment. |
| `LLM_MODE` | `mock` | Offline mock mode or live OpenRouter mode. |
| `PAYMENT_MODE` | `mock` | Mock payment or Stripe test mode. |
| `OPENROUTER_API_KEY` | empty | Provider secret, environment only. |
| `OPENROUTER_ADVISOR_MODEL` | free model | Advisor conversation model. |
| `OPENROUTER_INTELLIGENCE_MODEL` | free model | Structured intelligence model. |
| `OPENROUTER_TIMEOUT_S` | `12` | Provider timeout. |
| `OPERATOR_TOKEN` | demo placeholder | Operator/HITL access. Replace before deployment. |
| `ADMIN_TOKEN` | demo placeholder | Administrator access. Replace before deployment. |
| `ADMIN_OTP` | empty | Optional administrator second factor. |
| `BMO_ROOT` | empty | Authorized BMODetector checkout; empty disables scans. |
| `AISOC_ALERT_URL` | empty | Optional AiSOC alert receiver. |
| `AUDIT_DIR` | empty | Encrypted audit directory. |
| `SECURITY_STANDBY_INTERVAL_SECONDS` | `60` | Periodic target scan interval. |
| `QUARANTINE_TTL_SECONDS` | `120` | Quarantine response deadline. |

Only advisor conversation and customer-intelligence extraction use OpenRouter. Eligibility, fraud, payment, analyst, strategy, routing, security, and audit controls remain local.

## Security flow

```text
request/event
  -> monitor and redaction
  -> finding
  -> encrypted audit evidence
  -> immediate capability revocation
  -> request interception/quarantine
  -> admin approval, denial, or 120-second timeout
       approval: constrained replay to registered destination
       denial/timeout: freeze source and parties, terminate request
```

Suspicious requests are preserved for review rather than silently discarded. Evidence includes breach timestamp, source/target metadata, body hash, findings, and damage assessment.

## Security API surface

Operator endpoints use `Authorization: Bearer $OPERATOR_TOKEN`:

```text
POST /api/security/targets
GET  /api/security/targets
GET  /api/security/flux
POST /api/security/traffic
POST /api/security/scan
POST /api/security/scan/{target_id}
POST /api/security/scan-all
POST /api/security/export
```

Administrator endpoints use `Authorization: Bearer $ADMIN_TOKEN` and optional OTP:

```text
GET  /api/admin/quarantine
POST /api/admin/quarantine/{id}/approve
POST /api/admin/quarantine/{id}/deny
GET  /api/admin/standby
GET  /api/admin/audit
GET  /api/admin/audit/private-key
```

## Validation

Fast backend checks:

```bash
cd Project
PYTHONPATH=backend pytest -q backend/tests/test_config.py backend/tests/test_events.py
```

Complete backend suite:

```bash
PYTHONPATH=backend pytest -q
```

Frontend build:

```bash
cd frontend
npm install
npm run build
```

The repository declares `pytest-asyncio` and uses `asyncio_mode = auto` in `backend/pytest.ini` for async tests.

## Data and deployment boundaries

- Synthetic data only; no real customer, card, or identity data belongs in the repository.
- Stripe configuration is test-only; live keys are refused by configuration guards.
- Audit keys and encrypted audit logs stay outside Git.
- Runtime databases are ignored.
- BMODetector scans only authorized local/private targets.
- AiSOC export is explicit and reports `not_configured` when no receiver is supplied.

## Current limitations

This is a configured prototype. Runtime state and some security target state remain process-local until durable control-plane consolidation. The final consolidation must preserve local-agent permissions, quarantine behavior, encrypted audit policy, and BMODetector restrictions.

# FinGET - Powered By Ai

A Financial Graphical Expansive Toran.

## Frontend Features

- **Dark Theme & Glassmorphism System**: Radial glow mesh, backdrop filters, neon accents (purple `#7c3aed`, cyan `#06b6d4`, emerald `#10b981`, amber `#f59e0b`, crimson `#ef4444`).
- **Autonomous Multi-Agent Mesh**: Real-time status for 6 specialized agents (Sales, Customer Intel, Payment Escrow, Financial Analyst, Strategy DAG Router, Security Gateway).
- **Human Approval & Oversight Gate**: Interactive approval/rejection with risk score visualization (<50% green, 50-70% amber, >70% red) and pulsing alerts.
- **Zero-Trust Security Gateway**: Intercepts prompt injections, RBAC access violation logs, and cryptographic audit ledger.
- **Interactive Conversational Copilot**: Multi-agent chat interface with live streaming simulation.
- **Data Visualizations**: Recharts area conversion curves, daily revenue bar volume, and settlement distribution donut chart.
- **Fault-Tolerant & Offline-Ready**: Full high-fidelity mock data fallback and live heartbeat simulation if backend API or Socket.io relays are disconnected.

## Frontend Quickstart

```bash
cd frontend
npm install
npm run dev
```

The dashboard runs on `http://localhost:5173`.

### Demo Credentials

- **Username**: `admin`
- **Password**: `admin123`
