# Privacy and data handling (prototype)

**Status:** engineering safeguards for a synthetic-data prototype; this is not a legal compliance assessment or production approval.

## What the prototype handles

The backend stores member profile and team assignment data, PIN hashes and lockout state, reported hours/counts, disputes, call-event metadata, payout/settlement calculations, votes, and audit/ledger events. It does not store the worker app's call audio or chat transcript in its own database. Speech and typed messages are sent to the configured Lyzr voice service during a session; the app cannot establish or control Lyzr's provider-side processing, retention, or deletion from this code.

The member-facing notice separates consent to send speech/text to the assistant from consent to access Sakhi Sutra records. The current notice version is required before a voice session starts, and the member can end the session. A separately PIN-authenticated privacy area can show a scoped copy of the member's records (including recent application access activity), download that copy as JSON to the member's device, and submit access, correction, voice-withdrawal, erasure-review, and grievance requests. Withdrawal/erasure requests immediately disable future protected voice-record access. In the worker app, these requests also disconnect the active call on the device and ask the provider broker to end its room; the app reports when the provider closure cannot be confirmed. Leaving the worker page also attempts to close the provider room. This cannot retract speech/text already sent to Lyzr. A leader can review requests in **Privacy requests**. The copy is scoped to records the app can identify for the authenticated member; it is not a copy of provider-side records, backups, or every historical ledger payload. A downloaded copy is outside Sakhi Sutra's control; the member should keep it private and delete it from their device when no longer needed.

The worker page displays `SAKHI_PRIVACY_CONTACT` when the worker service has that environment variable configured. Set it to the organization's approved privacy/grievance contact (for example, an email address and response instructions) in the `sakhi-sutra-worker-voice` Render Web Service environment, then redeploy. Until the organization supplies and approves a contact, the page asks workers to contact their group leader; do not publish an invented or personal contact.

## Erasure behavior and limits

Erasure is a request for review, not a one-click promise of complete deletion. After a leader records a review category and rationale, this prototype:

- replaces the member's name, removes the phone number, rotates and locks the PIN, disables voice consent, and marks the account inactive;
- removes skill, availability, and prepared voice-message rows;
- removes member links and free-text concerns from selected mutable call, access, dispute, team-entry, trace, event, vote, and privacy-request records, while keeping operational outcomes where applicable;
- preserves the member row and selected work, attendance, team, payout, settlement, fairness, privacy-request, and ledger relationships used by the prototype's relational and accounting history.

Historical hash-chained ledger entries are not rewritten. Existing database backups/snapshots and data already sent to Lyzr are outside this operation. The retained-category choice in the dashboard is an internal review record only; it does not establish that the retention is lawful, necessary, or time-limited. The organization must decide and document the actual purpose, lawful basis, retention period, deletion schedule, and exceptions with qualified privacy/legal advice. Do not enter real personal data in the current prototype.

This prototype does not currently implement a scheduled retention/deletion job, deletion acknowledgements from Render backups or Lyzr, or a consent-receipt export for a worker. The Lyzr session-start endpoint enforces the current notice version and explicit acceptance, but Sakhi Sutra does not retain a user-linked receipt of that separate provider-processing consent. The member-record consent is recorded through the voice consent flow. These are production gaps; the UI must not be read as proof that all copies can be deleted or all consent evidence can be retrieved.

## Safeguards present in code

- PINs are stored as hashes; member authentication has a three-attempt lockout and leader-controlled unlock/reset.
- Protected voice APIs require a signed member session and check that requested member IDs match that session.
- Privacy-data access requires a separate PIN-authenticated member session and returns only that member's data; PINs, hashes, API keys, and session/consent tokens are excluded. A limited access-activity history is included; the act of retrieving the copy is recorded for the next access.
- Leader privacy actions require a leader session. Member-provided free text is escaped in the dashboard. Erasure is explicitly described as partial.
- Voice and typed session consent are presented before the worker assistant starts; record-access consent is separately requested by the assistant.

## DPDP status and required work before real users or production

As of 16 December 2026, the Act and Rules have staged commencement. The 13 November 2025 commencement notification schedules several core provisions of the Act for 18 months after publication (13 May 2027), while other provisions commenced earlier; the Rules likewise stage Rules 3, 5–16, 22 and 23 for 18 months after publication. Confirm the provisions and dates applicable to the actual deployment with qualified counsel; this implementation is not a legal opinion or a compliance determination. See the official [Act commencement notification](https://www.meity.gov.in/static/uploads/2025/11/c56ceae6c383460ca69577428d36828b.pdf#page=2), [DPDP Rules, 2025](https://www.meity.gov.in/static/uploads/2025/11/53450e6e5dc0bfa85ebd78686cadad39.pdf?v=20261027115856#page=24), and [Act text](https://www.meity.gov.in/static/uploads/2024/06/2bf1f0e9f04e6fb4f8fef35e82c42aa5.pdf).

1. Have qualified counsel/privacy staff assess the DPDP Act, applicable commencement notifications and Rules, the organization's role, purposes, notices, consent/lawful-use basis, rights workflow, grievance contact, and retention schedule. The Act and Rules have staged commencement; check the current official notices rather than assuming every provision is already operative.
2. Configure and publish a real privacy/grievance contact and response process. The prototype currently routes requests to a leader and does not implement policy-based response deadlines or independent escalation.
3. Add a user-linked receipt/export for the separate Lyzr speech/text processing consent without storing audio/transcripts, and validate that the notice, purposes, languages, and withdrawal path are clear and accessible.
4. Review Lyzr, Render, and any other processor terms, data locations, subprocessors, access controls, retention, deletion, and incident processes. This application does not send deletion requests to those providers.
5. Implement and verify production deletion/retention across primary storage, backups, exports, logs, and processors, with a retention schedule and auditable completion evidence. Current erasure redacts selected live database rows only.
6. Review least-privilege roles, leader account security, PIN delivery/recovery, encryption and secret rotation, breach response, retention of audit evidence, localization/accessibility of notices, and field-test the workflow with workers before collecting actual records.
