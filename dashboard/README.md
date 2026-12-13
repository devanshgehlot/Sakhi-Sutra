# Leader dashboard (Person 3)

A static, dependency-free web app for the group leader. It runs in any browser,
with no build step and no external scripts or fonts.

## Screens

| Screen | What it does | API |
|---|---|---|
| Quote | Costing, offer evaluation, loss warning, price-override vote, accept | `/api/orders/{id}`, `/offer`, `/offer/accept`, `/votes` |
| Cash flow | Balance chart and schedule for terms A or B, with funding gaps | `/cashflow?terms=` |
| Rules vote | Propose a preset by vote, apply and lock after it passes | `/votes`, `PUT /rules`, `/rules/lock` |
| Allocation | Proposed teams with scores, approve, or override with a reason | `/teams/form`, `/teams/approve` |
| Today | Leader decision queue, capped at five, with the backend's own actions | `/today?limit=5` |
| Order health | Daily targets, team risk, delivery record and rates | `/targets`, `/risk`, `/reliability` |
| Fairness ledger | Ledger integrity and value received in the current draft | `/ledger/verify`, `/settlement/draft` |
| Settlement | Draft the group payout, approve by vote, show payout lines | `/settlement/draft`, `/settlement/approve` |
| Voice API preview | Directly tests consent, PIN verification, and prepared voice messages. The conversational Lyzr Voice Agent runs separately in Lyzr Studio; use the same API origin here and in its tools to review its submissions in Today. | `/voice/consent`, `/voice/verify`, `/voice/message` |

Top bar: Simulate day (scenario S1), Export Excel, Export PDF.

The export buttons download Excel or PDF from the API. The leader must first
draft a settlement; report GET is read-only and returns a conflict if no saved
wage run exists. Figures come from saved settlement and payout records, with
unavailable inputs left marked as unavailable by the report builder.

## Votes

Votes need the leader's own cast plus two members. The leader casts with the
leader session ("Leader votes yes"). Members cast with their own PIN in the
vote booth, which calls `/voice/verify` and then `/votes/{id}/cast`. The
dashboard never casts a member's vote on their behalf.

## Run locally

1. Start the API from the repo root: `uvicorn app.main:app --reload`, with
   `CORS_ORIGINS=http://127.0.0.1:8080` set in the environment.
2. Serve this folder: `python -m http.server 8080 --bind 127.0.0.1` from `dashboard/`.
3. Open `http://127.0.0.1:8080`, set the API base URL and service API key, then sign in.
4. Use Settings-free demo reset from the Connect screen to start over at day 0.

Sessions and the API key live in page memory only. A reload asks you to sign in again.

## Deployment notes

- Add the dashboard's exact origin to `CORS_ORIGINS` on the API service.
- The service API key is entered in the browser, which conflicts with the
  Render guidance not to expose it there. Before any public use, put a small
  server-side proxy in front of the API that holds the key, or move to a
  short-lived dashboard token issued by the backend.
- Demo PINs and the reset route are prototype-only (see the root README).

## Known limits

- Historical entitlement shares are not recorded, so fairness debt is neutral.
  The fairness screen says so instead of inventing numbers.
- Allocation shows the scoring components the backend returns. Plain-language
  reasons come from the AI & Voice lead's explanation layer and are not wired yet.
- The risk panel reads the backend risk route; it is a prototype dashboard view and does not apply recovery actions.
- Custom cash-flow schedules are not yet editable in the UI; the preset terms A and B are.
