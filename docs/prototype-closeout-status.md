# Prototype closeout status

**Updated:** 16 December 2026

The project has an end-to-end prototype across a FastAPI backend, a public leader dashboard, a buyer portal, an installable worker voice PWA, and Lyzr agents for voice interaction and recovery suggestions. The owner reports that all 30 Voice Agent cases passed and recalls testing all 20 Recovery Agent cases. The matrices use `PASS_REPORTED` for cases without attached, case-specific evidence. These are team-reported results, not independent reproduction or field validation.

## Just implemented

- Password-based leader sign-in backed by `SAKHI_LEADER_USERNAME` and `SAKHI_LEADER_PASSWORD` on the API service.
- A signed, short-lived leader session; the public browser no longer needs the service API key or a manually entered API URL/order ID.
- Header order selector populated from the API.
- Member creation with one-time generated PIN, PIN reset, and lockout unlock.
- Separate Requests inbox and Disputes page with an audited resolve action.
- Readable rules instead of raw rules JSON; removed Today, Recovery traces, Voice API preview, and Fairness ledger from navigation.
- Cash-flow revenue tied to accepted buyer offer, otherwise the group quote.
- Member privacy area with a scoped self-data copy that can be downloaded locally, plus access, correction, withdrawal, erasure-review, and grievance requests.
- Leader **Privacy requests** view with request filters, correction action, review closure, and explicit partial-redaction workflow with a recorded category and rationale.
- Worker privacy notice distinguishing Lyzr speech/text processing consent from Sakhi Sutra record-access consent; provider room shutdown is attempted on explicit end, privacy withdrawal/erasure, unexpected disconnect, and page exit.
- Worker privacy page can display an organization-approved `SAKHI_PRIVACY_CONTACT` configured on the worker web service.
- Buyer new-order intake link at `/buyer/new/<token>`. Submissions are capability-token scoped, privately proxied through the Next.js server, and appear in the leader's Buyer orders review. The leader can accept a proposal as a draft order or send a negotiation message/counter-offer.
- Leader payment tracking for settlement payout lines: amounts due are visible and statuses progress from approved to payment initiated to paid confirmed. This is a ledgered manual transfer record, not payment processing.
- Backend `my_allocation` voice-message topic returns only the verified member's stored team/order assignment.

## Before calling this deployed

The new code requires leader credentials and, for buyer intake, a private token map on the staging API. Manually deploy the API, static leader dashboard, and Next.js worker/buyer service because auto-deploy is disabled. The worker service needs the staging API base and service key as server-only environment variables. Follow [leader dashboard setup](leader-dashboard-setup.md), [buyer portal deployment](buyer-portal-deployment.md), and [worker PWA setup](worker-voice-pwa.md). After deployment, verify buyer proposal review, member/PIN management, one inbox decision, dispute resolution, and payment tracking against staging.

## Remaining project closeout

- Attach sanitized evaluation evidence where available. Confirm VA-28 was actually exercised or mark it out of scope if keypad calling was not tested.
- Conduct and document SHG leader field feedback if available; otherwise state clearly that participant validation was not done.
- Rehearse the final worker-to-leader-to-settlement sequence and reconcile a fresh PDF/Excel export.
- Refresh the staging Lyzr `get_message` tool and prompt with the `my_allocation` topic if allocation questions should be available through the voice agent.
- Finish the project handoff and demo recording.
- Before real worker data: obtain legal/privacy review; configure the approved `SAKHI_PRIVACY_CONTACT` on the worker service; set and implement retention periods and deletion schedules across primary data, backups, exports, logs, and processors; and add a user-linked receipt for the separate Lyzr processing consent. Current erasure redacts selected live records but preserves linked work/accounting/audit rows and does not control backups or Lyzr-held data. See [privacy and data handling](privacy-and-data-handling.md).

Automated photo analysis, a native APK, PSTN/DTMF calling, Pipeline-mode voice, and real money payouts are outside the currently agreed scope. Settlement amounts are prototype calculations; no funds move.
