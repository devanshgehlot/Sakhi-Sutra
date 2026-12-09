# Person 4 module: Sakhi Sutra (Team ERR0R). Updated for handoff PDF v2

Members use an ordinary **phone call** (a Lyzr voice agent built by Person 2, using Person 1's API). There is no worker app. This module holds what Person 4 owns:
the call script and voice sentences, the PIN/keypad flow, the team-level quality check, report exports, field validation, demo assets, and a light buyer link.
Nothing here has been tested on a real phone call, with real field contacts, or with real photos. `documentation/testing_report.md` says exactly what was and was not run.

## Folders
| Folder | What |
|---|---|
| `phone-experience/` | Call-flow script, telephony test plan, PIN/keypad flow, `voice_templates.yaml`, `renderer.py`, validator, call-log helper. **Start with its README** |
| `quality-check/` | Team-level quality check, confidence routing, pattern flag, evaluation harness (evaluation PENDING) |
| `exports/` | Excel + PDF settlement report (stage pools by approved hours), SAMPLE data, schema |
| `field-validation/` | 12-question interview guide, observation template, findings log (blank), `mymoney_mock.html` (a phone-call mock) |
| `demo-assets/` | 12-step demo script, screenshot checklist, fallback video storyboard, slide content |
| `mockups/` | One-page printed summary, WhatsApp roadmap mock (not implemented) |
| `documentation/` | Integration guide, usability checklist, testing report |
| `app/`, `components/ui/`, `services/` | Light buyer link (order-level data only). Not expanded: coordinate with Person 3 |
| `integration/` | Shared client for Person 1's backend + `live_smoke_test.py` (YOU run it against the live backend) |
| `tests/` | Python tests (voice, PIN flow, call log, quality check, exports) and a Node test (buyer privacy) |

## Connecting to Person 1's backend
Everything reads the backend settings from your **environment** (never from a file that is committed):
```
$env:SAKHI_API_BASE = "http://127.0.0.1:8000"     # or the Render URL
$env:SAKHI_API_KEY  = "<service key from Person 1>"
python integration/live_smoke_test.py             # npm run smoke:live  (read-only + one voice login)
```
**I could not run Person 1's backend here (no FastAPI, no internet), so the live check is yours to do.** The code was written from their source and `docs/api-contract.md` and tested against a stand-in server.
Read `documentation/integration.md` for what is connected, what is still a backend stub, and what each teammate must add.
Buyer link real mode: set `NEXT_PUBLIC_USE_MOCK=false` and the SERVER variables `SAKHI_API_BASE` / `SAKHI_API_KEY` in `.env.local` (the browser never gets the key).
Report from real data: `python exports/build_backend_report.py --draft-json my_draft.json --revenue-received <rupees> --materials-actual <rupees>` (see `exports/report_schema.md`).

## Setup (Windows, beginner steps)
1. Install **Python 3.10+** (tick "Add Python to PATH"), **Node.js LTS**, **VS Code**.
2. In VS Code: File > Open Folder > `Person-4-Sakhi-Sutra`. Open the terminal (Ctrl+`).
3. Python packages: `pip install -r requirements.txt` (on Windows, if `pip` is not found, use `py -m pip install -r requirements.txt`).
4. Only for the buyer link: `npm install`.

## Run and check
```
python phone-experience/template_validator.py       # voice templates: must print OK
python -m unittest discover -s tests -p "test_*.py"   # all Python tests
npm test                                            # buyer privacy test (Node)
python exports/build_reports.py --data exports/sample_report_data.json --out exports/output   # SAMPLE Excel + PDF
python phone-experience/build_call_mock.py          # rebuilds field-validation/mymoney_mock.html
npm run dev                                         # buyer link at http://localhost:3000/buyer/demo-buyer-token
```
(`python` may be `py` on Windows.) Open `field-validation/mymoney_mock.html` in Chrome to try the call mock: type ID 1002 then `#`, PIN 2323 then `#`, then press 1, 3 or 0. Sound uses the browser voice.

## What to do next (in order)
1. **Field outreach now:** `field-validation/interview_guide.md` (nothing collected yet).
2. **Telephony with Person 2:** `phone-experience/telephony-setup.md` (nothing set up yet).
3. Team reads `phone-experience/call-flow.md` aloud and approves the wording (marked ⚠).
4. Give Person 1 the renderer (`phone-experience/README.md`) and agree the `/voice/verify` shape, `session_verified`, and call_log rows.
5. Decide the `team_progress` wording flaw (see `phone-experience/README.md`).
6. Photograph 40 to 60 samples (`quality-check/evaluation/RESULTS_PENDING.md`) once Person 2's image-input test result is known.
7. When Person 1 publishes settlement data: map it to the report schema (`exports/report_schema.md`) and compare totals with Person 3's screen.

## Task checklist (PDF v2, Person 4)
| # | Task | Tier | Status |
|---|---|---|---|
| 1 | Field validation | P0 | Guide, template, log ready. **No real findings** |
| 2 | Telephony number + call-flow script | P0 | Script written, plan written. **No provider/number/real call. Team approval pending** |
| 3 | Voice templates + renderer + validator | P0 | **Done and unit tested** (English). Not yet called by Person 1's route |
| 4 | Keypad / spoken-digit PIN flow | P0 | Wording + tested logic done. **Lyzr keypad capture and real call unconfirmed** |
| 5 | Team-level quality check | P1 | Module + harness done and tested. **No real model call, no photos, evaluation PENDING** |
| 6 | Call log, consent line, reports | P1 | Consent line in script; call_log helper; exports updated and tested on SAMPLE data. **Waiting on Person 1's data and routes** |
| 7 | Phone usability test | P1 | Checklist ready. **Test not run** |
| 8 | Demo assets + deck | P1 | Script, storyboard, checklist, slides ready. **Screenshots, video, dry runs PENDING** |
| 9 | Leave-behind + WhatsApp mock | P2 | Done (static HTML, labelled roadmap) |
