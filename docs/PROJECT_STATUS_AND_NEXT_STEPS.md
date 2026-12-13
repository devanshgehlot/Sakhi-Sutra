# Sakhi Sutra: project status and next steps

**Updated:** 14 December 2026
**Status basis:** repository state and owner-reported local, staging, and hosted runs. Owner-reported results are not independent reproduction or participant validation.

## Current status

The prototype's core workflow is implemented: order pricing and cash flow, member work submissions, leader review, dispute handling, rules and team decisions, recovery suggestions, settlement, ledger, reports, buyer milestones, and the worker voice experience. The owner reports that the Voice Agent evaluation cases passed and has exercised the staging worker and leader dashboard.

This change set adds the requested leader workflow: password sign-in, signed leader sessions, an order selector, a member and PIN management page, a separate disputes page, and a readable rules summary. It removes the old Today, Recovery traces, Voice API preview, and Fairness ledger navigation items. The dashboard no longer asks for the service API key or API URL in the browser.

The code is ready for deployment, but the updated dashboard is not live until the staging API receives leader credentials and both Render services are manually deployed. Render auto-deploy is disabled for these services.

## What each part does

- **FastAPI backend:** stores orders, members, hours, counts, disputes, votes, quality checks, settlement records, buyer milestones, and ledger entries. It computes prices, targets, cash flow, risk, recovery consequences, and payouts deterministically.
- **Leader dashboard:** signs in using a username and password configured on the API service. The API returns a short-lived signed leader session; the browser keeps it in memory and sends it as `X-Sakhi-Session`. The service API key stays server-side.
- **Member accounts:** a leader creates a member for the selected order and team. The backend generates a six-digit PIN, stores only its hash, and returns the PIN once. The leader can reset a PIN or clear a three-attempt lockout.
- **Requests inbox:** leaders approve or reject provisional hours and team counts, complete callbacks, and review recovery proposals. Approved and rejected requests leave the pending list.
- **Disputes:** member disputes have a dedicated page. Resolution records an event and ledger entry. A payout dispute remains paused for follow-up in Settlement after it is marked resolved.
- **Worker voice PWA:** the phone-installable web app connects to the Lyzr Voice Agent through WebRTC. Consent and member verification precede protected reads and writes. Typed chat and voice share the conversation. This is not a native APK or a dialable PSTN number.
- **Recovery Agent:** backend tools calculate the risk and simulate feasible options. Lyzr explains/ranks the tool results; validation guards the response. A leader chooses an action; the agent cannot approve or execute it.
- **Rules, settlement, and ledger:** members and leader vote on rules and payout; deterministic backend code drafts settlement. The append-only hash chain makes changes detectable. Payouts are simulated; no money is transferred.
- **Buyer portal:** order-scoped private link shows buyer milestones. Sample approval and delivery confirmation are persisted and audited. Buyer-visible data is order-level; member records remain private.

## Deployment steps for this change

1. Open Render's **sakhi-sutra-api-staging** Web Service, then **Environment**. Add `SAKHI_LEADER_USERNAME` and `SAKHI_LEADER_PASSWORD`. Choose a non-public username and a long unique password. Do not reuse the service API key as the password.
2. Save the environment changes and manually deploy the latest `Devansh` commit for `sakhi-sutra-api-staging`. The new dashboard login endpoint returns HTTP 503 until both variables exist.
3. Manually deploy the latest `Devansh` commit for the `sakhi-sutra-leader-dashboard` Static Site.
4. Open the public dashboard URL. It should first show **Sign in**. Sign in with the two values from step 1; the dashboard should then load the order list and open Requests inbox. Select another order from the header to change the active order.
5. Verify member creation/PIN reset, request approval, and dispute resolution on staging data. Do not use the destructive demo reset or tamper controls against real data.

The Render Blueprint files now declare the two leader variables as `sync: false`; if a Blueprint sync requests their values, enter them in Render's secret fields. They must also exist on the actual running API service.

## Remaining closeout work

1. Deploy and perform the short staging smoke walkthrough above; verify logs show successful authentication and no secrets.
2. Reconcile the Voice Agent evaluation CSV with the teammate's recorded evidence. The owner reports all cases passed; preserve that as owner-reported until the matrix has matching evidence/statuses.
3. If practical, obtain SHG leader field feedback. No participant validation should be claimed unless it is recorded. If unavailable, disclose the limitation and use the documented secondary research.
4. Complete the final end-to-end demo walkthrough: create/select order, review a worker submission, resolve a dispute, inspect recovery, draft/approve settlement, verify ledger, download exports, and show buyer status.
5. Finish handoff documentation and demo recording. Keep credentials, PINs, session tokens, and private buyer links out of the repository and presentation.

Automated photo defect detection, native APK packaging, PSTN/DTMF calling, pipeline-mode voice, and real payouts are not part of the agreed prototype scope. Do not present them as implemented.
