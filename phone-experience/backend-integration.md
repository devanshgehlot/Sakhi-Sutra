# Phone experience <-> Person 1's backend

Verified from `docs/api-contract.md`, `app/routers/voice.py`, `voice_security.py`, `seed.py`, `dependencies.py`. **Not yet run against the real backend** (run `python integration/live_smoke_test.py`).
Code: `voice_backend.py` (one call, step by step), `backend_conformance.py` (sentence check), `../integration/sakhi_client.py` (HTTP).

## The call, mapped to routes
| Call step | Route | What the code does |
|---|---|---|
| Consent, before ID + PIN | `POST /voice/consent {accepted, language}` | Accepted: signed short-lived `consent_token`. Declined: no token; stop before asking for ID/PIN. |
| ID + PIN | `POST /voice/verify {member_id, pin, consent_token}` | 200: signed `session_token`, role, and active team context. 401: wrong PIN (detail contains "Attempts remaining: N"; **we never speak that**, we use our own words). **423: locked after the 3rd wrong try**: the call ends kindly. A correct PIN after lockout still returns 423 |
| Menu 1, 2, 3 | `GET /voice/message?member_id&topic&language` + `X-Voice-Session` | the returned `text` is spoken **verbatim**. Refused if `ready_to_speak` is not true or the member differs |
| Menu 4 (member) | `POST /voice/log-hours {member_id, team_id, hours, read_back_confirmed:true}` | sent only after her "yes". `hours` is decimal hours (e.g. `4.5`); the API stores exact integer hundredths (`450`). Provisional until the leader confirms. A second report for the same day is 409 |
| Menu 4 (team lead) | `POST /voice/report-count {member_id, team_id, qty, read_back_confirmed:true}` | 403 unless she is that team's lead |
| Menu 5 | `POST /voice/dispute {member_id, note?}` then message `dispute_ack` | |
| Menu 0 / anything else | `POST /voice/callback {member_id}` then message `callback_ack` | |
| Every event | (backend) writes a `call_log` row itself | one row per event, one step each: `verify`, `message:<topic>`, `log_hours`, `report_count`, `dispute`, `callback` |

## PIN lockout (Task 4)
The backend counts failures and locks at three (423). `pin_flow.PinSession` mirrors this with the exact words in `pin-flow.md`; if the server says locked, the call locks immediately.
Silence and unclear digits never count as a wrong PIN. A network failure is not a wrong PIN either: the call ends with the callback sentence.

## Voice sentences: backend vs the approved templates (`voice_templates.yaml`)
Person 1's backend writes its own sentences and does **not** call `renderer.py`. `backend_conformance.py` compares them (hand-transcribed fixture today; live via the smoke test):

| Topic | Result | Difference |
|---|---|---|
| `todays_target`, `my_earnings`, `dispute_ack`, `callback_ack`, `errors` | matches Appendix C | |
| `my_hours` | **differs** | backend: "Your approved hours are {h} hours. ..."; Appendix C: "This week you worked {h} hours. ...". Backend sums ALL approved hours, not this week |
| `team_progress` | **differs** | backend omits "The team is {band_word} on time." (which has its own wording flaw, see README) |
| `payout_status` | matches, but | `status_word` is the raw status ("paused dispute", "paid confirmed", "draft"). Agree friendlier words |
| `my_earnings` vs `payout_status` | inconsistent | earnings = net + surplus_share; payout = net only |
Decision for the team: either Person 1 adopts `renderer.py` (single source) or the YAML/Appendix C is changed to match the backend. The agent reads the backend text either way.

## Gaps found: who must act
**Person 1**
1. `/voice/verify` now returns `team_id` when the member has exactly one active team, plus a `teams` list for current assignments.
2. `hours` is decimal hours at the voice API boundary (e.g. `4.5`) and is converted exactly to integer hundredths for storage. Person 2 should pass the decimal value directly; never ask the language model to convert units.
3. `POST /voice/consent` records accepted/declined consent before PIN verification. Accepted consent returns a short-lived token that `/voice/verify` now requires. A successful PIN links the consent event to the member and sets `Member.consent_voice`.
4. `GET /api/calls?limit=100` returns persisted `CallLog` event rows (one row per event). Audio and transcript capture are still not implemented.
5. `/voice/dispute` is not tied to a payout line (`payout_line_id` is null) while the PDF says a dispute pauses one line (the statement-ack and `/api/disputes` routes do that).
6. The `/voice/verify` 401 text contains a number ("Attempts remaining: 2"); fine for logs, must not be read aloud.
7. Sentences differ from Appendix C (table above). 8. `.env.example` uses `DATABASE_URL`/`CORS_ORIGINS` but settings read `SAKHI_`-prefixed names, and the API key silently defaults to a public development value if unset: set `SAKHI_API_KEY` on every deployment.
**Person 2 (Lyzr)**: set `X-API-Key` as a static tool header (do not let the model fill it); read and team-approve the consent line, call `/voice/consent`, stop if declined, pass `consent_token` into verify, then pass verify's `session_token` as `X-Voice-Session` on member tools; read `text` verbatim; never read the "Attempts remaining" detail; keypad capture still unconfirmed; do hours conversion in code, not in the model.
**Person 3**: call-log screen reads `GET /api/calls`; transcript references remain empty unless a future telephony provider records them.
