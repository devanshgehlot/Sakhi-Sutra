# ID and PIN capture (P0 Task 4)

**Status: wording, code and local tests done. NOT tested on a real call, and Lyzr keypad (DTMF) capture is NOT confirmed: Person 2's Day 1 test decides.**
This is not an authentication system. Person 1's `POST /voice/verify` checks ID + PIN, owns the real 3-failure lock and returns a session token.
`pin_flow.py` gives the exact words and a small, tested state machine so behaviour can be rehearsed with a fake verify function.

## Order of preference
1. **Keypad** for ID and PIN (spoken IDs get misheard and a PIN should not be said aloud).
2. **Spoken digits** only if keypad capture is unavailable: the caller says each digit slowly, the agent reads them back, she says yes or no.
3. **Leader fallback**: after repeated trouble the agent says the leader will call her, and the leader can enter hours or counts from the dashboard.

## Exact words (English). Source of truth: `SAY` in `pin_flow.py`
| Situation | The agent says |
|---|---|
| Ask ID (keypad) | "Please type your ID on the phone keypad." |
| Ask PIN (keypad) | "Now please type your four number PIN on the keypad." |
| Ask ID (spoken) | "Please say your ID, one number at a time. Say it slowly." |
| Ask PIN (spoken) | "Now please say your four number PIN, one number at a time." |
| Read-back of spoken digits | "I heard 1, 0, 0, 2. Is that right? Please say yes or no." |
| Yes/no not understood | "Please say yes or no." |
| Wrong PIN, 1st | "That PIN did not match. Please try again." |
| Wrong PIN, 2nd | "That PIN did not match. You have one more try." |
| Wrong PIN, 3rd = **lockout** | "I am sorry. That PIN did not match three times. To keep your record safe, I cannot go on. Your leader will call you. Goodbye." (then end the call) |
| Silence, 1st | "I did not hear anything. Please try again." |
| Silence, 2nd (assumption: 2) | "I still cannot hear you. Your leader will call you. Goodbye." (end call) |
| Unclear digits (keypad) | "I did not get that. Please press the numbers on the keypad." |
| Unclear digits (spoken) | "I did not catch that. Please say each number slowly, one at a time." |
| Unclear 3 times (assumption: 3) | "I am sorry, I cannot understand the numbers. Your leader will call you. Goodbye." (end call) |
| Verified | "Thank you. You are logged in." |

None of these sentences contains a computed number.

## Rules the code enforces (all in `tests/test_pin_flow.py`)
* Only a **wrong PIN** counts toward the 3 tries. Silence and unclear digits do not.
* After lockout the code never calls verify again, even if the right PIN is then given. If the server reports locked, the call locks at once.
* A PIN that is not exactly 4 digits is treated as unclear and is **not sent** to verify.
* Spoken parsing accepts digit words, numerals, "oh" for zero and filler words ("my pin is ..."). Any other word makes it unclear. English digits only (no other language is verified).
* Log steps (`pin_wrong`, `pin_locked`, `silence_end` ...) feed `call_log.steps_taken`. No PIN or ID is ever logged.

## Decision for the team: reading a spoken PIN back
The PDF says to read spoken digits back. A PIN read aloud can be overheard (a shared or family phone is a stated risk). Options: (a) read it back as the PDF says;
(b) `read_back(digits, kind="pin", mask=True)` says only "I heard 4 numbers for your PIN. Is that right?" (no digits spoken). The ID is always read back in full.
Recommendation: use keypad for the PIN and masked read-back if spoken.

## Real backend behaviour (Person 1's `POST /voice/verify`)
Member ID is the database id (1 to 10). Wrong PIN: HTTP 401 with "Attempts remaining: N". Third wrong PIN: HTTP **423** and the member stays locked (a correct PIN is refused afterwards). Success returns a signed session token (30 minutes) and the role.
`voice_backend.VoiceCall.login` uses these; our own wording is spoken (the backend's detail text is never read aloud). A bad service key or a dead server is **not** a wrong PIN.
The backend has no keypad/spoken distinction: the agent captures digits and sends them. No unlock route exists: the leader must reset (not built).

## Seed IDs and PINs (demo only)
`mock_seed_credentials.json` now copies Person 1's DEMO seed: member IDs 1 to 10, PIN = 1000 + ID (their README says these are prototype values and only salted hashes are stored). They are for local tests and rehearsal only. Never reuse a real person's PIN.

## What is still needed from others
* **Person 1:** return `team_id` from `/voice/verify` (the agent has no other way to learn it); an unlock route for a locked member (none exists today).
* **Person 2:** whether the Lyzr voice agent can capture keypad digits; if not, the spoken fallback above; where read-back is configured; how to end the call after the lockout sentence; send `X-API-Key` as a static header and `X-Voice-Session` from the verify reply.
