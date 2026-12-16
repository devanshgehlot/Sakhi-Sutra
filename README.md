# Sakhi Sutra

Sakhi Sutra is a controlled SHG order-workflow prototype. It connects buyer order proposals, leader review, team allocation, worker voice/text updates, recovery suggestions, settlement calculations, and a buyer milestone portal. Use synthetic/staging records only; it is not a production payroll or payment processor.

## Product pieces

- **FastAPI (`app/`)** is the source of truth for orders, members/PIN hashes, assignments, work entries, disputes, quotes, cash flow, recovery, settlement, payment status, privacy requests, exports, and audit ledger.
- **Leader dashboard (`dashboard/`)** is a public static site. Leaders sign in with credentials verified by FastAPI; the browser receives a short-lived signed session and never needs the service API key. The dashboard includes Requests inbox, Buyer orders, Disputes, Members & PINs, Quote, Cash flow, Rules vote, Allocation, Quality checks, Call log, Order health, Settlement, Payments, and Privacy requests.
- **Worker app (`/worker`)** is an installable PWA with voice and text chat to a Lyzr Voice Agent over WebRTC. It is not a native APK or a dialable PSTN phone service.
- **Buyer portals** are private capability links hosted by the Next.js worker service. `/buyer/new/<token>` submits a new proposed order for leader review; `/buyer/<token>` is for milestones on an existing order, such as sample approval and delivery confirmation.
- **Lyzr Recovery Agent** ranks and explains backend-computed recovery simulations. It cannot approve or execute options.

## End-to-end workflow

1. A buyer opens their private new-order link and submits item, quantity, requested deadline, optional offer, and a note. This is a proposal, not an accepted order or contract.
2. The leader reviews it in **Buyer orders**. The leader can accept it as a draft order or send a negotiation message and optional counter-offer. The buyer can accept that counter into a draft or reply with a counter-offer; the leader can then accept it into a draft or negotiate again. The group then reviews costing, quote, and terms.
3. The group reviews cash flow, votes on rules, and proposes/approves team allocation.
4. Workers use the PWA or an authorized channel to ask for their own allocation, submit hours or team counts, request callbacks, or raise disputes. Voice access requires consent and member verification; protected calls require the verified voice session. Hours/counts remain pending until leader review.
5. The leader reviews submissions, resolves disputes after agreeing an outcome with the member, records quality samples, and reviews recovery proposals.
6. After rules are locked, the leader drafts and approves a settlement. The dashboard can show each approved worker amount due and track manual payment progress (`approved` -> `payment initiated` -> `paid confirmed`). Sakhi Sutra does not transfer funds.
7. For an accepted order, the buyer can use the existing-order milestone portal to review a sample and confirm delivery. The app records these confirmations but cannot verify physical delivery.

## Agentic AI

- **Voice assistant:** Lyzr conducts the worker interaction and calls Sakhi Sutra voice tools. The backend owns identity/session checks, consent state, validation, and records; the assistant must not invent data. The backend supports the `my_allocation` message topic, but the staging Lyzr `get_message` tool schema and agent prompt must include it for workers to use it conversationally.
- **Recovery suggestions:** deterministic Python code computes risk and simulates options. Lyzr ranks/explains those exact results; backend validation and leader approval are required before workflow changes.

Pricing, cash flow, targets, risk, payouts, and settlement are deterministic backend calculations, not LLM decisions.

## Run locally

Use Python 3.12 or newer. From the repository root in PowerShell:

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
py -m pip install -r requirements.txt
Copy-Item .env.example .env
uvicorn app.main:app --reload
```

Set local secrets in `.env` before use. API docs are at `http://127.0.0.1:8000/docs`. For the static leader dashboard, use another PowerShell window:

```powershell
Set-Location "D:\Coding god\Sakhi_Sutra\dashboard"
python -m http.server 8080 --bind 127.0.0.1
```

Add `http://127.0.0.1:8080` to `SAKHI_CORS_ORIGINS`. Configure `SAKHI_LEADER_USERNAME` and `SAKHI_LEADER_PASSWORD` on the API, then visit `http://127.0.0.1:8080`. The Next.js worker/buyer app uses root `package.json`; see [worker PWA setup](docs/worker-voice-pwa.md).

## Render deployment and buyer intake

Render blueprints are `render-staging.yaml`, `render-dashboard.yaml`, and `render-worker.yaml`; auto-deploy is disabled, so deploy manually after merging. Use separate staging service/database and do not use real worker data.

For a buyer new-order link, configure `SAKHI_BUYER_ORDER_INTAKE_TOKENS` on the FastAPI service as a private JSON map of a random link token to buyer display name. On the Next.js worker service configure `SAKHI_API_BASE`, the matching service's `SAKHI_API_KEY` as a server-side secret, and `NEXT_PUBLIC_USE_MOCK=false`. The buyer link is `https://<worker-service-host>/buyer/new/<token>`. For existing-order milestone links, separately set `SAKHI_BUYER_LINKS` on the worker service. Full setup is in [buyer portal deployment](docs/buyer-portal-deployment.md). Never use a `NEXT_PUBLIC_*` variable for a secret.

## Scope and limitations

- Payment entries only record that a leader started or completed an external transfer. No bank, UPI, or payment-provider integration exists.
- Worker allocation is returned only for the verified member; configure `my_allocation` in the Lyzr tool/agent before relying on voice access.
- The PWA uses WebRTC, not an APK, PSTN number, DTMF, or Pipeline-mode voice.
- Quality checks are entered/reviewed by a leader; automated photo defect detection is not implemented.
- Privacy controls are prototype safeguards, not a DPDP compliance certification. Erasure is partial and does not control backups or Lyzr-held data; get legal/privacy review before real data use.
- Voice and Recovery evaluations are team-reported unless case-specific evidence is attached. No SHG participant validation should be claimed without documented field feedback.

## Documentation

Start with the [project documentation index](docs/PROJECT_DOCUMENTATION_INDEX.md) for a map of project, deployment, API, evaluation, privacy, and runbook material. Also see [project status](docs/PROJECT_STATUS_AND_NEXT_STEPS.md), [prototype closeout](docs/prototype-closeout-status.md), and [privacy/data handling](docs/privacy-and-data-handling.md).
