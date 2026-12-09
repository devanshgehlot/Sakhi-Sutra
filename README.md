# Sakhi Sutra

Prototype for an SHG order workflow. The repository contains the FastAPI backend, a static leader dashboard, and Person 4's phone-flow, quality-check, reporting, and integration modules. The buyer portal is a partial prototype and is not currently build-ready.

## Components

- `app/`: FastAPI service, SQLAlchemy models, order workflows, authenticated voice routes, risk calculations, and optional Lyzr recovery proposals.
- `dashboard/`: dependency-free leader dashboard. It calls the API directly; the service API key is held in browser memory, so use only for controlled demos.
- `phone-experience/`, `quality-check/`, `exports/`, `integration/`: Person 4 modules that call or model the backend contract.
- `docs/`: backend API contract, Recovery Agent instructions, and evaluation results.

## Run the backend locally

1. Use Python 3.12 or newer and install dependencies: `py -m pip install -r requirements.txt`.
2. Copy `.env.example` to `.env`; set a private `SAKHI_API_KEY`.
3. Start the service: `uvicorn app.main:app --reload`.
4. Open `http://127.0.0.1:8000/docs`. Contract routes require `X-API-Key`.
5. Seed demo data with `POST /api/admin/reset` using a leader session.

## Run the leader dashboard

Start the backend with `SAKHI_CORS_ORIGINS` including `http://127.0.0.1:8080`. In another PowerShell window, run `python -m http.server 8080 --bind 127.0.0.1` from `dashboard/`, then open `http://127.0.0.1:8080`.

The dashboard includes a Today queue backed by `GET /api/orders/{order_id}/today?limit=5`. It uses the backend-provided actions for pending attendance, count, and recovery items.

## Person 4 modules

See `phone-experience/README.md`, `quality-check/README.md`, `exports/report_schema.md`, and `integration/README.md` for module-specific status and commands. The live backend smoke check is `python integration/live_smoke_test.py` with `SAKHI_API_BASE` and `SAKHI_API_KEY` set in the shell. Do not commit keys or place them in browser code.

The branch includes a Next.js buyer-page prototype, but its documented supporting files and app shell are absent. Do not use the root `npm run dev` until that portal is completed and isolated from the Python `app/` package.

## Recovery Agent

Set `LYZR_API_KEY` and `LYZR_AGENT_ID` in the backend environment to enable `POST /api/orders/{order_id}/recovery/agent-propose`. The backend validates proposed numbers against its own calculations and only creates a proposal for leader review; it does not approve actions automatically. The evaluation record is `docs/recovery-agent-evaluation.csv`.

## Deployment notes

Render configuration is in `render.yaml`. Confirm that its SQLite database is on a persistent disk before relying on data across deploys, and replace the placeholder CORS origin with the dashboard's exact origin. Before non-demo use, replace demo PINs, restrict admin routes, add backups, and move to managed Postgres for durable or multi-instance hosting.
