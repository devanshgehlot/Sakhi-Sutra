# CHANGELOG: backend integration (Person 1's backend)

Extract this ZIP into your existing `Person-4-Sakhi-Sutra` folder and let files overwrite. Nothing is deleted. No Person 1 code is included.
**Important: I could not run Person 1's backend (no FastAPI, no internet in my sandbox). The code follows their source and `docs/api-contract.md` and is tested against a stand-in server. Run `python integration/live_smoke_test.py` yourself (set `SAKHI_API_BASE` and `SAKHI_API_KEY` in your shell).**

## New files (18)
| File | What |
|---|---|
| `integration/sakhi_client.py` | Shared client (stdlib): `X-API-Key` from the environment only, `X-Voice-Session`, `X-Sakhi-Session`; maps 401/403/404/409/422/423 to typed errors; never prints the key or tokens |
| `integration/live_smoke_test.py`, `integration/README.md` | The live check YOU run (read-only by default; `--write`, `--lockout` change backend data) and setup notes |
| `phone-experience/voice_backend.py` | One call against the real `/voice` routes: verify with 3-strike lockout, verbatim reading of backend sentences, read-back before log-hours/report-count, exact decimal to hundredths, dispute, callback, kind fallbacks |
| `phone-experience/backend_conformance.py`, `backend_sentences_fixture.json` | Compares backend sentences with the approved templates and reports drift (found real differences) |
| `phone-experience/backend-integration.md` | Routes, headers, lockout, sentence differences and the gaps for Persons 1, 2, 3 |
| `quality-check/backend_quality.py` | `POST /api/quality-checks` with the real schema, order checklist mapping, leader-review routing, 3-same-tag pattern flag from the Today queue |
| `exports/backend_report.py`, `build_backend_report.py` | Excel + PDF from the real settlement draft + member statements + ledger verify + planned costing; mismatches stop the report; gaps printed as NOT AVAILABLE |
| `app/api/buyer/[token]/route.js`, `services/buyerBackend.js` | Server-side buyer route (API key never reaches the browser) and an allowlisting mapper |
| `tests/fake_backend.py` | STAND-IN for the backend, used only by tests |
| `tests/test_backend_client.py`, `test_voice_backend.py`, `test_backend_quality.py`, `test_backend_report.py`, `buyer_backend.test.mjs` | 70 new Python tests and 2 new Node tests (totals below: 145 Python, 6 Node) |

## Modified files (17)
| File | Change |
|---|---|
| `services/api.js` | Real buyer mode calls the same-origin server route; buyer order creation/offer throw "not available" (backend needs the key + a leader/role session) instead of failing with 401. Mock mode unchanged |
| `app/buyer/[token]/page.jsx` | Shows "progress not available yet" when the backend gives no progress |
| `.env.example`, `.gitignore`, `package.json` | `SAKHI_API_BASE`/`SAKHI_API_KEY` (server-only, key left blank); ignore snapshot/draft files; scripts `smoke:live`, `report:backend` |
| `phone-experience/call_log.py` | Reads `GET /api/calls` honestly (stub = unavailable), knows the backend's step names |
| `phone-experience/mock_seed_credentials.json`, `tests/test_pin_flow.py` | Now the backend's DEMO seed (IDs 1 to 10, PIN = 1000 + id); tests updated |
| `phone-experience/call-flow.md`, `pin-flow.md`, `README.md` | Backend wiring, verified lockout behaviour, open items |
| `quality-check/quality_check.py`, `README.md` | Lyzr stub signature fixed; backend section |
| `exports/report_schema.md` | Documents the backend report and what the backend cannot supply |
| `README.md`, `documentation/integration.md`, `documentation/testing_report.md` | Rewritten for the integration with real results |

## Tests actually run (sandbox)
* `python -m unittest discover -s tests -p "test_*.py"`: **145 run, 145 passed**
* `npm test`: **6 run, 6 passed**
* `python phone-experience/template_validator.py`: OK
* Buyer pages and the new server route: syntax/import check OK. **Next.js build NOT run.**
* **NOT run:** anything against the real backend; telephony; Lyzr; photos; field work.

## What is connected
`/voice/verify`, `/voice/message`, `/voice/log-hours`, `/voice/report-count`, `/voice/dispute`, `/voice/callback`, `POST /api/quality-checks`, `GET /api/calls` (stub), `GET /api/orders/{id}/report` (stub, not used for figures), `GET /api/ledger/verify`, plus statements, order costing and the Today queue (read only).

## Pending: who must act
* **Person 1:** implement `GET /api/calls` and the report route (both stubs); return `team_id` from verify; decimal hours (or convert in code); a consent route/field; align sentences with Appendix C (`my_hours`, `team_progress`, raw payout status words, earnings vs payout amounts); stop sending `costing` to buyers; quality list/review/photo/`quality_flag`; store or expose revenue, materials, hours, votes, disputes for reports; default API key and `.env.example` names.
* **Person 2:** static `X-API-Key` header, pass `X-Voice-Session`, read text verbatim, never speak "Attempts remaining", keypad capture, stop-recording, image-input result.
* **Person 3:** call-log screen, voice message preview, quality review screen, ledger page (the report QR needs it), buyer-link ownership.
* **You:** run the live smoke test, real telephony, field interviews, usability test, photographs.

---
# Previous update (PDF v2), kept for reference
# CHANGELOG: update to Handoff PDF v2

Extract this ZIP into your existing `Person-4-Sakhi-Sutra` folder and let the files overwrite. Untouched files stay as they are. Nothing was deleted.
Then: `pip install -r requirements.txt`, `python phone-experience/template_validator.py`, `python -m unittest discover -s tests -p "test_*.py"`.

## New files (22)
| File | What |
|---|---|
| `phone-experience/call-flow.md` | Full call script: greeting + consent line, language, ID/PIN, menu 1/2/3/4/5/0, reporting with read-back, dispute, callback, errors, goodbye. Wording marked ⚠ needs team approval |
| `phone-experience/telephony-setup.md` | Twilio / Plivo / Telnyx question table (all "TO FIND OUT"), trial/KYC notes, Lyzr connection steps, Studio test-call fallback, 13-point real-call checklist (all PENDING) |
| `phone-experience/pin-flow.md`, `pin_flow.py` | Keypad-first ID/PIN, spoken-digit fallback with read-back, exact failure wording, 3-strike lockout logic (calls Person 1's verify, not an auth system) |
| `phone-experience/voice_templates.yaml` | 8 topics, English only, exact Appendix C wording and variables, no amounts; structured for more languages |
| `phone-experience/renderer.py` | `render(member_id, topic, language, data)` for `/voice/message`: fail-safe fallback, no calculation, no personal data before PIN (`session_verified`), member mismatch guard |
| `phone-experience/template_validator.py` | Checks topics, variables, languages, hard-coded amounts, sample renders |
| `phone-experience/call_log.py` | Builds a `call_log` record in contract shape; consent as steps; refuses PIN/ID/Aadhaar-like numbers |
| `phone-experience/sample_voice_data.json`, `mock_seed_credentials.json` | SAMPLE fixture values and MOCK test IDs/PINs (labelled) |
| `phone-experience/build_call_mock.py`, `README.md` | Regenerates the call mock; module guide and integration notes |
| `quality-check/quality_check.py` | Checklist, check planning, `{count, issues, confidence}` validation, confidence/leader routing, 3-rejection pattern flag, quality payload builder, direct-model adapter, Lyzr stub |
| `quality-check/evaluation/evaluate.py`, `labels_template.csv`, `predictions_template.csv`, `RESULTS_PENDING.md` | Evaluation harness for 40 to 60 real samples; refuses under 40; header-only templates; results PENDING |
| `quality-check/README.md` | Workflow and interfaces |
| `requirements.txt` | pyyaml, openpyxl, reportlab |
| `tests/test_voice_templates.py`, `test_pin_flow.py`, `test_quality_check.py` | 69 new tests (voice, renderer, PIN, call log, quality, evaluation) |

## Modified files (21)
| File | Change |
|---|---|
| `exports/report_builder.py` | Schema v2: stage wage pools by approved hours, retention, surplus split, payout status, overrides, disputes, QR; reconciliation checks (pool = pieces x rate, hours share within 1 rupee, net, surplus formula, integer money); old shape gives a clear error; headings kept with next |
| `exports/sample_report_data.json` | SAMPLE data using PDF v2 golden pools (4,000/4,000/3,000/3,000; 1,200/1,200; 1,560/1,040) |
| `exports/report_schema.md`, `exports/build_reports.py` | New schema and what is still needed from Person 1; help text |
| `tests/test_reports.py` | Rewritten for v2 (golden numbers, 7 bad-data cases, Excel contents) |
| `field-validation/interview_guide.md`, `observation_template.md`, `findings_log.md` | 12 questions, outreach plan, consent guidance; all result fields blank/PENDING |
| `field-validation/mymoney_mock.html` | Now a phone-call mock (generated by `build_call_mock.py`); sample numbers labelled |
| `documentation/usability_test_checklist.md` | Phone usability test; not run |
| `documentation/integration.md`, `testing_report.md`, `README.md` | Rewritten for PDF v2 with real results and dependencies |
| `demo-assets/*` (4 files) | PDF v2 12-beat story, screenshot checklist, video storyboard, slides (voice agent, Recovery Agent, quality check, engines); all evidence PENDING |
| `mockups/leave_behind.html`, `roadmap_mockups.html` | Phone-call/stage-team summary; WhatsApp mock only (labelled not implemented) |
| `package.json` | Added `validate:voice`, `mock:call` scripts |
| `services/api.js` | Comments only: contract status checked against PDF v2 (buyer logic unchanged) |

Unchanged on purpose: buyer pages, `buyerView.js`, `image.js`, `components/ui/*`, `app/*`, `globals.css`, `.env.example`, `.gitignore`, config files.

## Tests actually run (sandbox, no internet)
* `python -m unittest discover -s tests -p "test_*.py"`: **75 run, 75 passed**
* `npm test` (buyer privacy): **4 run, 4 passed**
* `python phone-experience/template_validator.py`: **OK**
* Buyer pages syntax/import check with esbuild: OK. **Next.js build NOT run (no internet).**
* Report build with SAMPLE data: Excel + PDF created, PDF page viewed. Call mock run against a simulated page: OK.

## Pending dependencies
* **Person 1:** `/voice/verify` shape (+role) and lock; calling `render(..., session_verified=True)`; `status_word` words; writing call_log rows and where consent goes; settlement/report data shape; real seed IDs/PINs.
* **Person 2:** Lyzr keypad capture, stop-recording, provider connection, agent instructions; image-input test (Lyzr vs direct model call).
* **Person 3:** call-log screen, voice message preview, quality queue (tag and cause-code pickers); buyer-link ownership.
* **Needs real credentials / real-world work (not in this project):** telephony account and number, any real call, field interviews, usability test, 40 to 60 real photos + model call, native-speaker check for any other language.
* **Team decisions:** Appendix C `team_progress` renders "The team is late on time." (kept as written); wording marked ⚠; assumed defaults (confidence threshold 0.7, pattern window 10, silence limit 2, unclear limit 3, defect tags, call-log step names).
# CHANGELOG: update to Handoff PDF v2

Extract this ZIP into your existing `Person-4-Sakhi-Sutra` folder and let the files overwrite. Untouched files stay as they are. Nothing was deleted.
Then: `pip install -r requirements.txt`, `python phone-experience/template_validator.py`, `python -m unittest discover -s tests -p "test_*.py"`.

## New files (22)
| File | What |
|---|---|
| `phone-experience/call-flow.md` | Full call script: greeting + consent line, language, ID/PIN, menu 1/2/3/4/5/0, reporting with read-back, dispute, callback, errors, goodbye. Wording marked ⚠ needs team approval |
| `phone-experience/telephony-setup.md` | Twilio / Plivo / Telnyx question table (all "TO FIND OUT"), trial/KYC notes, Lyzr connection steps, Studio test-call fallback, 13-point real-call checklist (all PENDING) |
| `phone-experience/pin-flow.md`, `pin_flow.py` | Keypad-first ID/PIN, spoken-digit fallback with read-back, exact failure wording, 3-strike lockout logic (calls Person 1's verify, not an auth system) |
| `phone-experience/voice_templates.yaml` | 8 topics, English only, exact Appendix C wording and variables, no amounts; structured for more languages |
| `phone-experience/renderer.py` | `render(member_id, topic, language, data)` for `/voice/message`: fail-safe fallback, no calculation, no personal data before PIN (`session_verified`), member mismatch guard |
| `phone-experience/template_validator.py` | Checks topics, variables, languages, hard-coded amounts, sample renders |
| `phone-experience/call_log.py` | Builds a `call_log` record in contract shape; consent as steps; refuses PIN/ID/Aadhaar-like numbers |
| `phone-experience/sample_voice_data.json`, `mock_seed_credentials.json` | SAMPLE fixture values and MOCK test IDs/PINs (labelled) |
| `phone-experience/build_call_mock.py`, `README.md` | Regenerates the call mock; module guide and integration notes |
| `quality-check/quality_check.py` | Checklist, check planning, `{count, issues, confidence}` validation, confidence/leader routing, 3-rejection pattern flag, quality payload builder, direct-model adapter, Lyzr stub |
| `quality-check/evaluation/evaluate.py`, `labels_template.csv`, `predictions_template.csv`, `RESULTS_PENDING.md` | Evaluation harness for 40 to 60 real samples; refuses under 40; header-only templates; results PENDING |
| `quality-check/README.md` | Workflow and interfaces |
| `requirements.txt` | pyyaml, openpyxl, reportlab |
| `tests/test_voice_templates.py`, `test_pin_flow.py`, `test_quality_check.py` | 69 new tests (voice, renderer, PIN, call log, quality, evaluation) |

## Modified files (21)
| File | Change |
|---|---|
| `exports/report_builder.py` | Schema v2: stage wage pools by approved hours, retention, surplus split, payout status, overrides, disputes, QR; reconciliation checks (pool = pieces x rate, hours share within 1 rupee, net, surplus formula, integer money); old shape gives a clear error; headings kept with next |
| `exports/sample_report_data.json` | SAMPLE data using PDF v2 golden pools (4,000/4,000/3,000/3,000; 1,200/1,200; 1,560/1,040) |
| `exports/report_schema.md`, `exports/build_reports.py` | New schema and what is still needed from Person 1; help text |
| `tests/test_reports.py` | Rewritten for v2 (golden numbers, 7 bad-data cases, Excel contents) |
| `field-validation/interview_guide.md`, `observation_template.md`, `findings_log.md` | 12 questions, outreach plan, consent guidance; all result fields blank/PENDING |
| `field-validation/mymoney_mock.html` | Now a phone-call mock (generated by `build_call_mock.py`); sample numbers labelled |
| `documentation/usability_test_checklist.md` | Phone usability test; not run |
| `documentation/integration.md`, `testing_report.md`, `README.md` | Rewritten for PDF v2 with real results and dependencies |
| `demo-assets/*` (4 files) | PDF v2 12-beat story, screenshot checklist, video storyboard, slides (voice agent, Recovery Agent, quality check, engines); all evidence PENDING |
| `mockups/leave_behind.html`, `roadmap_mockups.html` | Phone-call/stage-team summary; WhatsApp mock only (labelled not implemented) |
| `package.json` | Added `validate:voice`, `mock:call` scripts |
| `services/api.js` | Comments only: contract status checked against PDF v2 (buyer logic unchanged) |

Unchanged on purpose: buyer pages, `buyerView.js`, `image.js`, `components/ui/*`, `app/*`, `globals.css`, `.env.example`, `.gitignore`, config files.

## Tests actually run (sandbox, no internet)
* `python -m unittest discover -s tests -p "test_*.py"`: **75 run, 75 passed**
* `npm test` (buyer privacy): **4 run, 4 passed**
* `python phone-experience/template_validator.py`: **OK**
* Buyer pages syntax/import check with esbuild: OK. **Next.js build NOT run (no internet).**
* Report build with SAMPLE data: Excel + PDF created, PDF page viewed. Call mock run against a simulated page: OK.

## Pending dependencies
* **Person 1:** `/voice/verify` shape (+role) and lock; calling `render(..., session_verified=True)`; `status_word` words; writing call_log rows and where consent goes; settlement/report data shape; real seed IDs/PINs.
* **Person 2:** Lyzr keypad capture, stop-recording, provider connection, agent instructions; image-input test (Lyzr vs direct model call).
* **Person 3:** call-log screen, voice message preview, quality queue (tag and cause-code pickers); buyer-link ownership.
* **Needs real credentials / real-world work (not in this project):** telephony account and number, any real call, field interviews, usability test, 40 to 60 real photos + model call, native-speaker check for any other language.
* **Team decisions:** Appendix C `team_progress` renders "The team is late on time." (kept as written); wording marked ⚠; assumed defaults (confidence threshold 0.7, pattern window 10, silence limit 2, unclear limit 3, defect tags, call-log step names).
