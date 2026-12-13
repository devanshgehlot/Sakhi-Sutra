# Sakhi Sutra - Current project status

**Updated:** 13 December 2026
**Source of truth:** `prototype-closeout-status.md` for overall completion and judge-facing claims. This replaces the old 10 December branch handoff, whose branch/deployment statements are no longer current.

## Project in brief

Sakhi Sutra is a prototype workflow for a self-help group handling a bulk order: costing and buyer offer, cash-flow planning, group rules and team assignment, production/quality records, recovery choices, member voice access, settlement, reports, and a tamper-evident ledger.

The architecture follows the handoff's core rule: **AI proposes or speaks; code calculates; humans approve.** There are two agent integrations:

- A Lyzr Voice Agent configured in the Lyzr workspace uses the FastAPI voice tools. Its instructions/configuration are not stored in this repository. The owner reports successful staging Studio tests.
- A Lyzr Recovery Agent is invoked from the FastAPI service using `LYZR_API_KEY` and `LYZR_AGENT_ID`. The API supplies code-calculated shortfall/option results, validates the model's JSON, retries once, saves traces, and creates a proposal for leader review. The agent cannot approve or execute.

## Current implementation

- `app/`: FastAPI API, SQLAlchemy data model, demo seed, deterministic costing/cash flow/rules/team/risk/settlement engines, role/session checks, voice routes, quality and report endpoints, ledger, and Recovery Agent orchestration.
- `dashboard/`: static leader dashboard using the API, including Today queue, recovery decisions/traces, settlement, call events, voice preview, ledger, and exports.
- Root Next.js app: buyer view. Mock mode is the default; sample approval and delivery remain mock-only.
- `phone-experience/`: voice conversation helpers, PIN/number handling, message templates, and backend contract support. The root Next.js app now also contains an installable `/worker` WebRTC voice PWA; it is not a PSTN telephone service.
- `quality-check/`: leader-entered quality workflow. No automated image model/evaluation is configured.
- `exports/`: backend report generation and schema.

## Verified or reported

- Automated checks previously reported: Python suite 201 passed; voice template validator passed; buyer tests 2 passed; Next.js build succeeded.
- The owner reports exercising the local dashboard workflow through settlement, ledger verification, and PDF/Excel export. Export totals matched the displayed payout.
- The owner reports staging voice tool/authentication checks; hours and count were visible in the leader queue and approved.
- Recovery Agent live results: RA-01-RA-09 and RA-20 `PASS_LIVE`; RA-10-RA-11 `PASS_LIVE_TOOL`; RA-12-RA-19 `NOT_RUN` live and `PASS_UNIT`.
- See `docs/prototype-closeout-status.md` for limitations and remaining tasks. See `documentation/testing_report.md` for what these checks do and do not establish.

## Next actions

1. Deploy the pushed worker PWA and configure the Lyzr session broker on the staging API. Follow `docs/worker-voice-pwa.md`; Render uses manual deployment, so verify both services show Live.
2. Use the phone PWA and laptop dashboard against the same staging API/database. Confirm a phone work submission appears in Today for leader review and its event appears in Call log.
3. Resolve whether Pipeline mode, a real telephone number, and DTMF are rubric requirements. If unavailable, show the WebRTC/Studio fallback and state the limitation.
4. Record actual voice evaluation outcomes only when supported by sanitized traces. Keep unrun cases as `NOT_RUN`.
5. Prepare the final slide deck and fallback recording if they are not already stored outside this repo. Distinguish published secondary research from local interviews, do not claim automated photo inspection or real payment, and use the demo sequence in the closeout checklist.
