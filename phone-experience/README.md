# phone-experience: what the member hears (Person 4, P0)

Members use an ordinary phone call. A Lyzr voice agent (Person 2) answers, checks ID and PIN through Person 1's API, and **reads prepared sentences**. It never calculates anything.
This folder holds everything Person 4 owns for that: the call script, the telephony plan, the sentence templates, the renderer and the PIN/keypad flow.

| File | What it is | Status |
|---|---|---|
| `call-flow.md` | Full call script (greeting + consent, language, ID/PIN, menu 1/2/3/4/5/0, reporting, dispute, callback, errors, goodbye) | Written. Team approval and a real call test PENDING |
| `telephony-setup.md` | How to test Twilio / Plivo / Telnyx with Person 2, fallbacks, real-call checklist | Written. **No provider tested, no number exists** |
| `pin-flow.md` + `pin_flow.py` | Keypad-first ID/PIN, spoken-digit fallback, exact failure wording, 3-strike lockout logic | Written + unit tested. Lyzr keypad support unconfirmed |
| `voice_templates.yaml` | The 8 topics, English only, exact PDF Appendix C wording | Done |
| `renderer.py` | `render(member_id, topic, language, data)` for Person 1's `/voice/message` | Done + unit tested. Not yet called by Person 1's route |
| `template_validator.py` | Checks topics, variables, languages, no hard-coded amounts, sample renders | Done. Run it before every commit |
| `call_log.py` | Builds a `call_log` record in the contract shape (consent as steps) | Done + unit tested. Not yet connected to Person 1's route |
| `sample_voice_data.json` | **SAMPLE FIXTURE** values for the ten seeded members (tests only, not engine output) | Done |
| `mock_seed_credentials.json` | **MOCK** easy-to-say test IDs and PINs | Done. Agree real test values with Person 1 |
| `voice_backend.py` | One call against Person 1's REAL `/voice` routes (verify, read verbatim, hours/count with read-back, dispute, callback). **Tested only against a stand-in server** | Done; live check PENDING |
| `backend_conformance.py`, `backend_sentences_fixture.json` | Compares the backend's sentences with the approved templates and reports drift | Done (finds real differences) |
| `backend-integration.md` | Routes, headers, lockout, sentence differences, and the gaps for Persons 1, 2, 3 | Done |
| `build_call_mock.py` | Regenerates `field-validation/mymoney_mock.html` (a call mock for field conversations) | Done |

## Backend integration (new)
`voice_backend.py` drives a call against Person 1's real `/voice` routes (headers `X-API-Key` + `X-Voice-Session`, 3-strike lock, read-back before saving, hours as integer hundredths).
`backend_conformance.py` compares the backend's sentences with `voice_templates.yaml`. Read **`backend-integration.md`** first: it lists what matches, what differs and what is needed from Persons 1 and 2.
Not yet run against the real backend: use `python integration/live_smoke_test.py`.

## Run it
```
pip install pyyaml
python phone-experience/template_validator.py
python -m unittest discover -s tests -p "test_*.py"
```

## How Person 1 uses the renderer in `GET /voice/message`
```python
import sys; sys.path.insert(0, "phone-experience")   # or copy the folder into the backend package
from renderer import render, render_detailed

text = render(member_id, topic, language, data, session_verified=True)   # True ONLY after /voice/verify passed for THIS member
```
* `data` = the prepared values from your engines (integers for money and counts; `hours` may be like 4.5). The renderer inserts them as given.
* `session_verified` defaults to "not verified": protected topics then return "Please enter your ID and PIN first." and no figure.
* Missing / wrong-typed data, unknown topic, mismatched `member_id` in `data`: a polite fallback sentence, never a guess.
* Unsupported language: English baseline, and `render_detailed(...)["status"]` says `unsupported_language`.
* `band_word` comes from `band_to_word("low"|"medium"|"high")` (a plain lookup). `status_word` for `payout_status` is **not defined in the PDF**: Person 1 must decide the words.

Variables per topic (PDF Appendix C): `todays_target {stage, target, carry_over}`, `team_progress {stage, done, stage_qty, band_word}`, `my_hours {hours, pending_hours}`,
`my_earnings {net, pending}`, `payout_status {amount, status_word}`; `dispute_ack`, `callback_ack`, `errors` have none.

## Things the team must decide (found while building)
1. **Appendix C wording flaw:** `team_progress` is "The team is {band_word} on time." and the PDF maps low to "on time", so it renders "The team is on time on time." and "The team is late on time."
   I kept the PDF's exact wording because you asked for it. A one-line fix in the YAML (e.g. "The team is {band_word}.") needs the team's approval.
2. Consent wording and "only your leader can see it": confirm who can open the call log.
3. Whether the later calls repeat the full consent line or a short reminder.
4. Languages: English only. A language is added only after a native speaker approves every sentence and the Day 1 call test passes (add entries to the YAML, run the validator).

## Still needed from others
* **Person 1:** `/voice/verify` shape (+ role), calling `render`, passing `session_verified`, writing `call_log` rows (and where consent goes), the real seed IDs/PINs.
* **Person 2:** Lyzr keypad capture result, stop-recording behaviour, connecting the provider, the agent instructions with the exact sentences above.
* **Person 3:** call-log screen and the voice message preview (can reuse `render` output).
* **Real credentials needed for:** any real call (telephony account, number, Lyzr account). None are in this project.
