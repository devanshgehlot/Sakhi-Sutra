# Sakhi Sutra leader dashboard

The dashboard is a static, dependency-free web interface for leaders. It uses the FastAPI backend as the source of truth and can be hosted as a public Render Static Site. Public hosting does not make leader actions public: sign-in requires the username and password configured on the API service.

## Sign in and security

The dashboard calls `POST /api/auth/dashboard-leader` with the leader’s credentials. The API returns a signed, short-lived leader session. The browser does not need or receive the backend service API key, API URL, or a manually entered order ID. After sign-in, the dashboard loads available orders and opens the Requests inbox. Choose the active order from the header selector.

The session is held in page memory. Refreshing the browser signs out; sign in again. Configure `SAKHI_LEADER_USERNAME` and `SAKHI_LEADER_PASSWORD` as private environment variables on the API web service. Do not commit credentials or expose the service API key in frontend code or `NEXT_PUBLIC_*` settings.

## Screens

| Screen | Purpose |
|---|---|
| Requests inbox | Review and approve/reject reported hours and team counts, handle callback requests, and review recovery proposals. |
| Disputes | Read member concerns and mark them resolved after agreeing and recording the outcome. |
| Members & PINs | Create a member account assigned to a team, show its generated PIN once, reset a PIN, or unlock an account after failed attempts. |
| Quote | Review order costing and evaluate/accept a buyer offer, with below-floor offers requiring the configured approval flow. |
| Cash flow | Review projected balances and funding gaps for payment terms A or B. |
| Rules vote | Propose a rules preset, collect member and leader votes, and lock rules after the vote passes. |
| Allocation | Review team assignments and scoring components, approve the proposal, or record an override and reason. |
| Quality checks | Record leader-reviewed sample results and review their history. Photo analysis is not automated. |
| Call log | Review persisted voice event metadata and outcomes. Audio and full call transcripts are not stored by this prototype. |
| Order health | Review daily targets, team risk, reliability measures, and record delivery timing. |
| Settlement | Draft the payout calculation, open a payout vote, and approve the settlement after required rules and quorum checks. No money is transferred. |

The header provides order refresh, PDF/Excel exports, and the demo-day simulation action. The order selector changes the selected order; it does not create orders.

## Run locally

1. Start the FastAPI backend from the repository root. Configure `SAKHI_CORS_ORIGINS` to include `http://127.0.0.1:8080` and configure local leader credentials (`SAKHI_LEADER_USERNAME` and `SAKHI_LEADER_PASSWORD`).
2. In another PowerShell window, serve this folder:

   ```powershell
   Set-Location "D:\Coding god\Sakhi_Sutra\dashboard"
   python -m http.server 8080 --bind 127.0.0.1
   ```

3. Open `http://127.0.0.1:8080` and sign in with the configured leader credentials.

For environment setup, Render deployment, CORS, and operational guidance, see [`../docs/leader-dashboard-setup.md`](../docs/leader-dashboard-setup.md).

## Demo and data boundaries

Use staging or local demo data. The dashboard can approve or reject requests, modify team allocation, resolve disputes, and create settlement records. Reset and tamper functions affect demo state and should not be used on production data. See the root [README](../README.md) and [prototype closeout status](../docs/prototype-closeout-status.md) for architecture, limitations, and verification notes.
