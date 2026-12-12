# Sakhi Sutra — Project Status and Next Steps

**Prepared:** 10 December 2026  
**Purpose:** Handoff summary for the team; this records what is integrated, what still needs work, and a practical order for finishing it.

> **Status notice (12 December 2026):** This document predates the merged voice-session fix (PR #5) and subsequent staging tests, so some statements below are stale. Use [prototype-closeout-status.md](prototype-closeout-status.md) as the current checklist. The current merged branch passes 201 Python tests and the voice-template validator.

## Current state

- The integrated baseline `integration/team-work` was merged into `Devansh` in PR #1.
- Current voice-contract refinements are on `feat/voice-openapi-contract`, based on the merged `Devansh` branch. This follow-up is not yet merged or deployed.
- The integrated baseline includes the Devansh work, Person 3's dashboard branch, Person 4's modules, Person 2's existing recovery integration, and integration fixes.
- Python verification for the current voice-contract branch: **200 tests pass**. `phone-experience/template_validator.py` reports `Voice templates: OK`.
- Node.js 22.23.2 was installed locally as an ignored portable tool. Buyer portal tests and production build pass; `npm audit` reports zero vulnerabilities. The lockfile is committed, while the local runtime and `node_modules` are ignored.

## What the project contains

Sakhi Sutra is a prototype SHG order workflow for quoting and costing an order, planning its cash flow, agreeing rules and team allocation, tracking work and quality, handling recovery options, and preparing a group settlement. It also includes voice-oriented member workflows, a buyer view, a leader dashboard, and optional Lyzr Recovery Agent integration.

Main components:

- `app/`: FastAPI API, SQLAlchemy models, demo seed, quote/costing, cash flow, rules/votes, team planning, daily targets, quality, risk, recovery proposals, ledger, attendance, disputes, payout/settlement, and voice routes.
- `dashboard/`: static leader dashboard, served without a JavaScript build step.
- `phone-experience/`: voice flow, PIN and spoken-digit handling, English message templates/renderer, backend client, call-log helper, and conformance notes.
- `quality-check/`: checklist and quality-review adapters/helpers. Automated image evaluation is not connected to a real provider.
- `exports/`: backend-backed Excel/PDF report-building code and report schema. The leader-only API download route now builds Excel/PDF from an existing settlement and does not mutate the order.
- `integration/`: HTTP client, integration notes, and live smoke-test script.
- Root Next.js app (`app` is the Python package; frontend app files are at repo root): buyer portal. Mock mode remains the default; buyer sample/approval and delivery actions are mock-only.

## Work completed and integrated

### Backend and Person 1 baseline already in the branch

- FastAPI service, models, database setup, seed/reset, contract and auth/session routes.
- Order creation/read, quote and costing, offer handling and below-floor override flow.
- Cash-flow scenarios, group rules and votes, team formation/approval, daily targets and Today queue.
- Attendance and team count submission/leader decisions, risk calculations, quality-check recording, settlement and payouts.
- Ledger hashing/verification and demo-only tamper route.
- Voice verification, protected member messages, hours/count reporting, disputes/callbacks, and call-event writes.
- Explicit consent is persisted before PIN verification. A signed short-lived one-use consent token is required by verify; success links the consent event to the member and returns active team context. Declines stop before member lookup. The consent wording remains a team-approved draft item.
- Excel/PDF report downloads are wired to saved settlement records; downloads require a leader session and a saved wage run. GET does not draft or alter a settlement. The settlement event now preserves unallocated pools for accurate report reconciliation.
- A full unit suite exists and is currently passing. Person 1 should still compare these routes and edge cases against the handoff and finish the remaining owner-specific backend work below.

### Person 2 / Recovery Agent integration

- Backend Recovery Agent integration is present behind `LYZR_API_KEY` and `LYZR_AGENT_ID`.
- Recovery proposals use backend calculations for available options and numeric results; output validation checks supported values and retries once when appropriate.
- The agent proposal is saved for leader review. The agent cannot approve or execute a recovery action.
- Read-only shortfall and option-simulation tools, trace recording, and proposal routes are integrated.
- User-run Render evaluation exercised the shortfall, S1 recovery proposal, quality-sensitive projection, unavailable-helper rejection, and no-shortfall refusal. See `docs/recovery-agent-evaluation.csv` and `docs/recovery-agent-instructions.md`.
- The integration branch contains recovery number-validation and tool support. Lyzr workspace tool configuration and live agent behavior should still be checked by the person who owns that account.

### Person 3 dashboard work

The leader dashboard contains the quote/loss and override workflow, cash flow, rules voting, team allocation, Today queue, order health and simulation, settlement, and fairness/ledger view. The most recent integration added:

- A Call Log screen backed by real persisted voice-event rows.
- A Quality Checks screen for recording leader-reviewed sample counts and viewing recorded checks.
- A Recovery Traces screen showing saved inputs, tool calls, output, and validator result.
- A member-authenticated Voice Preview using the backend's prepared message text.
- An explicit, confirmation-gated demo ledger-tamper action.
- The necessary read-only API routes for call events, quality history, and recovery traces.

The call log records **events**, not full call recordings. Transcript references are empty unless a telephony integration supplies them. The quality UI records a leader's sample; it does not claim that a model reviewed a photo. Fairness figures remain neutral/unmeasured until the backend has historical entitlement records.

### Person 4 modules

- Voice workflow, PIN lockout behavior, digit parsing, exact decimal-hours conversion helper, voice templates, renderer, and template validation are present.
- Backend quality checklist/client helpers are present; an automated photo/model provider is not configured.
- Report builder can produce Excel/PDF from backend figures and marks unavailable data instead of inventing it. The API download route is implemented and tested against a saved settlement.
- Buyer portal and public-token integration scaffolding are present; sensitive API credentials remain server-side in the real buyer path. Buyer actions are still mock-only.
- Pushed call-log route work now allows the report helper to receive persisted event rows.

## Remaining work

### Person 1 — backend owner work (planned for the next work session)

Use the original handoff and Person 1 checklist as the source of truth. At minimum, coordinate/decide these identified gaps:

1. Review the current integrated API against the handoff, including authentication, validation, ledger behavior, and response shapes.
2. Review the implemented consent flow and approve or revise the wording before real calls. Consent is now persisted before PIN verification; decline stops before any member lookup.
3. Refresh Person 2's Lyzr voice tool schema and flow for `/voice/consent`, the required `consent_token`, and team context returned by verify. Confirm that service credentials remain in the tool configuration, not model prompts.
4. Review the report endpoint behavior: it downloads only from a saved settlement, marks unavailable source figures, and requires a leader session.
5. Confirm deployed database persistence and Render configuration before relying on live state; deployment itself has not been performed from this integration branch.
6. The current local completion check passes: `python -m unittest discover -s tests -q` (200 tests), `phone-experience/template_validator.py`, `npm test`, `npm run build`, `node --check dashboard/app.js`, and `npm audit`.

### Person 2 — Lyzr setup and voice-tool verification

1. Refresh the custom OpenAPI tool from `/openapi/voice.json`; it now has the full Render server URL, Appendix A operation IDs, response schemas, and documented auth.
2. Configure `X-API-Key` as a static secret. Protected member calls also require `X-Voice-Session`; never ask the model to produce either secret. `log_hours` now accepts decimal hours such as `4.5`.
3. Update the voice agent flow to read the team-approved consent wording, call `/voice/consent`, stop on decline, and pass the returned consent token to `verify_member`. Use the team context returned by verify where needed.
4. Run a real Lyzr test call after the backend deployment and check the service logs for the request. Keep test data and member PINs private.
5. Do not use a fixed PIN on the shared Render demo database for integration testing. The current seeded IDs/PINs are shared demo credentials and reset changes shared data. Use the isolated in-memory tests, or create a separately configured staging service and database before issuing a dedicated test member.

### Person 3 — dashboard finishing and review

1. Run the static dashboard against the integrated API and walk through each screen: connect, quote, cash flow, rules, allocation, Today, quality, recovery traces, call log, voice preview, health, fairness/ledger, settlement.
2. Confirm API errors, loading/empty states, responsive behavior, and leader-only access. Fix any integration issues found.
3. Verify both Excel and PDF dashboard downloads against a saved settlement. The backend download endpoint is now implemented.
4. Check the buyer journey with Person 4's portal and agree which actions are intentionally mock-only versus backed by the API.

### Person 4 — external/user-facing tasks

These cannot be completed by writing code alone and must not be represented as done until actually performed:

1. Conduct the planned field interviews and usability tests; record real findings and design changes, without fabricating participant quotes or outcomes.
2. Obtain/configure an approved telephony provider and number, then test an inbound call and keypad/spoken-digit experience with consent.
3. Agree the consent wording with Person 1 before real calls; the backend now persists consent choices, but the current text remains a draft.
4. Supply real quality/photo evaluation assets and an approved model/provider configuration if automated photo evaluation is required. Until then, quality checks are human-entered.
5. Complete the leave-behind/WhatsApp mock, demo deck/video, and other handoff deliverables that are not present in the integrated branch.
6. If real provider accounts, phone numbers, participant photos, or deployment secrets are needed, coordinate access with the owner; do not commit credentials or personal data.

## Integration and release sequence

1. Each person reviews the updated `integration/team-work` branch and reports any branch-specific work not included there. The previously fetched remote branches had no newer commits at the time of integration.
2. Review this integration changeset, then merge the integration branch through the team's PR process; resolve any remaining API contract issues together.
3. Person 2 updates Lyzr tools to the final deployed OpenAPI/auth contract; Person 3 validates dashboard flows; Person 4 completes the real-world items that are feasible for the project timeline.
4. Run from the repo root:

   ```powershell
   .\.venv\Scripts\python.exe -m unittest discover -s tests -v
   .\.venv\Scripts\python.exe phone-experience\template_validator.py
   ```

   The buyer portal checks also pass locally with Node.js 22: `npm test`, `npm run build`, `node --check dashboard/app.js`, and `npm audit`.
5. Review the PR diff and test output. Merge into the deployment branch only after the team agrees the shared contract is stable.
6. Deploy through Render, wait for the service to become healthy, then smoke-test the deployed API and dashboard. Do not assume pushing the integration branch deploys it: the deployment branch/configuration must be checked.
7. Keep the deployed database on persistent storage and verify environment variables/CORS origins. Use fake/demo data for demonstrations unless consent and data handling are agreed.

## Useful deployed endpoints and auth

Current known Render service: `https://sakhi-sutra-api.onrender.com`

- Health: `GET /health`
- Main API schema: `GET /openapi.json`
- Voice tool schema: `GET /openapi/voice.json`
- Recovery tools schema: `GET /openapi/agent-tools.json`
- Contract requests use `X-API-Key`.
- Leader API calls also use a leader session in `X-Sakhi-Session` after `POST /api/auth/leader`.
- Member voice calls require `X-Voice-Session` after `POST /voice/verify`.
- Do not publish real API keys, member PINs, or session tokens in chat, screenshots, source control, or public tool descriptions.

## Team handoff note

The integration branch is a working combined prototype. Consent persistence and report downloads are implemented and locally tested; the consent wording still needs team approval. External field validation, a real telephone service, live Lyzr tool refresh, Render deployment/configuration review, and a browser review of the actual dashboard export controls remain outstanding. Use the checklists above to assign owners and close those items before calling the full project done.
