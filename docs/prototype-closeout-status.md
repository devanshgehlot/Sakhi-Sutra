# Prototype closeout status

**Updated:** 13 December 2026
**Basis:** Sakhi Sutra Team Handoff v2, repository records, and the owner's reported local and staging results.
**Evidence note:** User-reported checks are identified as such; they are not participant validation.

## Completed and reported

- Integration changes, including dynamic `X-Voice-Session` documentation for protected voice operations, are merged into `Devansh` (PR #5).
- Staging voice service authentication passed a direct PowerShell check. The owner reports the seven Lyzr staging voice actions were tested; staging hours and team-count records appeared in the Today queue and were subsequently leader-approved.
- Local voice authorization checks returned 403 for a regular member attempting a team-count report and 423 after repeated invalid PIN attempts.
- The owner exercised the leader dashboard workflow: custom buyer offer/material cost evaluation and acceptance, cash-flow views, rules vote and lock, team allocation approval, Today queue, quality sample entry, settlement draft and approval, fairness ledger verification, and PDF/Excel exports.
- The settlement shown in the exported reports matched the displayed payout: gross Rs 5,880, retention Rs 294, and net Rs 5,586. The fairness ledger showed 23 entries verified. These are prototype records, not real money movement.
- Recovery Agent live results are recorded for RA-01–RA-09 and RA-20; RA-10 and RA-11 are tool-only live checks. A local proposal trace showed a rejected first model response, a valid retry, and a leader-approved deadline extension. RA-12–RA-19 remain `NOT_RUN` live with `PASS_UNIT` recorded; do not describe them as live-tested.
- Earlier recorded checks: Python suite reported 201 passed; voice template validator passed; buyer portal tests reported 2 passed; Next.js production build succeeded.
- Secondary research rationale and an interview/usability guide are prepared. No participant interviews, usability sessions, or participant quotes are claimed.

## Remaining before claiming a broader validated prototype

1. Complete and record actual outcomes in `voice-agent-evaluation.csv` (30 cases); current rows remain `NOT_RUN` unless the owner updates them with evidence.
2. Resolve the voice-mode requirement against the rubric. The shared builder screenshot showed Realtime selected while the handoff calls for Pipeline. If Pipeline is required, configure it and repeat relevant tests; otherwise document the rubric-approved Realtime choice.
3. Confirm whether an inbound phone number/call and keypad/DTMF capture are required. Neither has been demonstrated; use a clearly labeled Studio call/demo fallback if unavailable.
4. Keep the demo English-only until Hindi/Kannada speech is checked by native speakers.
5. Conduct participant interviews and usability checks if access becomes available. Published research is design rationale, not validation of this workflow.

## Known prototype limits

- Buyer sample approval and delivery are mock/demo actions.
- Quality samples are leader-entered; automated photo evaluation is not demonstrated.
- No real money movement is implemented; settlement is a record and approval flow.
- Dashboard authentication is suitable for a controlled prototype only; the service key is held in browser memory. Do not use this setup as a production security design.
- Recovery cases RA-12–RA-19 have unit evidence only. Keep their live status as `NOT_RUN` unless actually executed with traceable evidence.

## Suggested demo sequence

Show the order quote and costing, explain the cash-flow gap, vote and lock rules, approve team allocation, review a Today item, show a Recovery Agent proposal and leader decision, draft and approve settlement, verify ledger integrity, and open the PDF/Excel exports. State clearly that data is demo data and list the limits above.
