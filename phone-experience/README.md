# Phone experience module

This folder contains a Python client-side call workflow for the FastAPI Voice API. It is not a telephony provider integration or a deployed voice agent. The current implementation is English-only and needs a caller to supply the member's team ID when recording hours or counts.

## Included files

- `voice_backend.py`: verifies a member, reads backend-prepared text verbatim, and submits hours/counts only after read-back confirmation.
- `pin_flow.py`: parses spoken or keypad digits, rejects malformed PINs, and mirrors the backend's three-failure lockout.
- `voice_templates.yaml` and `renderer.py`: English sentence templates and a guarded local renderer. The API currently renders its own messages; it does not call this renderer.
- `backend_conformance.py` and `backend_sentences_fixture.json`: report differences between the API's current wording and the local templates. The fixture is hand-transcribed, not captured from a live call.
- `call_log.py`: validates proposed call-log records and reads the backend call-log response. The backend currently owns event logging; this helper does not write call rows.

## Run locally

From the repository root, install the project requirements and run:

```powershell
.\.venv\Scripts\python.exe phone-experience/template_validator.py
.\.venv\Scripts\python.exe -m unittest discover -s tests -p test_*.py -v
```

To call the real API, set `SAKHI_API_BASE` and `SAKHI_API_KEY` in the process environment and run `python integration/live_smoke_test.py`. That script can access the live service and may create a voice session; use its documented read-only options unless you intend to modify demo data.

## Current limits

- No phone number, telephony provider, keypad capture adapter, or real-call test is included.
- The PIN and phone logic is tested against a stand-in backend; a real-provider run remains outstanding.
- Consent choices are persisted as call-log events and accepted consent is required before PIN verification. The consent wording is a draft that needs team approval before any real calls. `GET /api/calls` returns persisted event rows, not recordings; transcript references remain empty.
- Voice templates are a prototype; compare them with `backend_sentences_fixture.json` before using the local renderer.
