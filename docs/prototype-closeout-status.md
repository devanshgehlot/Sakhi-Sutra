# Prototype status for review and demo

**Updated:** 13 December 2026
**Basis:** Team Handoff v2, repository implementation, and the owner's reported local and staging runs. Reported results are not independent observation or participant validation.

## Is the whole prototype complete?

**The core workflow is demoable; the full handoff is not complete.** The owner reports a successful local leader flow through pricing, cash flow, rules, teams, Today, quality entry, settlement, ledger verification, and exports. Staging voice actions and a Recovery Agent proposal were also exercised. Several handoff requirements still lack evidence or depend on external Lyzr, telephony, or participant access.

## Where agentic AI is used

1. **Member Voice Agent (Lyzr Studio, configured outside this repository):** handles the conversation, consent, verification, fixed-menu requests, read-back, and calls the FastAPI voice tools. The API returns prepared messages and performs protected writes. The owner reports successful Studio tests of the seven staging voice tools. The shared builder screenshot showed Realtime mode; Pipeline mode required by the handoff has not been confirmed.
2. **Recovery Agent (Lyzr, called by FastAPI):** `POST /api/orders/{order_id}/recovery/agent-propose` obtains risk and option results computed by Python, asks the configured Lyzr agent to rank/explain those results, validates the response, retries once, and records traces. It creates a pending proposal only. A leader decision is required before the backend changes the deadline/team plan.

**Code remains authoritative:** prices, risk, option consequences, and payouts are computed by deterministic backend code. The LLM does not calculate or execute them.

## Handoff coverage

| Handoff item | Current status | Evidence / remaining work |
|---|---|---|
| P0 quote, costing, loss warning and override vote | Implemented; owner exercised quote and offer flow | Keep the below-floor vote/reason path in the presentation if demonstrating it. |
| P0 cash-flow planner | Implemented; owner compared Terms A and B | Dashboard screenshots show balances and funding gaps. |
| P0 locked rules, stage teams, daily targets/carry-over | Implemented; owner reported a passed rules vote and team approval | One staging allocation screenshot showed a separate pending team proposal; explain this is distinct from Recovery Agent approval. |
| P0 hours/count entries, leader confirmation, Simulate Day | Implemented; local and staging writes reported | Staging Today queue showed voice hours/count rows and successful leader approvals. |
| P0 risk and Recovery Agent | Implemented and live proposal exercised | RA-01–RA-09 and RA-20 `PASS_LIVE`; RA-10–RA-11 `PASS_LIVE_TOOL`; RA-12–RA-19 `NOT_RUN` live, `PASS_UNIT`. A live invalid-schema response was retried successfully; no deliberate fabricated-number live test was evidenced. |
| P0 settlement, group approval, ledger | Implemented; owner reported approved settlement and verified ledger | Exported payout reconciled in the report at gross Rs 5,880, retention Rs 294, net Rs 5,586; ledger showed 23 verified entries. No money moves. |
| P0 member phone voice agent | Owner reports the Render `/worker` PWA is deployed and tested for speech, text chat, prepared hours, and callback; callback appeared in the leader dashboard. Combined voice/text and repeat-call audio were also reported working. | A reported hours submission failure still needs its actual status/detail confirmed: duplicate same-day entry is HTTP 409; missing/invalid session header is HTTP 401. The owner updated the Lyzr instructions to pass the latest verified session token and should confirm a fresh hours submission. Real inbound telephone/PSTN calling and DTMF are not confirmed. Pipeline mode is not confirmed. |
| P0 field validation | **Not completed** | No SHG leader was available. The handoff allows published secondary research as fallback, but that is not a real interview, quote, or usability test. State this plainly to judges. |
| P1 call log, consent, access control | API/event and consent flows exist; staging voice was exercised; callback requests now enter Today with a leader completion action | Call log stores event types/outcomes, not spoken questions, audio, or transcripts. Confirm final consent wording and actual Lyzr retention settings before claiming audio is not recorded. The worker PWA is a demo entry point, not worker identity authentication. |
| P1 quality and photo evaluation | Manual leader sample capture works | Automated image analysis and a real photo evaluation set are not implemented. Do not claim AI defect detection. |
| P1 Excel/PDF reports | Owner generated and reconciled exports | QR-to-ledger behavior and a fresh full-order export are not confirmed. |
| P1 evaluation tables | Recovery table has unit/live statuses | The 30-case Voice Agent matrix remains `NOT_RUN`; do not infer full evaluation from smoke tests. RA-12–RA-19 remain unit-only. |
| P1 buyer link | Buyer portal/read view exists | Sample approval and delivery confirmation remain mock-only. |
| P2/stretch | Not required for the core demo | Outbound calls, extra languages, animations, printed/WhatsApp leave-behind are not confirmed. |

## Remaining work, in priority order

1. **Deploy the latest worker app commit and check phone behavior.** Confirm one session supports speaking and typing together, then end it and start another to verify assistant audio. If audio is blocked, tap **Enable assistant sound**. Instructions are in `docs/worker-voice-pwa.md`.
2. **Diagnose the hours response from the actual tool trace.** HTTP 409 means that member/team/day already has an hours row; HTTP 401 means the current `X-Voice-Session` was missing, invalid, or expired. Reusing the same member ID across days is allowed. Keep backend session validation enabled. Confirm the Lyzr `log_hours` tool passes the token returned by the current verification in the required header.
3. **Complete or disclose evaluation gaps.** The 30-case Voice Agent matrix remains `NOT_RUN` in `docs/voice-agent-evaluation.csv`; update only cases backed by sanitized traces. RA-12 through RA-19 remain unit-only unless controlled live cases are run.
4. **Decide whether external voice features are rubric requirements.** Pipeline mode, dialable telephone/PSTN access, and DTMF are not confirmed. If they are required, implement or document a fallback; do not describe the WebRTC PWA as a telephone number.
5. **Keep field and quality claims honest.** No local SHG leader validation or automated image defect evaluation is evidenced; secondary sources are not a substitute for participant research.
6. **Finish product deployment checks.** The owner reports staging phone callback visibility in the laptop dashboard and confirms the public Render-hosted leader dashboard is working. Its static site is public, but interactive leader actions still require the staging service API key entered privately; this is a controlled demo, not individual judge accounts. Still confirm an hours submission after resolving its response and check that worker, dashboard, and API services are Live.
7. **Check buyer and export limitations.** Buyer sample approval and delivery are mock-only; QR-to-ledger behavior and a fresh full-order export are not confirmed. No real money moves.

## Presentation materials

A secondary-research slide and demo run guidance exist in Markdown. No finished slide deck or fallback demo video was found in the repository. If those files are stored elsewhere, bring them to the final rehearsal; otherwise they remain deliverables.

## Safe claims for judges

- "AI proposes and speaks; deterministic code calculates; a leader or group approves."
- The Recovery Agent ranks backend-simulated choices and keeps traces; it cannot approve or execute them.
- The voice workflow has been exercised in Lyzr Studio with staging tools; real inbound telephony is not confirmed.
- This is a workflow prototype using demo data. It does not move money, automate garment defect judgment, or have local SHG field validation.

## Suggested demo sequence

Show quote and loss warning, cash-flow gap, rules vote/lock, team allocation, a pending Today decision, a Recovery Agent proposal plus leader choice, settlement/group approval, ledger verification, and the exported report. Then show a Studio voice call and the member's leader-reviewed record. Use only data and features that are available in the demo environment.
