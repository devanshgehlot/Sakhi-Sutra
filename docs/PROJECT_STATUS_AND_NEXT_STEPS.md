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
- The owner reports that the deployed worker PWA completed voice/text tests; callback and count entries appeared in Today and were leader reviewed. A later hours call still needs status-code diagnosis (duplicate same-day entry returns 409; session-header failures return 401). The latest combined voice/text playback change combined voice/text playback change is pending Render deployment.
- Recovery Agent live results: RA-01-RA-09 and RA-20 `PASS_LIVE`; RA-10-RA-11 `PASS_LIVE_TOOL`; RA-12-RA-19 `NOT_RUN` live and `PASS_UNIT`.
- See `docs/prototype-closeout-status.md` for limitations and remaining tasks. See `documentation/testing_report.md` for what these checks do and do not establish.

## Next actions

1. Deploy the latest `Devansh` commit to `sakhi-sutra-worker-voice`; test **Voice + text** in one session and test assistant audio on a second call. Use **Enable assistant sound** if the browser blocks autoplay.
2. Inspect the failed `log_hours` tool trace. Same member ID is fine; a duplicate member/team/day row returns HTTP 409. HTTP 401 means the current `X-Voice-Session` was missing, invalid, or expired. Do not weaken backend session checks.
3. Keep voice evaluation statuses honest. The 30-case matrix is still `NOT_RUN`; populate only with evidence-backed results. Recovery cases RA-12 through RA-19 are unit-only.
4. Resolve rubric needs for Pipeline mode, PSTN phone access, and DTMF; none is evidenced as complete. The installed PWA is WebRTC, not a dialable telephone service.
5. Field validation with an SHG leader and automated photo-quality evaluation remain incomplete. Buyer sample approval/delivery are mock-only; QR-to-ledger and a hosted judge dashboard need confirmation.
6. Final deployment checks: both staging services Live, phone-created actions visible in the same staging laptop dashboard, and no secrets or test PINs exposed in evidence.
