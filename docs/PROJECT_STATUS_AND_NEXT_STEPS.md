# Sakhi Sutra: project status and next steps

**Updated:** 16 December 2026
**Status basis:** repository state and owner-reported local, staging, and hosted runs. Owner-reported results are not independent reproduction or participant validation.

## Current status

The core prototype workflows are implemented: order pricing and cash flow, member work submissions and leader review, disputes, rules and team decisions, recovery suggestions, settlement, payment tracking, ledger, reports, buyer order proposals and milestones, and the worker voice experience. The owner reports passing the Voice Agent evaluation suite and exercising the Recovery Agent cases; this is owner-reported until the evaluation records are reconciled with case-specific evidence.

This change set adds the requested leader workflow: password sign-in, signed leader sessions, an order selector, a member and PIN management page, a separate disputes page, and a readable rules summary. It removes the old Today, Recovery traces, Voice API preview, and Fairness ledger navigation items. The dashboard no longer asks for the service API key or API URL in the browser.

The latest leader login/dashboard changes and buyer order-intake, payment-tracking, and member-allocation updates are code changes in the repository. Treat them as deployed only after the API, dashboard, and worker service have each been deployed and smoke-checked. Render auto-deploy is disabled for these services.

## What each part does

- **FastAPI backend:** stores orders, members, hours, counts, disputes, votes, quality checks, settlement records, buyer milestones, and ledger entries. It computes prices, targets, cash flow, risk, recovery consequences, and payouts deterministically.
- **Leader dashboard:** signs in using a username and password configured on the API service. The API returns a short-lived signed leader session; the browser keeps it in memory and sends it as `X-Sakhi-Session`. The service API key stays server-side.
- **Member accounts:** a leader creates a member for the selected order and team. The backend generates a six-digit PIN, stores only its hash, and returns the PIN once. The leader can reset a PIN or clear a three-attempt lockout.
- **Requests inbox:** leaders approve or reject provisional hours and team counts, complete callbacks, and review recovery proposals. Approved and rejected requests leave the pending list.
- **Disputes:** member disputes have a dedicated page. Resolution records an event and ledger entry. A payout dispute remains paused for follow-up in Settlement after it is marked resolved.
- **Worker voice PWA:** the phone-installable web app connects to the Lyzr Voice Agent through WebRTC. Consent and member verification precede protected reads and writes. Typed chat and voice share the conversation. This is not a native APK or a dialable PSTN number.
- **Recovery Agent:** backend tools calculate the risk and simulate feasible options. Lyzr explains/ranks the tool results; validation guards the response. A leader chooses an action; the agent cannot approve or execute it.
- **Rules, settlement, and ledger:** members and leader vote on rules and payout; deterministic backend code drafts settlement. The append-only hash chain makes changes detectable. Payouts are simulated; no money is transferred.
- **Buyer portals:** a private `/buyer/new/<token>` link submits a proposed order; the leader can accept it as a draft or send a negotiation response/counter-offer. A separate `/buyer/<token>` link shows existing-order milestones such as sample approval and delivery confirmation. Buyer-visible data is order-level; member records remain private.
- **Worker payment tracking:** after settlement creates payout lines and the group approves them, the leader can see each worker's amount due and mark an external transfer as initiated and then paid. This records status only; it does not transfer funds.
- **Worker allocation:** `my_allocation` returns the verified member's own recorded order/team assignment. The backend supports it; the staging Lyzr `get_message` tool and agent prompt must expose the topic before workers can ask for it conversationally.

## Deployment steps for the current changes

1. Configure `SAKHI_LEADER_USERNAME` and `SAKHI_LEADER_PASSWORD` on the FastAPI staging Web Service, then deploy it.
2. On that API service, set `SAKHI_BUYER_ORDER_INTAKE_TOKENS` to a private random-token-to-buyer-name JSON map to enable buyer new-order links. This variable is optional until buyer intake is demonstrated.
3. Deploy the `sakhi-sutra-leader-dashboard` Static Site. Sign in, select an order, and confirm the Requests inbox, Buyer orders, Disputes, Members & PINs, and Payments pages load.
4. Configure and deploy the Next.js `sakhi-sutra-worker-voice` service with staging `SAKHI_API_BASE`, the matching staging service's `SAKHI_API_KEY` as a server-side secret, and `NEXT_PUBLIC_USE_MOCK=false`. For buyer intake, privately generate a capability token, add its mapping to the API service, and open `/buyer/new/<token>` on the worker service. Existing buyer milestone links use the separate `SAKHI_BUYER_LINKS` map.
5. After locked rules and approved settlement, verify one payout's amount due and advance its status only after completing an external transfer. For allocation by voice, refresh the Lyzr `get_message` tool and agent prompt to include `my_allocation`.
6. Use staging records only. Do not use destructive reset/tamper controls against real data. Detailed per-service settings are in [buyer portal deployment](buyer-portal-deployment.md), [leader dashboard setup](leader-dashboard-setup.md), and [worker PWA setup](worker-voice-pwa.md).

The Render Blueprint files now declare the two leader variables as `sync: false`; if a Blueprint sync requests their values, enter them in Render's secret fields. They must also exist on the actual running API service.

## Remaining closeout work

1. Deploy the current changes to staging and do a short smoke walkthrough. Confirm logs contain no secret values.
2. Reconcile Voice and Recovery evaluation matrices with case-specific evidence. Treat reported passes as reported until evidence is recorded.
3. If practical, obtain SHG leader field feedback. Do not claim participant validation unless it is documented.
4. Run the final demo sequence: buyer proposal, leader accept/negotiation, group quote and allocation, worker voice submission and leader review, recovery proposal, settlement, payment-status tracking, ledger verification, exports, and buyer milestone view.
5. Finish the handoff and demo recording. Keep credentials, PINs, session tokens, and private buyer links out of the repository and presentation.

Automated photo defect detection, native APK packaging, PSTN/DTMF calling, pipeline-mode voice, and real payouts are not part of the agreed prototype scope. Do not present them as implemented.
