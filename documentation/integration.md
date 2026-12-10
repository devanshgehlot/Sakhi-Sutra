# Integration status: Person 4 <-> Person 1's backend (PDF v2 + `docs/api-contract.md`)

Updated against the integrated backend. Automated contract tests run locally; the live Render contract should be refreshed after the voice OpenAPI changes are deployed.
Your live check: `python integration/live_smoke_test.py` (see `integration/README.md`). Auth: every route needs `X-API-Key`; voice routes need `X-Voice-Session`; leader routes need `X-Sakhi-Session` (from `POST /api/auth/leader`).

## Endpoint by endpoint
| Endpoint | Real behaviour (from the code) | Person 4 status |
|---|---|---|
| `POST /voice/verify` | Requires accepted consent token; 200 session token, role and team context; 401 wrong PIN; **423 locked after 3 failures** | Connected (`voice_backend.login`, `pin_flow`); stand-in tested |
| `GET /voice/message` | returns ready sentence; only the caller's own record | Connected: spoken verbatim; drift check vs templates |
| `POST /voice/log-hours` | hours = decimal hours (e.g. `4.5`); stored as integer hundredths; needs `team_id` and `read_back_confirmed`; provisional; 409 if already reported | Connected with exact decimal conversion and team context |
| `POST /voice/report-count` | team lead only; read-back required | Connected |
| `POST /voice/dispute`, `/voice/callback` | recorded; backend writes the call log | Connected (acknowledgement sentence from backend) |
| `POST /api/quality-checks` | leader session; body `{"data":{...}}`; no tag/cause-code validation; `decided_by` from session | Connected (`backend_quality.record_quality_check`) |
| `GET /api/calls` | Returns persisted voice event rows; no audio/transcripts are stored | Connected |
| `GET /api/orders/{id}/report` | Leader-only Excel/PDF download from a saved settlement | Read-only; returns 409 until a wage run exists |
| `GET /api/ledger/verify` | `{ok, first_broken_seq, entries_checked, last_valid_hash}`; needs key + leader session | Connected: result printed in Excel and PDF |
| Buyer: `POST /api/auth/buyer`, `GET /api/orders/{id}` | buyer session is order-scoped | Connected through a server route (key stays server-side); **response includes full costing** |

## What is connected and how
* **Phone experience:** `phone-experience/voice_backend.py` runs a whole call. The renderer is **not** called by the backend (it has its own sentences); `backend_conformance.py` compares them with `voice_templates.yaml`. Differences found are in `phone-experience/backend-integration.md`. No earnings, hours or risk are calculated by an LLM or by this code; decimal hours are converted exactly and stored as hundredths.
* **Quality check:** sends human-confirmed checks; uncertain photo results are routed to the leader and **not** recorded; pattern flag is plain code over the Today queue. No photo endpoint was invented.
* **Reports:** `exports/backend_report.py` builds Excel/PDF from the settlement draft response, cross-checked with each member's statement (a mismatch stops the report), plus ledger verification and planned costing. Missing data is printed as NOT AVAILABLE with the reason.
* **Buyer link:** mock by default. Real mode goes through `app/api/buyer/[token]/route.js` (server only).

## What each teammate must add (found while integrating)
**Person 1**
1. `GET /api/calls` returns persisted event rows. Report downloads are implemented from saved wage-run and payout data; revenue received, actual materials, votes/overrides, and some dispute details remain unavailable unless separately persisted.
2. `/voice/verify` returns active team context; decimal hours are converted to integer hundredths in code. Verification now requires a consent token from `/voice/consent`.
3. Consent choices are persisted in the call log and linked to the member after successful verification. Team approval of the spoken wording remains outstanding.
4. Align `/voice/message` sentences with Appendix C or adopt `renderer.py`: `my_hours`, `team_progress`, raw `payout_status` words; `my_earnings` (net + surplus) vs `payout_status` (net only).
5. Stop returning `costing` (floor price, wage rates) to buyer sessions; add buyer progress/sample/delivery fields if the buyer link should show them.
6. Quality: a list route for past checks, a pending-review item, a `quality_flag` event, photo upload, the reference photo in the order response, and validation of `cause_code` / `defect_tag`.
7. `/voice/dispute` has no payout line; repeat `settlement/draft` returns no `surplus_total`; deployment: `SAKHI_API_KEY` silently defaults to a public development value, and `.env.example` names (`DATABASE_URL`, `CORS_ORIGINS`) do not match the `SAKHI_` prefix the settings read.
**Person 2 (Lyzr):** `X-API-Key` as a static header, `X-Voice-Session` from the verify reply, read `text` verbatim, never read "Attempts remaining", keypad capture, stop-recording, image-input result (decides how the photo check is called).
**Person 3:** call-log screen (after item 1.1), voice message preview, quality review screen, ledger page (the QR code currently points at an API route that needs a key and a leader session, so a phone scan is refused), buyer-link ownership.

## Needs real credentials or real-world testing (none are in this project)
Service API key for the live smoke test; telephony account and number; Lyzr account; a real call; native-speaker check for other languages; field interviews; usability test; 40 to 60 real photos and a model call.
