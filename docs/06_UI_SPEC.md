# 06 — UI Spec (Next.js 14 app router, TypeScript, Tailwind, Recharts)

Keep it simple and robust: no UI library beyond Tailwind + Recharts. French labels. Light theme, clean, "jury-grade" legible on a projector (large type). Env: `NEXT_PUBLIC_API_URL`, `NEXT_PUBLIC_WS_URL`. Operator/admin tokens are entered once in a small login box and kept in `sessionStorage` (demo auth; state this limit in the UI panel).

## Pages
### `/advisor` — prospect (chat, voice optional)
- Disclaimer + consent checkbox before anything (calls `POST /api/sessions`).
- Chat window (messages, typing state), quote card when `quote` is returned (installment, total cost, fee, collapsible schedule), status banner from `/status` (polled every 2 s after application submitted): "En attente de validation du conseiller", "Paiement des frais de dossier" with the `checkout_url` button, "Dossier activé (simulation)".
- Voice button (only if `VOICE_MODE` available: `/api/realtime/session` ≠ 503) with a visible "mode texte" fallback and degraded banner.
- Footer text: "Simulation — aucune somme réelle, aucune décision réelle".
- `/mock-checkout/[id]`: only when `PAYMENT_MODE=mock`: shows fee and two buttons (Payer / Échouer) calling the dev endpoint. **No card fields.**

### `/` — Control Tower (operator)
Grid of panels (live via WS `/ws/events`, dedupe by `gseq`, on reconnect call `/api/events?since=` first and render only after gap-fill):
| Panel | Content | Spec indicator covered |
|---|---|---|
| KPI row | interactions, interested prospects, conversion rate, revenue simulated (fees + projected interest, "simulé") | calls/interactions, interested, conversion, simulated revenue |
| Objections | top objections bar list | main objections |
| Payment funnel | succeeded / failed / pending counters + funnel steps | payments status |
| Satisfaction | sentiment gauge + n | satisfaction/feedback |
| Security | alert count, by type, last alerts with severity chips, quarantine banner, restricted-mode banner | alerts + suspect event types |
| Approval queue (HITL) | cards: applicant summary, eligibility reasons, risk reasons, amount, **countdown to TTL**, Approuver / Rejeter | human validation |
| Strategy | ranked recommendations with evidence chips | recommendations |
| Forecast | line chart yhat with CI-95 band, drift badge, "baseline seeded" note | forecast |
| Timeline | live event feed (type, session, seq), filter by session, click opens the audit record | live history |
| Audit | head badge (idx + short hash), "Vérifier la chaîne" button → ok/KO with first bad idx | traceability |
| Limites du prototype | static list from 05 §8 | transparency |
Also a session drill-down drawer (transcript redacted, profile, quote, decisions).

### `/admin` — Security Admin console
Token login (admin). Incident list (severity, detector, status, session, actions applied), evidence links to audit idx, buttons **Confirmer** and **Libérer** (modal: reason, OTP, second admin token if HIGH), download incident report. Clear red "ISOLATED" state. A line states "Admin ≠ Opérateur".

## Components & conventions
- `lib/api.ts` (typed fetch with error handling), `lib/ws.ts` (reconnect with backoff, gap-fill), `lib/types.ts` mirroring 03 models.
- Never render raw HTML from the backend (React escaping only); no `dangerouslySetInnerHTML`.
- Accessibility basics: labels, focus states, contrast; responsive down to tablet.
- Loading/empty/error states on every panel; stale data shown as stale (grey + "déconnecté").
- Demo helper (visible only if `NEXT_PUBLIC_DEMO=1`): a small "Scénarios" menu on `/` calling `/api/dev/*` (see 08).
