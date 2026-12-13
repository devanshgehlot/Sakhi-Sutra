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
| P0 member phone voice agent | Lyzr Studio flow reported working; repository includes an installable `/worker` PWA and a server-side Lyzr session broker, pushed to `Devansh` in commit `04db108` | The code is built but not deployed. The PWA needs Lyzr secrets set on the staging API and its separate Render worker service deployed. Real inbound telephone/PSTN calling and DTMF are not confirmed. Pipeline mode is not confirmed. The app uses WebRTC, not a phone number. |
| P0 field validation | **Not completed** | No SHG leader was available. The handoff allows published secondary research as fallback, but that is not a real interview, quote, or usability test. State this plainly to judges. |
| P1 call log, consent, access control | API/event and consent flows exist; staging voice was exercised; callback requests now enter Today with a leader completion action | Call log stores event types/outcomes, not spoken questions, audio, or transcripts. Confirm final consent wording and actual Lyzr retention settings before claiming audio is not recorded. The worker PWA is a demo entry point, not worker identity authentication. |
| P1 quality and photo evaluation | Manual leader sample capture works | Automated image analysis and a real photo evaluation set are not implemented. Do not claim AI defect detection. |
| P1 Excel/PDF reports | Owner generated and reconciled exports | QR-to-ledger behavior and a fresh full-order export are not confirmed. |
| P1 evaluation tables | Recovery table has unit/live statuses | The 30-case Voice Agent matrix remains `NOT_RUN`; do not infer full evaluation from smoke tests. RA-12–RA-19 remain unit-only. |
| P1 buyer link | Buyer portal/read view exists | Sample approval and delivery confirmation remain mock-only. |
| P2/stretch | Not required for the core demo | Outbound calls, extra languages, animations, printed/WhatsApp leave-behind are not confirmed. |

## Remaining work, in priority order

1. **Manual Render release step:** configure `LYZR_VOICE_API_KEY`, `LYZR_VOICE_AGENT_ID`, and a separate `LYZR_VOICE_END_SIGNING_SECRET` on the staging API Web Service; manually redeploy the API; create/deploy a separate Render service from `render-worker.yaml`; then install its HTTPS `/worker` URL on Android Chrome or iPhone Safari. Exact steps are in `docs/worker-voice-pwa.md`. The commit is pushed, but neither Render service deployment is verified from this repository session.
2. **Run an honest judge rehearsal.** Start from an agreed staging state, show one complete flow, keep the existing Lyzr Studio call as a fallback, and capture one clean end-to-end recording if available. Do not reset current data until evidence is saved.
3. **Resolve external voice requirements:** check the rubric for Pipeline mode, phone number, and DTMF. If unavailable, document those limits and show the WebRTC app or Studio fallback. Do not describe either as a live PSTN telephone call.
4. **Complete or disclose evaluation gaps:** fill only voice cases actually tested with sanitized trace references; RA-12–RA-19 need controlled validator tests if a suitable evaluation harness is added, otherwise retain `NOT_RUN` live.
5. **Keep field and quality claims honest:** secondary sources are rationale only; image review is human-entered; no real participant quote or automated photo evaluation exists.
6. **Confirm release deployment:** check that the worker and API services are Live and that a phone-created hours/count/dispute item appears in the laptop Today queue when both use the staging database. A push to `Devansh` alone does not prove deployment. The static leader dashboard is currently run locally; no hosted dashboard deployment was found in the repository.

## Presentation materials

A secondary-research slide and demo run guidance exist in Markdown. No finished slide deck or fallback demo video was found in the repository. If those files are stored elsewhere, bring them to the final rehearsal; otherwise they remain deliverables.

## Safe claims for judges

- "AI proposes and speaks; deterministic code calculates; a leader or group approves."
- The Recovery Agent ranks backend-simulated choices and keeps traces; it cannot approve or execute them.
- The voice workflow has been exercised in Lyzr Studio with staging tools; real inbound telephony is not confirmed.
- This is a workflow prototype using demo data. It does not move money, automate garment defect judgment, or have local SHG field validation.

## Suggested demo sequence

Show quote and loss warning, cash-flow gap, rules vote/lock, team allocation, a pending Today decision, a Recovery Agent proposal plus leader choice, settlement/group approval, ledger verification, and the exported report. Then show a Studio voice call and the member's leader-reviewed record. Use only data and features that are available in the demo environment.
