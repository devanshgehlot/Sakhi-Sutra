# Prototype closeout status

**Updated:** 14 December 2026

The project has an end-to-end prototype across a FastAPI backend, a public leader dashboard, a buyer portal, an installable worker voice PWA, and Lyzr agents for voice interaction and recovery suggestions. The owner reports the Voice Agent test cases passed and reports exercising the main dashboard workflows. These are owner-reported results, not independent reproduction or field validation.

## Just implemented

- Password-based leader sign-in backed by `SAKHI_LEADER_USERNAME` and `SAKHI_LEADER_PASSWORD` on the API service.
- A signed, short-lived leader session; the public browser no longer needs the service API key or a manually entered API URL/order ID.
- Header order selector populated from the API.
- Member creation with one-time generated PIN, PIN reset, and lockout unlock.
- Separate Requests inbox and Disputes page with an audited resolve action.
- Readable rules instead of raw rules JSON; removed Today, Recovery traces, Voice API preview, and Fairness ledger from navigation.
- Cash-flow revenue tied to accepted buyer offer, otherwise the group quote.

## Before calling this deployed

The new code requires leader credentials on the staging API and manual deployment of both Render services because auto-deploy is disabled. Follow [leader dashboard setup](leader-dashboard-setup.md). After deployment, sign in and verify one order, one member/PIN action, one inbox decision, and one dispute resolution against staging.

## Remaining project closeout

- Synchronize the teammate's Voice Agent evaluation evidence into `docs/voice-agent-evaluation.csv`; owner reports all cases passed.
- Conduct and document SHG leader field feedback if available; otherwise state clearly that participant validation was not done.
- Rehearse the final worker-to-leader-to-settlement sequence and reconcile a fresh PDF/Excel export.
- Finish the project handoff and demo recording.

Automated photo analysis, a native APK, PSTN/DTMF calling, Pipeline-mode voice, and real money payouts are outside the currently agreed scope. Settlement amounts are prototype calculations; no funds move.
