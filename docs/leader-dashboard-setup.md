# Leader dashboard setup

## Configure the API service

In Render, open the **sakhi-sutra-api-staging** Web Service (not its PostgreSQL resource) and go to **Environment**. Add:

| Variable | Value |
|---|---|
| `SAKHI_LEADER_USERNAME` | A leader username you choose |
| `SAKHI_LEADER_PASSWORD` | A long, unique password you choose |

Save the changes, then manually deploy the latest `Devansh` commit. The API's `POST /api/auth/dashboard-leader` endpoint verifies these credentials and issues a signed, short-lived leader session. If either variable is absent, login returns HTTP 503; incorrect credentials return HTTP 401.

Do not use `SAKHI_API_KEY` as the leader password. Do not put either credential in JavaScript, a public environment variable, source control, screenshots, or messages. The browser never needs the service API key.

## Deploy the dashboard

Open Render's **sakhi-sutra-leader-dashboard** Static Site and manually deploy the latest `Devansh` commit. Then open its public URL. The sign-in screen should appear first. Enter the configured leader username and password. On success, the dashboard loads the available orders and opens **Requests inbox**. Select an order with the header dropdown.

The browser holds the signed session in memory only. Refreshing the page signs the leader out; sign in again. The session expires after the configured duration, also requiring sign-in again.

## Available leader actions

- **Requests inbox:** approve/reject member hours and team counts, mark callbacks handled, review/approve recovery options, and review buyer-submitted proposed orders.
- **Buyer orders:** accept a buyer proposal into a draft order or send a negotiation message and optional counter-offer. Acceptance does not finalize the price or contract; continue the quote/group decision workflow.
- **Disputes:** review open concerns and mark a dispute resolved after agreeing the outcome with the member. A related payout remains paused and requires review in Settlement.
- **Members & PINs:** create an account assigned to a team; the generated six-digit PIN is shown once. Reset a forgotten PIN or unlock a member after failed attempts. Give credentials directly and privately to the member.
- **Order selector:** changes the order used by the dashboard sections. It does not create an order.
- **Payments:** shows approved worker amounts due and tracks manual payment as initiated/paid after transfer. It does not initiate a bank transfer or payment-provider transaction.
- **Quote, Cash flow, Rules, Allocation, Quality, Call log, Order health, Settlement:** the remaining order and group workflow. A verified worker can ask for their assignment through the `my_allocation` voice message topic after configuring that topic in the Lyzr agent.

The staging CORS setting must include the exact dashboard origin. The current staging Blueprint includes `https://sakhi-sutra-leader-dashboard.onrender.com`. If the Render Static Site URL changes, update `SAKHI_CORS_ORIGINS` on the API service and redeploy it.

## Security and demo boundaries

Use staging/demo records. Do not reset or tamper with production data. The dashboard does not store a PIN; it displays a newly generated PIN only once in the current page session. Use **Sign out** on shared devices. Do not distribute the shared leader credentials to judges; arrange an operator-led demo unless separate judge accounts are created.
