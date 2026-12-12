# Lyzr voice feasibility note

**Purpose:** Record the Workstream A feasibility checks and explicit fallback decisions.
**Status:** Updated from the team's reported and observed staging tests on 12 December 2026. Items marked not tested are not pass results.

## Results and decisions

| Check | Status | Evidence / decision |
|---|---|---|
| Lyzr account and credits | PARTIAL | Friend reported about 140 credits at initial setup. Current balance and usage by voice minute/tool run have not been recorded; check the Lyzr Usage page before the demo. |
| Studio voice test | PASS, reported | Consent, member verification, and subsequent voice-tool testing were exercised in Playground. The user reports all seven staging actions work. This was not an inbound telephone call. |
| Public API tool/authentication | PASS | Direct staging API-key authentication succeeded. Consent and verify succeeded in Lyzr. The current voice spec documents the required per-call `X-Voice-Session`; user tested voice actions after refreshing the tools. Do not record token/key values. |
| Protected write persistence | PASS | Staging Today queue showed 4.5 hours and a count of 3 from the voice test member. Leader approved both. |
| Pipeline mode | NOT CONFIRMED / MISMATCH | The shared agent-builder screenshot showed Realtime selected, while the Team Handoff and Person 2 split specify Pipeline. Confirm the final agent mode against the rubric; if Pipeline is mandatory, switch/configure and retest before claiming completion. |
| Keypad / DTMF capture | NOT TESTED | Test in a supported telephony flow. Current Playground tests used spoken input. Fallback: spoken digits with read-back and leader support. |
| Real phone number / inbound call | NOT TESTED | No provider number or inbound call was confirmed. Try provider feasibility only if available within project time. Fallback: Studio test call plus a recorded demo video; do not describe it as a live phone call. |
| Hindi / Kannada speech | NOT TESTED | No native-speaker validation was reported. Decision: ship English baseline only and label other languages roadmap items. |
| Image input feasibility | NOT TESTED | No Lyzr image-input experiment or photo evaluation was reported. Decision: quality remains human-entered; do not claim automated photo inspection. |
| Voice scenario evaluation | INCOMPLETE | No evidence of a completed 30-scenario pass/fail evaluation table. Use `voice-agent-evaluation.csv`; report only runs with actual evidence. |

## Security and session behavior

- `verify_member` returns a signed `session_token` with a 30-minute lifetime (`voice_session_minutes` setting).
- Protected voice calls require that token as the dynamic `X-Voice-Session` header. The service key remains a separate static `X-API-Key` tool secret.
- Backend logging records only `header_present` and `token_valid` booleans. Never copy keys, PINs, or session tokens into this note, screenshots, or evaluation rows.

## Minimum demo fallback

Use the existing Studio/Playground flow against staging or the isolated demo. Show consent, successful verification, one prepared message, a read-back-confirmed hours/count entry, and leader review. Keep a screen recording as fallback only after checking that it contains no secrets or personal data. The actual participant/research and live-phone limitations must be stated plainly.
