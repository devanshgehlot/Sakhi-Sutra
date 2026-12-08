# Sakhi Sutra API (Person 1, Task 1)

FastAPI + SQLAlchemy service for the Section 5 demo order, with API-key protection and separate OpenAPI specs at `/openapi.json`, `/openapi/voice.json`, and `/openapi/agent-tools.json`. All `/api`, `/voice`, and `/agent-tools` routes require `X-API-Key`.

## Run locally

1. Install Python 3.12 or newer.
2. Create and activate a virtual environment: `py -m venv .venv` then `.venv\Scripts\Activate.ps1` (PowerShell).
3. Install dependencies: `py -m pip install -r requirements.txt`.
4. Copy `.env.example` to `.env`; set `SAKHI_API_KEY` to a private random value.
5. Start the server: `uvicorn app.main:app --reload`.
6. Open `http://127.0.0.1:8000/docs`. Use the `X-API-Key` header for contract routes.
7. Reset and seed the demo: `POST /api/admin/reset` with the API key. This is a prototype admin route and must be restricted before a public demo.

## Seed scenario

`order-school-shirts`: Little Scholars School, 200 school uniform shirts, 12 working days, buyer offer Rs 230, quote Rs 280, materials Rs 145 per shirt. Stage teams/windows/targets and Section 5 members are seeded. Demo PINs are 1001 through 1010 for member IDs 1 through 10; only salted hashes are stored. Change these before any non-demo use.

## Route inventory

The route inventory is in `docs/api-contract.md`. Deterministic costing, cash-flow, rules, teams, settlement, ledger, stage-team risk calculations, and read-only recovery simulations are implemented. An optional Lyzr Recovery Agent route validates output against server-computed tool results, retries once, saves per-attempt traces, and creates only a pending proposal. Configure `LYZR_API_KEY` and `LYZR_AGENT_ID` to enable it. Live Lyzr evaluation results are tracked separately and must not be marked complete until actually run.

## Deployment plan (Render)

1. Push this repository to the team's Git provider and create a Render Web Service from the repository; it detects `render.yaml` and builds the Dockerfile.
2. Set `CORS_ORIGINS` to the exact dashboard origin. Render generates `SAKHI_API_KEY`; copy it into the team's secret store and configure Lyzr's `X-API-Key` tool header. Do not put the secret in source control or the browser.
3. The blueprint mounts a persistent disk for SQLite. Confirm the service and `/health` are live, then call `/api/admin/reset` once with the key.
4. From a network outside the developer machine, verify `/openapi.json`, `/openapi/voice.json`, `/openapi/agent-tools.json`, and each route in the inventory. Give Persons 2 and 3 the base URL and only the keys they need.
5. Keep `/api/admin/reset` and `/api/admin/tamper` limited to the demo. Before real use, add admin authorization and backups. For multi-instance or durable production hosting, use managed Postgres instead of SQLite.

The cloud deployment itself requires the team's repository and hosting account access, which are not present in this workspace. The service configuration is ready for that step.
