# Phone experience <-> Person 1's backend

Verified from `docs/api-contract.md`, `app/routers/voice.py`, `voice_security.py`, `seed.py`, `dependencies.py`. **Not yet run against the real backend** (run `python integration/live_smoke_test.py`).
Code: `voice_backend.py` (one call, step by step), `backend_conformance.py` (sentence check), `../integration/sakhi_client.py` (HTTP).

## The call, mapped to routes
| Call step | Route | What the code does |
|---|---|---|
| ID + PIN | `POST /voice/verify {member_id, pin}` | 200: signed `session_token` + `role`. 401: wrong PIN (detail contains "Attempts remaining: N"; **we never speak that**, we use our own words). **423: locked after the 3rd wrong try**: the call ends kindly. A correct PIN after lockout still returns 423 |
| Menu 1, 2, 3 | `GET /voice/message?member_id&topic&language` + `X-Voice-Session` | the returned `text` is spoken **verbatim**. Refused if `ready_to_speak` is not true or the member differs |
| Menu 4 (member) | `POST /voice/log-hours {member_id, team_id, hours, read_back_confirmed:true}` | sent only after her "yes". `hours` is an **integer in hundredths** (450 = 4.5 h). Provisional until the leader confirms. A second report for the same day is 409 |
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
1. `team_id` is required by log-hours/report-count, but no route tells the agent the caller's team (`/voice/verify` returns only `member_id` and `role`). Suggest returning `team_id` from verify, or defaulting it from the member's assignment (as `/voice/message` already does).
2. `hours` is in hundredths. A Lyzr model would have to turn "4.5" into 450: that is arithmetic by an LLM. Suggest accepting decimal hours (or `hours_text`) and converting in code. `voice_backend.hours_to_hundredths` is the exact-decimal reference.
3. **No consent route.** `Member.consent_voice` exists but nothing sets it, and `call_log` has no consent field or consent step. The consent line cannot be recorded server-side yet.
4. `GET /api/calls?limit=100` returns persisted `CallLog` event rows (one row per event). Audio and transcript capture are still not implemented.
5. `/voice/dispute` is not tied to a payout line (`payout_line_id` is null) while the PDF says a dispute pauses one line (the statement-ack and `/api/disputes` routes do that).
6. The `/voice/verify` 401 text contains a number ("Attempts remaining: 2"); fine for logs, must not be read aloud.
7. Sentences differ from Appendix C (table above). 8. `.env.example` uses `DATABASE_URL`/`CORS_ORIGINS` but settings read `SAKHI_`-prefixed names, and the API key silently defaults to a public development value if unset: set `SAKHI_API_KEY` on every deployment.
**Person 2 (Lyzr)**: set `X-API-Key` as a static tool header (do not let the model fill it); pass the verify `session_token` as `X-Voice-Session` on later tools; read `text` verbatim; never read the "Attempts remaining" detail; keypad capture still unconfirmed; do the hours conversion in code, not in the model.
**Person 3**: call-log screen reads `GET /api/calls`; transcript references remain empty unless a future telephony provider records them.
