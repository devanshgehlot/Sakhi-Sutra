# Sakhi Sutra

Prototype for an SHG order workflow. The repository contains the FastAPI backend, a static leader dashboard, Person 4's phone-flow, quality-check, reporting, and integration modules, plus a buyer portal with backend-persisted sample and delivery milestones.

## Components

- `app/`: FastAPI service, SQLAlchemy models, order workflows, authenticated voice routes, risk calculations, and optional Lyzr recovery proposals.
- `dashboard/`: dependency-free leader dashboard. It calls the API directly; the service API key is held in browser memory, so use only for controlled demos.
- `render-dashboard.yaml`: optional public static hosting for the leader dashboard. It contains no backend secret; the operator enters the service API key in the browser for a controlled demo.
- `/worker`: installable phone web app that starts the configured Lyzr Voice Agent through a server-side session broker. Configure and deploy it using `render-worker.yaml` and `docs/worker-voice-pwa.md`.
- `phone-experience/`, `quality-check/`, `exports/`, `integration/`: Person 4 modules that call or model the backend contract. Field interview materials, photo-evaluation assets, and the sample-data report builder described by the Person 4 branch README were not included in that branch.
- `docs/`: backend API contract, Recovery Agent instructions, and evaluation results.

## Run the backend locally

1. Use Python 3.12 or newer and install dependencies: `py -m pip install -r requirements.txt`.
2. Copy `.env.example` to `.env`; set a private `SAKHI_API_KEY`.
3. Start the service: `uvicorn app.main:app --reload`.
4. Open `http://127.0.0.1:8000/docs`. Contract routes require `X-API-Key`.
5. Seed demo data with `POST /api/admin/reset` using a leader session.

## Run the leader dashboard

Start the backend with `SAKHI_CORS_ORIGINS` including `http://127.0.0.1:8080`. In another PowerShell window, run `python -m http.server 8080 --bind 127.0.0.1` from `dashboard/`, then open `http://127.0.0.1:8080`.

The dashboard includes a Today queue backed by `GET /api/orders/{order_id}/today?limit=5`. It uses backend-provided actions for pending attendance, count, recovery, and callback items.

## Publish a judge-demo dashboard

Create a Render Blueprint using `render-dashboard.yaml` as its Blueprint path. It publishes only the static `dashboard/` files at a public `onrender.com` URL; it does not deploy another backend. The deployed dashboard defaults to the staging API, and `render-staging.yaml` includes the dashboard origin in CORS. After creating the static site, confirm the exact generated origin matches that CORS entry; if Render assigns a different hostname, add that exact origin to `SAKHI_CORS_ORIGINS` on the staging API service and redeploy it.

This is public hosting for a **controlled demo**, not a public self-service leader system. The dashboard requires the staging service API key to sign in, and anyone given that key can perform leader actions. Do not put the key in the repository, a URL, screenshots, or a public agent. For a judge presentation, the operator should enter the key privately on the demo device. If judges need independent interactive access, add a server-side authenticated proxy with individual accounts before sharing access; do not distribute the service key.

## Person 4 modules

See `phone-experience/README.md`, `quality-check/README.md`, `exports/report_schema.md`, and `integration/README.md` for module-specific status and commands. The live backend smoke check is `python integration/live_smoke_test.py` with `SAKHI_API_BASE` and `SAKHI_API_KEY` set in the shell. Do not commit keys or place them in browser code.

The buyer portal runs from the root Next.js app. Mock mode is the default. For real order reads and actions, set `NEXT_PUBLIC_USE_MOCK=false` and server-only `SAKHI_API_BASE`, `SAKHI_API_KEY`, and `SAKHI_BUYER_LINKS` (a JSON object mapping long random link tokens to order IDs). Never use an order ID itself as the public token. The API key must stay server-side. The leader first publishes a sample or requests delivery confirmation; the buyer link can then record approval or confirmation. See `docs/buyer-portal-deployment.md` for staging setup and limits.

## Recovery Agent

Set `LYZR_API_KEY` and `LYZR_AGENT_ID` in the backend environment to enable `POST /api/orders/{order_id}/recovery/agent-propose`. The backend validates proposed numbers against its own calculations and only creates a proposal for leader review; it does not approve actions automatically. The evaluation record is `docs/recovery-agent-evaluation.csv`.

## Where agentic AI is used

- **Voice Agent:** configured in Lyzr Studio, outside this repository. It uses the FastAPI tools to record consent, verify a member, read prepared API messages, and submit confirmed member actions. The API enforces member sessions and role checks.
- **Worker phone path:** `/worker` is a PWA that opens the configured Lyzr Voice Agent over WebRTC. It does not expose the provider key and is not PSTN telephone service. Voice submissions are visible in the leader's Today queue/Call log when both use the same staging API and order.
- **Recovery Agent:** invoked server-side by the FastAPI recovery-proposal route. Python calculates the shortfall and simulates feasible options first. Lyzr ranks and explains those supplied results; the backend validates the response, records attempts, and returns a proposal for a leader to approve. The agent has no approval/write tool.

The AI does not calculate prices, risk, or payouts. The dashboard does not call an LLM directly. The full judge-facing status and limitations are in `docs/prototype-closeout-status.md`.

## Deployment notes

Render configuration is in `render.yaml`. Confirm that its SQLite database is on a persistent disk before relying on data across deploys, and replace the placeholder CORS origin with the dashboard's exact origin. Before non-demo use, replace demo PINs, restrict admin routes, add backups, and move to managed Postgres for durable or multi-instance hosting.
