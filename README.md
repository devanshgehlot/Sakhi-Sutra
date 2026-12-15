# Sakhi Sutra

Sakhi Sutra is a prototype that helps a self-help group (SHG) organize a buyer order, coordinate workshop teams, track work and quality, review member requests, and prepare transparent settlement records. It is built for a controlled demonstration with synthetic or demo data; it is not a payment processor or a production system for real worker records.

## What is in the prototype

- **FastAPI backend (`app/`)** — order state, members and PINs, team allocation, counts, hours, quality checks, disputes, recovery proposals, ledger, cash flow, settlement, exports, and authenticated voice endpoints. It is the source of truth for calculations and persisted workflow state.
- **Leader dashboard (`dashboard/`)** — public static site with password-based leader sign-in. It loads orders after login and provides Requests inbox, Disputes, Members & PINs, Quote, Cash flow, Rules vote, Allocation, Quality checks, Call log, Order health, and Settlement. The service API key stays on the backend; the browser receives a short-lived signed leader session.
- **Worker voice app (`/worker`)** — installable web app (PWA) that connects to the configured Lyzr Voice Agent using WebRTC and also supports text chat. With staging configured, worker submissions are written to the same backend and appear in the leader’s Requests inbox or Disputes page. This is not a native APK or a dialable PSTN phone number.
- **Member privacy controls** — separate PIN-authenticated data copy (viewable and downloadable to the member's device) and requests for correction, voice withdrawal, erasure review, and grievance. Leaders review requests in the dashboard. An optional `SAKHI_PRIVACY_CONTACT` can display the organization's approved privacy contact in the worker app. Erasure currently performs partial redaction; it does not erase historical ledger links, backups, or provider-held data.
- **Buyer portal (Next.js app)** — a private-token link shows order-level progress and price and supports sample approval and delivery confirmation. It does not expose individual member records.
- **Lyzr Recovery Agent** — an optional backend integration that receives backend-computed shortfall and simulated recovery options, ranks and explains them, and returns a proposal for leader review. It cannot approve or execute an option.

## Main workflow

1. The leader signs in and selects an order. Leader credentials are checked by the API; the service API key is never entered into the dashboard.
2. The group reviews the quote and cash-flow implications, votes on rules, and proposes/approves team allocation.
3. Workers use the voice app or another authorized path to submit hours/counts, request callbacks, or raise disputes. Voice requires consent followed by member verification; protected calls use the verified session. Submitted hours and counts remain pending until the leader reviews them.
4. The leader reviews requests, resolves disputes after agreeing an outcome with the member, records quality samples, and responds to recovery proposals where needed.
5. The leader can draft and approve a settlement after rules are locked, then download PDF/Excel reports. Payout values are calculations only; no funds are transferred.
6. The buyer uses the private portal link to review the sample and confirm delivery. These milestones are recorded in the backend.

## Where agentic AI is used

- **Voice assistant:** a Lyzr Voice Agent conducts the member conversation and calls the staging voice API tools. The backend enforces consent, member/session checks, required fields, and role rules; the assistant must not invent member or order data.
- **Recovery assistance:** Python computes risk and simulates feasible options. The optional Lyzr agent ranks and explains those exact tool results. The backend validates the response and requires leader approval before a proposal changes workflow state.

The dashboard, pricing, risk, cash-flow, and settlement calculations are backend rules, not LLM decisions. See [recovery agent instructions](docs/recovery-agent-instructions.md) and the [prototype closeout status](docs/prototype-closeout-status.md) for reported verification and known gaps.

## Run locally

Use Python 3.12 or newer. From the repository root in PowerShell:

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
py -m pip install -r requirements.txt
Copy-Item .env.example .env
```

Set a private local `SAKHI_API_KEY` in `.env`, then start the API:

```powershell
uvicorn app.main:app --reload
```

Open `http://127.0.0.1:8000/docs` for the API schema. For the static leader dashboard, open a second PowerShell window and run:

```powershell
Set-Location "D:\Coding god\Sakhi_Sutra\dashboard"
python -m http.server 8080 --bind 127.0.0.1
```

Add `http://127.0.0.1:8080` to local `SAKHI_CORS_ORIGINS`. Configure local leader credentials with `SAKHI_LEADER_USERNAME` and `SAKHI_LEADER_PASSWORD`, restart the API, then browse to `http://127.0.0.1:8080` and sign in. Use demo data only. See [leader dashboard setup](docs/leader-dashboard-setup.md) for hosted setup and [buyer portal deployment](docs/buyer-portal-deployment.md) for tokenized buyer links.

The Next.js worker/buyer app uses the root `package.json`. Install Node.js, run `npm install`, then `npm run dev`; consult [worker voice PWA setup](docs/worker-voice-pwa.md) for the worker path and required environment configuration.

## Render deployment

Render blueprints are provided for the backend and staging database (`render-staging.yaml`), public leader dashboard (`render-dashboard.yaml`), and worker voice app (`render-worker.yaml`). Auto-deploy is disabled in these blueprints, so deploy the intended commit from the relevant Render service after merging changes. The public dashboard must use the exact allowed origin in the API’s `SAKHI_CORS_ORIGINS` setting.

Use the separate staging API/database and staging API key for integration and demo work. Configure `SAKHI_LEADER_USERNAME` and `SAKHI_LEADER_PASSWORD` on the API web service, then follow [leader dashboard setup](docs/leader-dashboard-setup.md). Keep API keys, passwords, member PINs, session tokens, and private buyer tokens out of source control, screenshots, and public messages. Never place service secrets in dashboard JavaScript or `NEXT_PUBLIC_*` variables.

## Scope and known limitations

- Demo and synthetic records are for evaluation; do not treat them as real wage, identity, or participant data.
- The worker interface is an installable browser PWA using WebRTC. Native Android APK packaging, ordinary PSTN calling, DTMF, and Pipeline voice mode are not included in the agreed prototype scope.
- Quality samples are entered and reviewed by a leader; automated photo defect detection is not implemented.
- Settlement is a transparent prototype calculation; payments are not sent.
- Historical fairness entitlement data and real field validation with SHG participants are not established. Describe these as limitations unless validated separately.
- The closeout document records owner/team-reported Voice and Recovery evaluation results; see its evidence notes before presenting them as independently reproduced results.
- The privacy controls are prototype safeguards, not a DPDP compliance certification. Do not use real worker data until the organization has reviewed notices, purposes, lawful use, retention, grievance handling, and deletion across backups and providers. See [privacy and data handling](docs/privacy-and-data-handling.md).

## Documentation

- [Prototype closeout status](docs/prototype-closeout-status.md)
- [Privacy and data handling](docs/privacy-and-data-handling.md)
- [Leader dashboard setup and operations](docs/leader-dashboard-setup.md)
- [Worker voice PWA setup](docs/worker-voice-pwa.md)
- [Buyer portal deployment](docs/buyer-portal-deployment.md)
- [Recovery agent evaluation matrix](docs/recovery-agent-evaluation.csv)
- [Voice agent evaluation matrix](docs/voice-agent-evaluation.csv)
- Module-specific notes: `phone-experience/README.md`, `quality-check/README.md`, `exports/report_schema.md`, and `integration/README.md`.
