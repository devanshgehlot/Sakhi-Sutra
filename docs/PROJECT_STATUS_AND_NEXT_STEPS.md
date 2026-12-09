# Sakhi Sutra — Project Status and Next Steps

**Prepared:** 10 December 2026  
**Purpose:** Handoff summary for the team; this records what is integrated, what still needs work, and a practical order for finishing it.

## Current state

- The shared integration branch is `integration/team-work`.
- The latest integration commit is `6a14495` (`Complete leader quality and voice review views`). It is pushed to `origin/integration/team-work`.
- This branch includes the Devansh baseline, Person 3's dashboard branch, and Person 4's modules, plus integration fixes. It has **not** been merged into the deployment branch by this work.
- The working tree was clean after the push.
- Python verification: **192 tests pass**. `phone-experience/template_validator.py` reports `Voice templates: OK`.
- Node.js was unavailable in the integration workspace, so the Next.js buyer portal build and browser-level JavaScript checks have not been run here.

## What the project contains

Sakhi Sutra is a prototype SHG order workflow for quoting and costing an order, planning its cash flow, agreeing rules and team allocation, tracking work and quality, handling recovery options, and preparing a group settlement. It also includes voice-oriented member workflows, a buyer view, a leader dashboard, and optional Lyzr Recovery Agent integration.

Main components:

- `app/`: FastAPI API, SQLAlchemy models, demo seed, quote/costing, cash flow, rules/votes, team planning, daily targets, quality, risk, recovery proposals, ledger, attendance, disputes, payout/settlement, and voice routes.
- `dashboard/`: static leader dashboard, served without a JavaScript build step.
- `phone-experience/`: voice flow, PIN and spoken-digit handling, English message templates/renderer, backend client, call-log helper, and conformance notes.
- `quality-check/`: checklist and quality-review adapters/helpers. Automated image evaluation is not connected to a real provider.
- `exports/`: backend-backed Excel/PDF report-building code and report schema. The API report-download route is still a stub.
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
- Report builder can produce Excel/PDF from supplied backend figures and marks unavailable data instead of inventing it. The report API endpoint has not yet been wired to generate downloads.
- Buyer portal and public-token integration scaffolding are present; sensitive API credentials remain server-side in the real buyer path. Buyer actions are still mock-only.
- Pushed call-log route work now allows the report helper to receive persisted event rows.

## Remaining work

### Person 1 — backend owner work (planned for the next work session)

Use the original handoff and Person 1 checklist as the source of truth. At minimum, coordinate/decide these identified gaps:

1. Review the current integrated API against the handoff, including authentication, validation, ledger behavior, and response shapes.
2. Decide and implement the agreed consent flow. `Member.consent_voice` exists but is not set by the current voice routes, and consent is not persisted as a per-call event.
3. Resolve the voice-contract details that affect Person 2's tools: verify's returned member/team context, integer hundredths for hours, and any required API shape changes. Update the Lyzr OpenAPI tools after the API contract is finalized.
4. Implement the report download endpoint if downloadable reports are required through the application. `GET /api/orders/{order_id}/report` currently returns a stub; the report builder is currently a separate Python module.
5. Confirm deployed database persistence and configuration before relying on Render state.
6. Re-run the entire suite after changes. The handoff's completion condition is one command running the complete suite successfully.

### Person 2 — Lyzr setup and voice-tool verification

1. Confirm the custom OpenAPI tools point at the current Render base URL and current voice OpenAPI document (`/openapi/voice.json`).
2. Configure the service key as a static secret/header and pass the member `session_token` as `X-Voice-Session` on later member calls; never ask the model to produce either secret.
3. Update tools for any Person 1 API changes (notably consent, team context, or decimal hours).
4. Run a real Lyzr test call after the backend deployment and check the service logs for the request. Keep test data and member PINs private.

### Person 3 — dashboard finishing and review

1. Run the static dashboard against the integrated API and walk through each screen: connect, quote, cash flow, rules, allocation, Today, quality, recovery traces, call log, voice preview, health, fairness/ledger, settlement.
2. Confirm API errors, loading/empty states, responsive behavior, and leader-only access. Fix any integration issues found.
3. When the report endpoint is ready, wire the dashboard export buttons to the actual binary response and verify both Excel and PDF downloads.
4. Check the buyer journey with Person 4's portal and agree which actions are intentionally mock-only versus backed by the API.

### Person 4 — external/user-facing tasks

These cannot be completed by writing code alone and must not be represented as done until actually performed:

1. Conduct the planned field interviews and usability tests; record real findings and design changes, without fabricating participant quotes or outcomes.
2. Obtain/configure an approved telephony provider and number, then test an inbound call and keypad/spoken-digit experience with consent.
3. Agree the consent wording and persistence with Person 1; the current database/API does not persist consent.
4. Supply real quality/photo evaluation assets and an approved model/provider configuration if automated photo evaluation is required. Until then, quality checks are human-entered.
5. Complete the leave-behind/WhatsApp mock, demo deck/video, and other handoff deliverables that are not present in the integrated branch.
6. If real provider accounts, phone numbers, participant photos, or deployment secrets are needed, coordinate access with the owner; do not commit credentials or personal data.

## Integration and release sequence

1. Each person reviews `integration/team-work` and reports any branch-specific work not included there. The previously fetched remote branches had no newer commits at the time of integration.
2. Person 1 completes and pushes backend changes to a working branch; update this integration branch through a reviewed PR/merge and resolve API contract conflicts together.
3. Person 2 updates Lyzr tools to the final deployed OpenAPI/auth contract; Person 3 validates dashboard flows; Person 4 completes the real-world items that are feasible for the project timeline.
4. Run from the repo root:

   ```powershell
   .\.venv\Scripts\python.exe -m unittest discover -s tests -v
   .\.venv\Scripts\python.exe phone-experience\template_validator.py
   ```

   Also run the buyer portal's package build/tests with Node.js/npm installed. The current integration machine did not have Node.js, so that check is still outstanding.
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

The integration branch is a working combined prototype, not evidence that external field validation, a real telephone service, consent persistence, production report downloads, or the final deployment review are complete. Use the checklists above to assign owners and close those items before calling the full project done.
