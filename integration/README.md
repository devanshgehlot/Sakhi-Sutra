# integration/: connecting Person 4's modules to Person 1's backend

`sakhi_client.py` is the one shared client (standard library only). `live_smoke_test.py` is the script YOU run against a running backend.
**I could not run the real backend in my build sandbox** (no FastAPI, no network). Everything below was written from Person 1's source and `docs/api-contract.md`
and tested against a stand-in server (`tests/fake_backend.py`). Run the smoke test before you trust any of it.

## Headers (as implemented by Person 1)
| Header | Needed on | Where it comes from |
|---|---|---|
| `X-API-Key` | every route except `GET /health` | the service key (Person 1 / Render). **Environment only: never in a file, the browser, or git** |
| `X-Voice-Session` | Protected `/voice/*` routes | `session_token` from `verify_member` (30 minutes); every protected route checks that the request member ID matches the token |
| `X-Sakhi-Session` | leader routes (`/api/quality-checks`, `/api/calls`, `/api/ledger/verify`, statements ...) | `POST /api/auth/leader` (needs only the service key) |

## Setup (PowerShell, from the project folder)
```
$env:SAKHI_API_BASE = "http://127.0.0.1:8000"
$env:SAKHI_API_KEY  = "<key>"        # the same value Person 1 put in their .env as SAKHI_API_KEY
python integration/live_smoke_test.py
```
Person 1 starts the backend with `uvicorn app.main:app --reload` after `POST /api/admin/reset` seeds the demo (members 1 to 10, PIN = 1000 + id).
Smoke test options: `--write` (logs hours, a dispute, a callback and one quality check: changes backend data), `--lockout` (locks member 10 until the next reset).

## What each module uses
| Module | Backend routes |
|---|---|
| `phone-experience/voice_backend.py` | `/voice/verify`, `/voice/message`, `/voice/log-hours`, `/voice/report-count`, `/voice/dispute`, `/voice/callback` |
| `quality-check/backend_quality.py` | `POST /api/quality-checks`, `GET /api/orders/{id}` (checklist), `GET /api/orders/{id}/today` (quality flags) |
| `exports/backend_report.py` | `GET /api/orders/{id}`, `GET /api/members/{id}/statement`, `GET /api/ledger/verify`, `GET /api/calls`; optional `POST .../settlement/draft` |
| buyer link `app/api/buyer/[token]/route.js` | `POST /api/auth/buyer`, `GET /api/orders/{id}` (server side only) |
