# Testing report: integrated branch

Last local integration run: 2026-12-10, Windows, Python 3.14.

## Verified in this workspace

| Command | Result |
|---|---|
| `.venv\\Scripts\\python.exe -m unittest discover -s tests -v` | **189 passed, 0 failed** |
| `.venv\\Scripts\\python.exe phone-experience/template_validator.py` | OK |
| Import `app.main` and construct FastAPI application | OK |

Node.js and npm are not installed in this workspace, so the buyer portal's `npm test` and Next.js build could not be run here. The buyer proxy and browser flow have not been checked against the live Render service.

## Limits of these checks

The Python integration tests use `tests/fake_backend.py`, a stand-in for HTTP contract behavior. They cover authentication headers, common status handling, lockout, voice read-back, hours conversion, quality checks, and report reconciliation. They do not verify a live telephony call, provider keypad capture, real photo evaluation, or the buyer portal.

## NOT verified
* Person 4's `integration/live_smoke_test.py` against the Render backend.
* Telephony, Lyzr, a real phone call, keypad capture, stop-recording, 30-day deletion.
* Photo evaluation (no photos, no model call); evaluation table is still pending.
* Next.js build, the buyer server route against a running backend, buyer link in a browser.
* The sentence fixture (`backend_sentences_fixture.json`) was transcribed by hand from the source, not captured live.
* Reports from real settlement data (needs a real draft response; missing fields are shown as NOT AVAILABLE).
* Field interviews, usability test, screenshots, video.

## Known backend gaps found (details in `documentation/integration.md`)
Stub `GET /api/calls` and report route; no `team_id` from verify; hours in hundredths; no consent route; sentences differ from Appendix C; buyer sessions receive full costing; no quality list/review/photo routes; report inputs not stored.
