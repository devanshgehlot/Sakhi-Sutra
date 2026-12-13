# Sakhi Sutra — project status and next steps

**Updated:** 13 December 2026
**Status basis:** repository review and owner-reported local, staging, and hosted-dashboard results. A report from the owner is recorded as reported; it is not represented as an independently reproduced test.
**Scope:** prototype completion and judge-ready end-to-end operation. Presentation slides and demo recording are tracked separately.

## Executive status

The core leader workflow, staging API, Lyzr recovery flow, staging voice tools, installable worker voice web app, and public static leader dashboard are implemented. The owner reports successfully exercising the principal local workflow, staging voice interactions, dashboard review of worker submissions, and combined voice-and-text calls. A teammate is currently running the voice evaluation cases; their results are pending.

**The project is not yet fully closed out end to end.** The largest remaining gaps are the pending voice-agent evaluation results, recovery-agent live cases RA-12–RA-19, deploying and verifying the newly connected buyer actions, a complete buyer-to-worker-to-leader-to-settlement rehearsal, field validation (or an explicit research fallback), and a safe plan for independent judge access to the hosted dashboard. The latest synthetic voice evaluation fixtures are committed but have not yet been provisioned into staging.

The design principle is: **AI speaks or proposes; deterministic backend code calculates; people approve.** No payout or other real money transfer occurs.

## What is built and how it works

### Backend and data

- `app/` contains the FastAPI application, SQLAlchemy models, seeded demo data, role/session checks, workflow APIs, deterministic engines, exports, and persistent ledger.
- The local/demo API uses the configured local service key and database. The isolated staging API is `https://sakhi-sutra-api-staging.onrender.com`, backed by its separate Render PostgreSQL database and a separate `SAKHI_API_KEY`.
- Staging voice actions, leader actions, the worker app, and the leader dashboard must all point to that same staging API/database for records to appear in the right place.
- Leader dashboard requests use the service API key plus a short-lived leader session. Voice requests use the service API key; protected member operations also require the signed `X-Voice-Session` returned by successful member verification. The API checks the session/member match for each protected request.
- Hours and counts are saved as provisional records. They appear in the leader's **Today** queue for approval or rejection. A duplicate hours report for the same member, team, and day is rejected with HTTP 409; this is expected duplicate protection. HTTP 401 indicates an absent, invalid, or expired session/key and needs separate diagnosis.

### Leader dashboard

- `dashboard/` is the static leader dashboard; `render-dashboard.yaml` defines its public Render static-site deployment. It includes quote/costing, cash flow, rules, allocation, Today, quality checks, recovery traces, call log, voice preview, order health, fairness ledger, settlement, and Excel/PDF exports.
- The owner reports the hosted dashboard is live and working. The Connect page points it at the staging API and `lyzr-staging-test-order` for the worker-voice demo.
- The static dashboard URL is public, but interactive requests require the service API key to be entered by the operator. The key must not be embedded in public JavaScript or shared with judges. Independent judge accounts or a secure authenticated proxy are not implemented; demo it with an authorized operator unless that access model is added.
- Refreshing the dashboard reloads backend state; it does not itself reset the database. Reset is a separate destructive demo action and clears prototype state.

### Worker voice experience

- The root Next.js application contains the `/worker` installable PWA. `render-worker.yaml` deploys the worker web app. On a phone, the user opens the HTTPS worker URL and installs it from the browser; this is a home-screen web app, not a native APK or dialable telephone number.
- The worker app connects to the configured Lyzr Voice Agent using WebRTC/LiveKit. Voice and typed chat can be used in the same session. The API holds Lyzr credentials server-side; they do not belong in the browser app.
- The voice flow asks for consent, verifies the staging member, then uses the fresh session token for protected reads/writes. Hours and count writes require a read-back confirmation. The backend records activity and work data; the call log records event types/outcomes, not audio or transcript text.
- The owner reports successful staging tests for consent, verification, prepared messages, team count, callback visibility, combined voice/text, repeat-call audio, and dashboard review. Hours previously returned 401 during one run, then a later run reported the existing same-day entry; verify a fresh unique-day write as part of the evaluation. A duplicate is not evidence of an auth failure.
- The Lyzr Voice Agent configuration is maintained in the Lyzr workspace, not in this Git repository. Its staging tools must use the staging OpenAPI spec and staging API key. Never put a fixed voice session token into a tool's default headers.

### Agentic AI

- **Recovery Agent:** the FastAPI route obtains risk and recovery-option consequences from backend code, calls the configured Lyzr agent to rank/explain them, validates the response, retries a malformed response once, and stores a trace plus a pending proposal. A leader must choose/approve; the agent cannot apply the option itself. Numbers and options remain backend-authoritative.
- **Voice Agent:** the Lyzr agent handles the conversation and invokes protected FastAPI voice tools. The backend provides member data and persists confirmed actions. The agent must not invent missing earnings or claim a failed action succeeded.
- Recovery live matrix: RA-01–RA-09 and RA-20 are recorded as live passes; RA-10–RA-11 as live-tool passes; RA-12–RA-19 are unit-passed but not live-tested. See `docs/recovery-agent-evaluation.csv` and `docs/recovery-agent-status.txt`.

### Buyer, quality, settlement, and exports

- The Next.js buyer portal now has a server-side order-scoped proxy. It keeps the API key off the browser and exposes only allowlisted order fields. Buyer sample approval and delivery confirmation persist in a separate backend state table and append audit ledger entries. The leader dashboard's Order health page can publish a sample and request delivery confirmation. Deployment still requires `NEXT_PUBLIC_USE_MOCK=false`, server-only API settings, and a random buyer link mapping on the Next.js service.
- Quality checks support leader-entered samples, defect counts, tags, and optional photo references. Automated photo defect detection is out of scope for this prototype.
- Settlement computes draft allocations and records group/leader approval decisions. Amounts are simulated; there is no payment rail or money transfer.
- Excel and PDF exports exist. The owner generated both locally and reported that the example export reconciled to the displayed payout. A fresh full-order export is still a closeout check. QR-to-ledger behavior is not confirmed.

## Completion status by workstream

| Workstream | Status | What remains for end-to-end closeout |
|---|---|---|
| FastAPI models, endpoints, demo seed, deterministic engines | Implemented | Run the final project-level checks once after code changes are complete; record exact results. |
| Local leader dashboard | Implemented and owner-reported working | Include it in the final clean walkthrough. |
| Public hosted leader dashboard | Deployed and owner-reported working | Confirm final API CORS/deploy state. Keep the API key operator-only; decide whether judges need independent authenticated access. |
| Rules, allocation, daily targets, Today queue | Implemented; rules/team approval and Today review were exercised | Demonstrate one pending decision and leader approval in a clean, reproducible scenario. |
| Recovery Agent | Integrated; main live cases recorded | Run or explicitly mark RA-12–RA-19 not run/out of scope. Capture sanitized traces, not secrets. |
| Staging voice tools and member session security | Implemented; core flows owner-reported working | Complete the matrix in `docs/voice-agent-evaluation.csv`. Confirm a fresh unique-day hours write and leader review. |
| Synthetic data for earnings, non-lead, and lockout voice cases | Provisioning script committed, not yet run | Run `scripts/provision_staging_voice_eval_fixtures.py` against the staging Postgres DB; details below. |
| Worker phone experience | Installable WebRTC PWA deployed and owner-reported working | Rehearse install/start/consent/verify/read/write/end/restart using staging. It is not PSTN or a native APK. |
| Buyer approval and delivery | Implemented in code with scoped sessions, persistent state, and ledger entries | Configure the Next.js service environment and buyer token mapping, deploy, then verify sample and delivery transitions in staging. |
| Quality checks | Manual leader entry implemented | Automated photo analysis is explicitly out of scope; do not claim it. |
| Settlement and ledger | Implemented; owner reported an approved settlement and 23 ledger entries verified | Re-run on the final scenario and check ledger integrity before/after settlement. No real payment is made. |
| Reports | PDF/Excel implemented and previously generated | Generate a fresh full-order export and check totals against settlement. Confirm QR-to-ledger only if it is required by the handoff. |
| Field validation and privacy | No SHG leader validation is recorded | Arrange a short, consented leader review if possible. If unavailable, use cited secondary research as a disclosed fallback; review worker identity, consent wording, and Lyzr data retention before public use. |
| Judge access | Public dashboard page exists | Decide the access model. Do not distribute the shared service API key; a secure judge login/proxy is needed for independent access. |

## Next steps in priority order

### 1. Provision isolated voice evaluation data

The existing dedicated staging lead remains the primary test account. No payout was present for it, so a request about wages correctly returned the safe “not available yet” message. To exercise the positive earnings path and special authorization cases, run the additive fixture script from the repository root in PowerShell:

```powershell
Set-Location "D:\Coding god\Sakhi_Sutra"
git pull --ff-only origin Devansh
$env:SAKHI_ENVIRONMENT = "staging"
$secureDbUrl = Read-Host "Paste the staging Postgres External Database URL" -AsSecureString
$env:SAKHI_DATABASE_URL = ([System.Management.Automation.PSCredential]::new("staging-db", $secureDbUrl)).GetNetworkCredential().Password
try {
  py scripts\provision_staging_voice_eval_fixtures.py --confirm-staging
}
finally {
  Remove-Item Env:SAKHI_DATABASE_URL -ErrorAction SilentlyContinue
  Remove-Item Env:SAKHI_ENVIRONMENT -ErrorAction SilentlyContinue
  Remove-Variable secureDbUrl -ErrorAction SilentlyContinue
}
```

Get the External Database URL from the **staging PostgreSQL resource** in Render. The script refuses non-staging/non-Render targets, is additive and idempotent, and does not reset staging or rotate the primary member PIN. It creates a regular non-lead test account, a separate lockout account, and an earnings account with synthetic approved hours and payout. It prints generated PINs once; keep them out of Git and messages. The synthetic earnings fixture should return Rs 5,000 earnings and a Rs 4,750 last payout. No Render service redeploy is needed for the direct database insert.

### 2. Run the Voice Agent evaluation and update its matrix

Use the isolated staging voice app/agent and the exact case definitions in `docs/voice-agent-evaluation.csv` (VA-01–VA-30). The fixtures support the earnings, non-lead count rejection, and lockout cases. Use a fresh consent/verification for each independent call, a unique day for each positive hours write, and separate test accounts for lockout. A locked evaluation account can be rotated/unlocked by rerunning the fixture command with `--rotate-evaluation-pins`; this rotates only the additional evaluation accounts, not the primary member.

Record `PASS` only when supported by a sanitized trace or dashboard/record evidence. Mark unsupported telephony/DTMF checks as not required/out of scope for this prototype, consistent with the chosen WebRTC PWA scope. Never include PINs, API keys, session tokens, or personal data in evidence. The evaluation file currently says `NOT_RUN`; earlier informal successes are not automatically recorded as completed cases.

### 3. Close Recovery Agent live gaps

Run RA-12–RA-19 only if the isolated scenario and time allow. Otherwise retain their `NOT_RUN` live status and state that unit coverage passed but those live scenarios were not exercised. Do not mark a case passed just because the unit test passes.

### 4. Deploy and verify the buyer journey

In the Render Next.js worker service, set `SAKHI_API_BASE` to the staging API, set `SAKHI_API_KEY` as a server-only secret, set `NEXT_PUBLIC_USE_MOCK=false`, and set `SAKHI_BUYER_LINKS` to a JSON object mapping a long random URL token to `lyzr-staging-test-order`. Open `/buyer/<token>` and verify that the order view contains only public order-level fields. In the leader dashboard's Order health page, publish a sample; approve it through the buyer link and confirm the status changes in both views. Then request delivery confirmation from the leader dashboard, confirm through the buyer link, and confirm persisted state and ledger entries. Do not paste the buyer token or API key into Git or public messages. Generate a fresh full-order Excel/PDF after settlement and compare totals. Confirm QR-to-ledger only if that feature is in the required handoff.

### 5. Complete deployment, privacy, and field checks

Confirm API, worker PWA, and dashboard show Live and use the same staging API/database. From the phone, create one test action; from the laptop, verify the corresponding Today/Call log record and approve/reject it. Arrange an SHG leader review if available. Review the consent wording and Lyzr provider retention settings; the app's event log does not store audio/transcripts, but that alone does not establish provider-side retention behavior.

For independent judge access, use a separate judge identity/session or an authenticated backend proxy. Do not place `SAKHI_API_KEY` in publicly served JavaScript or hand out the shared key. If a controlled operator-led demo is acceptable, no new public credential path is needed.

### 6. Run one final clean end-to-end rehearsal

Use one controlled scenario and the same staging order throughout:

1. Start from the buyer/order and show quote/costing and cash-flow consequences.
2. Propose and lock group rules, propose/approve teams, and show the daily target.
3. Show a worker consent/verification, prepared message, confirmed hours or count, and end the call.
4. Refresh the hosted leader dashboard, find the pending record in Today, and approve it.
5. Show the Recovery Agent's calculated options, saved trace, and leader decision (if the selected scenario has a shortfall).
6. Draft and approve settlement, verify the ledger, and export the report.
7. Confirm the buyer-facing view reflects the persisted sample/delivery transitions and only allowlisted order-level fields.

Do not use **Reset demo data** on a shared environment during this rehearsal. Keep test activity in isolated staging or a local database.

## Evidence and limitations

- Previous project notes report Python checks passing (201 tests), buyer tests passing (2 tests), voice-template validation passing, and a Next.js production build succeeding. These were not rerun as part of this status update.
- Local dashboard settlement/export, staging voice calls, count/callback visibility, and dashboard review are owner-reported. See `docs/prototype-closeout-status.md`, `docs/lyzr-voice-feasibility.md`, and `documentation/testing_report.md` for claim limits.
- Voice-agent tool definitions and prompt live in the Lyzr workspace, outside Git. Keep them on staging and use per-call session headers for protected operations.
- This is a demo-data workflow prototype. It does not establish participant acceptance, production-grade worker identity, automated photo QA, PSTN calling, or real payments.

## Related instructions

- Isolated staging setup and test fixtures: `docs/staging-voice-testing.md`
- Buyer portal Render setup and staging walkthrough: `docs/buyer-portal-deployment.md`
- Phone installation and dashboard connection: `docs/worker-voice-pwa.md`
- Voice evaluation matrix: `docs/voice-agent-evaluation.csv`
- Recovery evaluation matrix: `docs/recovery-agent-evaluation.csv`
- Overall judge-facing claims and demo sequence: `docs/prototype-closeout-status.md`
