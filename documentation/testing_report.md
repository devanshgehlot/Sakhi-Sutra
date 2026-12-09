# Testing report: backend integration update

Sandbox: Node 22, Python 3.12, **no internet, no FastAPI**, so Person 1's backend could NOT be started and `npm install` / `next build` could NOT be run.

## Actually run (all passed)
| Command | Result |
|---|---|
| `python -m unittest discover -s tests -p "test_*.py"` | **145 run, 145 passed, 0 failed** |
| `npm test` (buyer privacy + backend order mapper) | **6 run, 6 passed** |
| `python phone-experience/template_validator.py` | OK |
| Buyer pages + new server route: syntax/import check (esbuild) | OK (5 files). **Not a Next.js build** |
| `python integration/live_smoke_test.py` with no key | exits with a clear config error |
| `python exports/build_backend_report.py --snapshot-json ...` | Excel + PDF built; PDF page 1 viewed |

## What the integration tests are (and are not)
New tests (client, voice call, quality, backend report) run over real HTTP against `tests/fake_backend.py`, **a stand-in I wrote from Person 1's code**. They prove: correct headers, bodies and status-code handling (401, 403, 409, 422, 423), 3-strike lockout, verbatim reading, read-back before saving, hours conversion, leader-session quality checks, report cross-checks and refusal on mismatch, no secret in snapshots.
They do **not** prove the real backend behaves the same. **The real check is `python integration/live_smoke_test.py` (PENDING: you run it).**

## NOT verified
* Any call to the real backend, the real Render deployment, or the real `/voice` OpenAPI spec as Lyzr sees it.
* Telephony, Lyzr, a real phone call, keypad capture, stop-recording, 30-day deletion.
* Photo evaluation (no photos, no model call); evaluation table is still pending.
* Next.js build, the buyer server route against a running backend, buyer link in a browser.
* The sentence fixture (`backend_sentences_fixture.json`) was transcribed by hand from the source, not captured live.
* Reports from real settlement data (needs a real draft response; missing fields are shown as NOT AVAILABLE).
* Field interviews, usability test, screenshots, video.

## Known backend gaps found (details in `documentation/integration.md`)
Stub `GET /api/calls` and report route; no `team_id` from verify; hours in hundredths; no consent route; sentences differ from Appendix C; buyer sessions receive full costing; no quality list/review/photo routes; report inputs not stored.
