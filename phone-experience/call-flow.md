# Phone call flow (P0 Task 2). English baseline.

Source: PDF v2 Section 4.9 and Appendix A. **Status: written, NOT yet approved by the team and NOT yet tested on a real call.** Wording marked ⚠ is
Person 4's draft (not in the PDF) and needs the team's approval. Sentences from Appendix C are NOT repeated here: the agent fetches them with `get_message`.

Style rules for every sentence: short, slow, kind. One idea per sentence. Pause after each question. Never rush or argue. Offer to repeat.
The agent never adds, rounds or calculates a number. It only reads text returned by our API, or repeats back the digits the caller said.

## The flow

| # | Step | What the agent says (English) | Notes |
|---|---|---|---|
| 1 | **Greeting** | "Hello. This is the phone helper for your work team." ⚠ | Agent speaks first (Lyzr setting, PDF 4.9 step 4) |
| 2 | **Consent line** (first call: full) | "This call is recorded to keep your work record correct. Only your leader can see it. You can ask me to stop recording at any time." ⚠ ("only your leader": confirm with Persons 1 and 3 who can open the call log) | Covers: what is recorded, who sees it, how to decline (PDF 4.10). Later calls: a shorter reminder is an open decision ⚠ |
| 2b | If she asks to stop | "Okay. I will stop recording." ⚠ | Recording is optional. Log step `recording_declined`. Stopping the recording itself depends on Person 2 / Lyzr: **not confirmed** |
| 3 | **Language** | Only languages that passed verification. With English only, skip the question and say: "We will speak in English." ⚠ | Hindi/Kannada: add only after a native speaker approves the sentences AND the Day 1 call passes (PDF 4.10) |
| 4 | **ID** | "Please type your ID on the phone keypad." | Keypad preferred. Spoken fallback: see `pin-flow.md` |
| 5 | **PIN** | "Now please type your four number PIN on the keypad." | Never say a PIN aloud. Failure wording: `pin-flow.md` |
| 5b | Verified | "Thank you. You are logged in." | Nothing about amounts, hours or counts is said before this |
| 6 | **Main menu** | See "Menu" below | |
| 7 | **Read a prepared message** (keys 1, 2, 3) | Reads EXACTLY the text from `get_message` | Topics in the table below |
| 8 | **Report hours / count** (key 4) | See "Reporting" below | Provisional until the leader confirms |
| 9 | **Something is wrong** (key 5) | "Please tell me briefly what is wrong." Then calls `open_dispute`, then reads `dispute_ack` | |
| 10 | **Ask for a callback** (key 0, or anything unclear) | Calls `request_callback`, then reads `callback_ack` | |
| 11 | **Errors** | `errors` sentence, or the wording in `pin-flow.md` | |
| 12 | **Goodbye** | "Thank you for calling. Goodbye." ⚠ | Always log the call outcome |

## Menu (exactly the keys in the PDF)
A member hears: "Press 1 for today's target and your team's progress. Press 2 for your hours this week. Press 3 for your earnings and payout. Press 4 to report your hours today. Press 5 if something is wrong. Press 0 and I will ask your leader to call you back." ⚠

A team lead hears key 4 as: "Press 4 to report your team's piece count." ⚠ (the role comes back from the verify step; only a team lead can report a count)

| Key | Topic(s) read via `get_message` (in this order) |
|---|---|
| 1 | `todays_target`, then `team_progress` |
| 2 | `my_hours` |
| 3 | `my_earnings`, then `payout_status` |
| 4 | none: reporting (below) |
| 5 | none: dispute, then `dispute_ack` |
| 0 | none: callback, then `callback_ack` |

After each reading: "Press the menu number you want, or hang up." ⚠ If the API returns the fallback sentence, the agent reads it as-is.
Menu repeats at most twice, then goes to goodbye.

## Reporting (key 4)
1. Member: "How many hours did you work today? Please say the number." Team lead: "How many pieces did your team finish today? Please say the number." ⚠
2. Read-back (repeat only the number she said): "You said {number} hours. Is that right? Please say yes or no." ⚠ (team lead: "{number} pieces")
3. Only after "yes": call `log_hours` (or `report_count`). Then: "Thank you. Your leader will confirm it." (PDF Appendix A rule 6)
4. "No": ask once more, then offer the leader callback. Unclear: "Please say yes or no." (see `pin-flow.md`)
5. The entry stays provisional until the leader confirms (or it is auto-accepted by Person 1's rules). The agent never says an entry is approved.

## Never do
Say any amount, hours or count before verification. Guess or explain pay rules. Answer other questions: say "I will ask your leader to call you back" and call `request_callback`.

## Call log: what to record (one `call_log` row per call)
Contract fields: `member_id, ts, language, steps_taken, transcript_ref, outcome` (`id` set by Person 1's database). The contract has **no consent column**,
so consent is recorded as steps: `consent_line_played`, then `recording_accepted` or `recording_declined`. Suggested step names are in `call_log.py` (`KNOWN_STEPS`):
agree them with Persons 1, 2 and 3. Never put a PIN, ID or Aadhaar-like number in the log (`build_call_log` refuses 4+ digit numbers).
Recordings are optional and auto-deleted after 30 days. The log keeps only a transcript reference.

## Real backend notes (see `backend-integration.md`)
The backend writes one `call_log` row per call event itself and has **no consent endpoint**, so the consent steps in the table above cannot be recorded yet (Person 1).
Sentences for menu 1, 2 and 3 come from the backend's `GET /voice/message` and currently differ from Appendix C for `my_hours` and `team_progress`.

## Open items before this script is "approved"
1. Team reads it aloud and approves the ⚠ wording.
2. Person 2 confirms what Lyzr can do: keypad capture, stop recording on request, speaking pace, static `X-API-Key` header, passing `X-Voice-Session`.
3. Person 1: return `team_id` from verify; accept decimal hours or convert in code (backend wants hundredths); add a consent route/field; implement `GET /api/calls`. Details: `backend-integration.md`.
4. A real call test (not done): see `telephony-setup.md`. The backend wiring (`voice_backend.py`) is tested only against a stand-in server.
