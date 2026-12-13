# Prototype status for review and demo

**Updated:** 13 December 2026
**Detailed status and prioritized work plan:** `docs/PROJECT_STATUS_AND_NEXT_STEPS.md`
**Buyer portal staging setup:** `docs/buyer-portal-deployment.md`
**Basis:** repository review and owner-reported local, staging, and hosted runs. Reported results are not independent reproduction or participant validation.

## Closeout decision

The core Sakhi Sutra workflow is implemented and demoable, but the complete prototype handoff is **not yet closed out end to end**. The owner reports successful use of the leader dashboard, staging voice flow, Recovery Agent proposal, worker voice-and-text PWA, leader review of voice submissions, settlement, ledger verification, and exports.

Remaining closeout evidence includes the 30-case Voice Agent matrix (currently being run by a teammate), Recovery Agent live cases RA-12–RA-19, a fresh verified hours submission on a new day, buyer-action deployment and persistence verification, full-order export reconciliation, field validation or a clearly stated research fallback, provider-retention review, and final deployment rehearsal. The synthetic earnings/non-lead/lockout staging fixtures were committed but not yet provisioned when this status was updated.

## How the integrated prototype works

1. **Leader workflow:** the static dashboard calls the FastAPI backend for order data and leader actions. It presents pricing, cash flow, rules, teams, daily targets, Today decisions, quality records, recovery traces, settlement, ledger checks, and exports.
2. **Worker workflow:** the installable `/worker` PWA opens the Lyzr Voice Agent over WebRTC/LiveKit. Lyzr calls the staging voice API for consent, member verification, prepared messages, hours/count submissions, disputes, and callbacks.
3. **Persistence and review:** staging API records are stored in the separate staging PostgreSQL database. Confirmed work submissions are provisional until a leader reviews them in Today. Call log events store action/outcome metadata; the prototype does not intentionally store call audio or raw transcripts.
4. **Recovery Agent:** deterministic backend tools calculate risk and simulate options. Lyzr ranks and explains tool results; validation and trace storage happen in the API. A leader must approve the proposal before a backend change is applied.
5. **Settlement and reports:** backend code drafts payout allocations and records group approval, ledger entries, and PDF/Excel reports. Payouts are simulated; no funds move.

## Feature status and limits

| Area | Status | Accurate demo statement |
|---|---|---|
| Quote, costing, offer check, loss warning, cash flow | Implemented; owner exercised locally | Backend calculations are deterministic. |
| Group rules, team allocation, daily targets, Today approvals | Implemented; owner reported a passed rules vote, approved teams, and leader review | Pending records need leader action; already approved items leave the pending queue. |
| Recovery Agent | Integrated; core live cases recorded | Main live cases RA-01–RA-09 and RA-20; RA-10–RA-11 live-tool; RA-12–RA-19 only unit-passed so far. The agent proposes; a leader decides. |
| Voice Agent and worker PWA | Staging tools and installable WebRTC app deployed; owner reports voice, typing, repeat-call audio, reads, counts, callbacks, and leader visibility working | Use the isolated staging account. A duplicate same-day hours report is expected to return 409. A fresh unique-day submission remains a closeout check. This is not a native APK or PSTN telephone service. |
| Public leader dashboard | Hosted static dashboard deployed; owner reports it is working | The page is public, but actions require the operator to enter the shared staging API key. Do not distribute the key; independent judge authentication is not implemented. |
| Quality | Manual leader-entered samples and defects | Automated photo defect detection is outside this prototype's scope. |
| Settlement, fairness ledger, exports | Implemented; owner reported approval, 23-entry ledger verification, and PDF/Excel generation | Re-run against the final scenario and reconcile a fresh full-order export. No money transfers. |
| Buyer portal | Server-side order-scoped proxy, persisted sample/delivery status, and audit events are implemented in code | Configure server-only Render environment and buyer token mapping, deploy, then verify both transitions in staging. The public link acts as a bearer credential; share it only with the intended buyer. |
| Field and privacy validation | No SHG leader validation recorded | Secondary research is not participant validation. Check actual Lyzr data-retention settings before making provider-retention claims. |

## Current remaining work

1. Run `scripts/provision_staging_voice_eval_fixtures.py` using the instructions in `docs/staging-voice-testing.md`. It adds synthetic test-only earnings, a non-lead member, and a lockout account to isolated staging; it does not reset existing records.
2. Exercise VA-01–VA-30 in `docs/voice-agent-evaluation.csv` and record only evidence-backed results. Use a fresh day for positive hours tests, the separate lockout member for lockout, and the earnings fixture for the positive earnings message. Mark unsupported telephone/DTMF cases as out of scope if that matches the agreed rubric.
3. Run RA-12–RA-19 live if practical; otherwise retain their not-run live status and disclose that only unit coverage passed.
4. Configure and deploy the buyer portal with mock mode disabled, a server-only API key, and a high-entropy token mapped to the staging order. Verify leader-published sample -> buyer approval and leader-requested delivery confirmation -> buyer confirmation. Verify ledger entries and the buyer data allowlist.
5. Generate a fresh full-order PDF/Excel after settlement and compare the totals. Check ledger integrity after the final scenario.
6. Confirm the staging API, worker PWA, and hosted dashboard are Live and use the same staging database. Perform one phone-to-dashboard submission and leader decision.
7. Seek a short SHG leader review if available. If unavailable, disclose that and use cited secondary research as a fallback. Review consent language, worker identity limits, and Lyzr provider retention.
8. Decide whether judges will watch an operator-led dashboard demo or need their own login. Never publish the service API key in frontend code or share it with judges; independent judge access needs a separate authenticated design.

Automated photo analysis, PSTN/DTMF calling, native APK packaging, and real payouts are not part of the currently agreed prototype scope. Pipeline mode has not been confirmed as a requirement. Do not claim these features are implemented.

## Safe claims for judges

- “AI proposes and speaks; deterministic backend code calculates; leaders and the group approve.”
- “The Recovery Agent compares backend-simulated options and cannot approve or execute them.”
- “The worker voice demo is an installable WebRTC web app connected to a staging API; it is not a telephone number.”
- “The ledger detects changes to recorded entries; payouts shown are simulated and no money is transferred.”
- “The current records are demo data. We have not completed SHG leader field validation.”

## Suggested demo sequence

Show a quote and offer decision, a cash-flow gap, rules vote/lock, team allocation, a pending Today action, a Recovery Agent proposal and leader choice, settlement, ledger verification, and a fresh export. Then make one staging voice interaction, show the resulting leader-side record, and show its approval. Use only staging/demo data and avoid exposing credentials, PINs, session tokens, or personal information.
