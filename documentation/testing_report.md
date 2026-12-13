# Current verification report

**Updated:** 13 December 2026. This report summarizes repository checks and owner-reported prototype runs; it does not claim independent observation of the user's browser or Render account.

## Automated checks previously reported

| Check | Result | Evidence/source |
|---|---|---|
| Python suite: `py -m unittest discover -s tests -q` | **201 passed, 0 failed** | Reported run in the integrated workspace on 12 Dec 2026. Python emitted ResourceWarning/DeprecationWarning messages, but the suite completed successfully. |
| Voice template validator: `py phone-experience\\template_validator.py` | **Voice templates: OK** | Reported run in the integrated workspace on 12 Dec 2026. |
| Buyer portal tests: `npm test` | **2 passed, 0 failed before the current buyer milestone integration** | Owner ran with portable Node.js 22.23.2 under `.tools`; the new persistent buyer action path has not yet been verified. |
| Buyer portal production build: `npm run build` | **Succeeded before the current buyer milestone integration** | Owner ran Next.js 15.5.29 build; rebuild after deploying the latest commit. |

## Manual prototype checks reported by owner

- Local leader dashboard pages and actions were exercised, including quote/cost evaluation, offer acceptance, both cash-flow terms, rules voting and lock, allocation approval, Today queue, quality sample capture, settlement draft/approval, fairness ledger check, and PDF/Excel exports.
- Exported settlement values were compared with the UI: gross Rs 5,880, retention Rs 294, and net Rs 5,586. Ledger integrity showed 23 entries checked and verified.
- Local voice security checks: regular member team-count attempt returned 403; repeated invalid PIN attempts returned 423 lockout.
- Staging voice: direct API-key authentication passed. Owner reports testing the seven Lyzr voice actions; staging Today queue showed a 4.5-hour entry and a count of 3, both later leader-approved.
- Recovery Agent: owner ran a live proposal with recorded tool results and validation. A failed first response was followed by a valid retry, and the deadline-extension proposal was approved. CSV statuses RA-01–RA-09 and RA-20 are `PASS_LIVE`, RA-10–RA-11 are `PASS_LIVE_TOOL`; RA-12–RA-19 remain `NOT_RUN` live and `PASS_UNIT`.

## Current change verification

- Worker PWA production build: succeeded on 13 Dec 2026; Next.js generated `/worker` and both session broker routes. The owner later reported the worker app deployed and tested on a phone; this was not independently reproduced in this report.
- Focused dashboard API checks: 6 passed in a previous code state, including the callback item appearing in Today and the leader-only completion action. They were not rerun for the buyer milestone changes.
- `git diff --check`: passed for the current buyer integration. Automated test suites were not rerun for that change.

## Not verified / remaining limits

- The 30-case voice evaluation matrix is still `NOT_RUN` unless updated with actual run evidence.
- Realtime mode is the selected conversational phone experience. Pipeline mode was deferred by the owner and is not included in the current prototype scope.
- No inbound telephone call or keypad/DTMF test is confirmed. No Hindi/Kannada native-speaker validation or automated image-quality evaluation is confirmed.
- No participant interviews or usability sessions were conducted. Published research is design rationale, not local field validation.
- Buyer sample approval and delivery are connected to backend persistence in code, but Render configuration and staging verification remain. No real money movement occurs.

See `docs/prototype-closeout-status.md` for the current demo sequence and project limits. User-provided screenshots and exports are retained separately in the local `Evidence/` folder and are intentionally not included in this repository commit.
