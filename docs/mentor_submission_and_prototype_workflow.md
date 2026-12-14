# Sakhi Sutra: mentor, submission, and prototype handoff

**Prepared:** 14 December 2026  
**Purpose:** Submission-field draft and a shared guide to the prototype's user flows, architecture, AI boundaries, setup, and remaining verification.

> **Status note:** The repository contains the integrated prototype. The owner reports that all 30 Voice Agent cases passed and recalls testing all 20 Recovery Agent cases. The evaluation matrices distinguish documented live passes from `PASS_REPORTED` cases without case-specific evidence attached. Recent leader-dashboard fixes and manual Render deployments should still be checked against the live services before presenting the current code as deployed. Do not report user research, evaluation results, or deployment state more strongly than the evidence supports.

## 1. Submission details

### Brief explanation of the idea

Sakhi Sutra is a digital order and work-record prototype for self-help groups (SHGs) that produce goods together. It gives a group leader one place to manage an order's quote, material costs, cash-flow timing, stage teams, daily progress, quality checks, member requests, disputes, recovery decisions, and settlement. Workers can use an installable phone web app to speak or type to a voice assistant, after giving consent and verifying with a member ID and PIN. Their hours, team counts, callbacks, and concerns are sent to the shared backend for the leader to review. A buyer receives a private, order-scoped page for sample and delivery milestones.

The current garment-order example is synthetic demonstration data. The prototype does not process real payments or represent a production deployment for real SHGs.

### Describe the proposed solution and what makes it innovative

The prototype connects the steps that are often tracked in separate notebooks or messages: order pricing and cash-flow needs, who is assigned to each production stage, daily output, worker-submitted hours, quality observations, group decisions, and the final payout calculation. A worker can use voice or text on a phone; a leader sees the resulting requests in an inbox and approves or rejects them. A buyer can view only order-level information through a private link.

Its main design choice is to use AI for natural-language interaction and explanation while keeping consequential arithmetic and approvals in ordinary backend code. The Recovery Agent receives backend-calculated risk and simulated options, then ranks and explains them. It cannot approve or execute a recovery action. Prices, cash flow, targets, risk figures, hour conversion, and settlement calculations come from deterministic backend logic. Voice identity, consent, and role checks are enforced by signed sessions. This keeps a human leader in control of work confirmation, disputes, and group decisions.

### What tech stacks, tools, and dataset were used?

- **Backend:** Python, FastAPI, Pydantic, SQLAlchemy, and a relational database. SQLite is used for local/demo development; the isolated voice staging service uses Render PostgreSQL.
- **Leader interface:** Static HTML, CSS, and plain JavaScript in `dashboard/`; hosted as a Render Static Site.
- **Worker phone interface:** Next.js/React Progressive Web App (PWA), with `livekit-client` for the WebRTC voice session. It can be added to a phone's home screen; it is not a native APK or a dialable phone-number service.
- **Buyer portal:** Next.js/React, with a server-side API route so the Sakhi service key is not sent to the buyer's browser.
- **AI and voice:** Lyzr Studio Voice Agent and Recovery Agent. The worker API service brokers voice sessions and keeps provider credentials on the server.
- **Hosting:** Render web services, static site, and PostgreSQL for staging. Render services are configured for manual deployment; check each service's current deploy before a demo.
- **Exports:** `openpyxl` generates Excel reports; `reportlab` generates PDF reports.
- **Dataset:** Seeded, synthetic prototype records, including the sample school-shirt order and separately labelled staging evaluation fixtures. No real worker, SHG, wage, or buyer dataset was supplied. Synthetic earnings/payout figures are test fixtures, not actual wages. Do not describe the demo fixtures as field data.

### How could this scale or sustain itself beyond the hackathon?

A plausible path to sustainability is a low-cost subscription or service contract for an SHG federation, NGO, producer collective, or local implementation partner. Pricing could be tiered by active groups or orders, with onboarding and support offered through a federation or partner rather than charging individual workers. This is a hypothesis to validate with SHGs and partners; it is not an established business model.

The software could scale by moving to managed PostgreSQL with backups, tenant-isolated organization and group records, individual leader accounts, secure worker identity, and role-scoped access. The API and browser clients can be deployed independently. A PWA avoids requiring an app-store install, while later language support, offline-safe submission queues, SMS/telephony integrations, and local support could be added after field validation. Before real use, the project needs security and privacy review, consent and retention decisions for the voice provider, reliable backup/restore, monitoring, abuse controls, and a plan for support and operating costs. Any real payout integration would need a separate financial and compliance design; the current settlement only records prototype calculations.

### Did you talk to MSME owners or users? What did you learn?

**Submission-ready truthful answer:** “We did not conduct interviews or usability sessions with SHG leaders, workers, or MSME owners while building this prototype. We used team-defined workflow assumptions and secondary research to shape the prototype. As a result, the current garment-production stages, role rules, and reporting flow are hypotheses; they still need to be checked with SHG participants. We have not treated synthetic test data or team testing as user research.”

If the team has since completed interviews, replace this answer with the number and type of participants, date/context, consented anonymized findings, and specific design changes. Do not add invented quotes or claim validation based only on teammate testing.

### Upload your project presentation (PPT/PDF)

Upload the team's final presentation file in the submission form. The generated order PDF in `Evidence/` is an order report, **not** the project presentation. No presentation file is asserted here.

### GitHub repository link

https://github.com/devanshgehlot/Sakhi-Sutra

Before submission, confirm the repository is public or that reviewers have access, and that no credentials, private buyer tokens, or real personal data are committed.

### Deployed application link

- **Leader dashboard:** https://sakhi-sutra-leader-dashboard.onrender.com
- **Worker voice PWA:** https://sakhi-sutra-worker-voice.onrender.com/worker *(confirm the exact service hostname in Render; Render-generated hostnames can differ)*
- **Staging API health:** https://sakhi-sutra-api-staging.onrender.com/health

For a single “deployed application” field, provide the worker PWA and leader dashboard links together if the form permits. If it accepts only one URL, use the leader dashboard as the main application link and include the worker PWA in the description. Verify that both pages load and use the intended staging service before submitting. The dashboard requires leader credentials; do not put them in the submission or share them publicly. The buyer portal URL contains a private bearer token, so share it only with an intended reviewer and only if the team approves.

### Demo video link

`[Add a public YouTube URL after recording and checking the demo. No video link is available in this handoff.]`

The recording should use synthetic staging data and should not show API keys, PINs, session tokens, private buyer URLs, or real worker information.

## 2. Mentor email draft

**Subject:** Sakhi Sutra prototype update and request for guidance

Hello [Mentor Name],

My team and I have integrated the Sakhi Sutra prototype and would appreciate your guidance on the final review. The prototype connects an SHG order workflow—from costing and production tracking through member requests, dispute handling, recovery recommendations, settlement calculations, and buyer milestones—with a leader dashboard and a phone-friendly voice/text PWA for workers.

We have been exercising the staging workflow with synthetic data. The Lyzr Voice Agent handles consent-led member interaction, while the backend validates sessions and calculates operational and financial values. The Recovery Agent explains and ranks backend-simulated options for a leader to review; it cannot approve or execute them. We are checking the latest Render deployments and reconciling the written evaluation evidence before the final demo.

Could we schedule a short review? We would especially value your feedback on whether the end-to-end workflow is clear, whether the human approval points are appropriate, and what limitations we should emphasize to judges. We have not yet conducted SHG participant interviews, so we plan to present the current workflow as a prototype based on synthetic data and team assumptions.

Project links:

- Repository: https://github.com/devanshgehlot/Sakhi-Sutra
- Leader dashboard: https://sakhi-sutra-leader-dashboard.onrender.com
- Worker voice PWA: https://sakhi-sutra-worker-voice.onrender.com/worker *(please confirm this hostname in Render before sending)*

The dashboard is a controlled demo and requires credentials, which I can provide privately if you would like to explore it. We will send the presentation and demo video once they are ready.

Thank you,  
[Your Name]  
On behalf of the Sakhi Sutra team

## 3. WhatsApp-ready message

Hello [Mentor Name], my team and I have integrated the Sakhi Sutra prototype and would appreciate a short review when convenient. It connects an SHG order workflow with a leader dashboard, a phone-friendly worker voice/text PWA, and Lyzr agents. The backend handles calculations and access checks; AI recovery suggestions are reviewed by the leader before action. We are using synthetic staging data and have not yet conducted SHG user interviews, so we will present those as limitations. Could we schedule a brief walkthrough? Repo: https://github.com/devanshgehlot/Sakhi-Sutra. I can share the dashboard credentials privately for the review.

## 4. Product purpose and scope

Sakhi Sutra models a small producer group fulfilling a buyer order. A leader configures and runs the order; members report work and participate in group decisions; a buyer sees limited order milestones. The current seed contains one example order with cutting, stitching, and finishing stages and synthetic group/member records.

The prototype aims to make work and order decisions reviewable:

- Keep the quote, floor/target price, offer, and material assumptions visible.
- Show cash-flow timing and the gap before buyer payments clear.
- Propose stage-team assignments and daily targets, subject to leader review.
- Collect hours/counts as provisional records, then require a leader decision.
- Record disputes and callbacks and make their status visible to the leader.
- Estimate shortfall and compare feasible recovery scenarios using backend calculations.
- Decide group rules and settlement through recorded votes and leader/member actions.
- Keep a tamper-evident event ledger and produce Excel/PDF reports.
- Let a buyer confirm sample and delivery milestones through an order-scoped link.

## 5. System map

```mermaid
flowchart LR
  Worker[Worker phone: PWA voice + text] -->|HTTPS/WebRTC| WorkerSvc[Next.js worker service]
  WorkerSvc -->|start/end voice session; server-held Lyzr key| API[FastAPI service]
  Worker -->|audio room| Lyzr[Lyzr Voice Agent]
  Lyzr -->|consent, verify, message, hours, count, dispute, callback tools| API
  Leader[Leader browser] -->|HTTPS, signed leader session| Dashboard[Static leader dashboard]
  Dashboard -->|order and review APIs| API
  Buyer[Buyer browser: private order link] -->|order-scoped session| BuyerPortal[Next.js buyer portal]
  BuyerPortal -->|server-side API key| API
  API --> DB[(SQLite local / PostgreSQL staging)]
  API -->|risk context and simulated options| Recovery[Lyzr Recovery Agent]
  Recovery -->|rank/explanation only| API
  API -->|validated proposal for leader approval| Dashboard
```

**Important:** All interactive components must point to the same environment, order, and database for one end-to-end demonstration. For the staged demo this is the staging API and PostgreSQL database. Mixing the local backend, shared demo API, staging API, or a different order makes dashboard queues look empty or causes `Order not found` errors.

## 6. End-to-end workflow

### A. Deployment and leader sign-in

1. Render hosts the FastAPI staging API, its PostgreSQL database, the public static leader dashboard, and the Next.js worker/buyer service.
2. The API's health endpoint is `https://sakhi-sutra-api-staging.onrender.com/health`.
3. The leader dashboard uses the API's dashboard-login endpoint and short-lived signed leader session. The API key, username, and password belong in the relevant private Render environment settings, not in JavaScript, URLs, screenshots, Git, or a submission form.
4. After sign-in, the dashboard fetches the available orders and opens the Requests inbox. The order selector changes which order its screens display; it does not create a new order.
5. Browser sessions are held in memory. Refreshing or expiring the page requires signing in again.

### B. Order setup and commercial decisions

1. The leader reviews the order, quantity, deadline, materials-per-piece assumption, and costing breakdown.
2. The backend calculates materials, wages, overhead, floor price, target price, and quote. The leader evaluates a buyer offer against those figures.
3. Below-floor offers require a passed price-override vote before acceptance. The UI should keep an evaluated offer/material assumption visible while the leader stays on the page; refresh/reload behavior uses persisted backend order values.
4. Cash flow displays the selected payment-term schedule, inflows, outflows, running balances, and peak funding gap. It does not transfer or borrow money.
5. A rules preset can be proposed and voted on. Rules lock only after the required vote passes and the leader applies them. Settlement requires locked rules.

### C. Teams, daily work, and leader review

1. The backend proposes stage teams and scoring information. The leader can approve the proposal or submit an explicit override with a reason.
2. Daily targets use stage quantities, configured target windows, carry-over, and upstream production caps. Cutting output constrains stitching; stitching output constrains finishing. Downstream caps can be zero until upstream counts are approved.
3. A worker submits hours or a team lead submits a count through the voice/text assistant. Submissions require explicit read-back confirmation and arrive as provisional entries.
4. The leader reviews the Requests inbox and approves or rejects each provisional hours/count record. Only approved values feed subsequent calculations and settlement.
5. A worker's role and active team assignment determine which operations are allowed. Ordinary members can log their own hours. Team counts are restricted to an assigned team lead.
6. Quality checks are human/leader-entered sample observations. Automated photo defect detection is not implemented.

### D. Worker voice and text interaction

1. The worker opens the HTTPS `/worker` PWA on a phone. The worker can add it to the home screen. This is a web app, not a native APK and not a dialable phone number.
2. The worker chooses voice, text, or combined voice + text, accepts the app's session notice, and starts a WebRTC session. Microphone permission is required for speaking. Typed messages can be used in the same combined session.
3. The FastAPI session broker calls Lyzr's session-start endpoint with server-held provider credentials. It returns short-lived connection material to the browser; the provider API key is not exposed to the phone.
4. At the start of the conversation, the Lyzr Voice Agent explains the purpose and asks for explicit consent. It must not verify or access member data if the caller declines or is unclear.
5. After accepted consent, the agent collects the member ID and PIN and calls member verification. The backend checks the PIN hash/lockout state and returns a signed member session plus the active role/team context.
6. For protected actions, the agent passes that session in `X-Voice-Session`. The API validates the token and requires the requested member ID to match the authenticated member. The member's role and team assignment are also checked.
7. The agent reads prepared backend messages for supported topics. It should not invent balances, earnings, hours, or operational figures.
8. For hours/counts, the agent asks for a value, reads it back, and submits only after confirmation. Decimal hours are converted exactly to hundredths by the API (for example, 4.5 hours is stored as 450 hundredths). Repeated submissions for the same member/team/day can be rejected as duplicates.
9. A member may describe a concern to open a dispute or request a callback. The backend records these events for leader follow-up. Dispute text should be collected and passed explicitly; the leader should agree an outcome with the member before marking a dispute resolved.
10. The leader's Call log stores voice event types and outcomes. It does not store audio or raw transcripts in this prototype. Do not promise audio/transcript privacy beyond the actual provider configuration; confirm provider retention settings separately.

### E. Buyer milestones

1. The leader submits a sample for buyer review from the dashboard.
2. The intended buyer opens a long, random, private order-specific URL. The buyer can approve only a submitted sample for the mapped order.
3. When the order has actually been delivered in the demo scenario, the leader requests delivery confirmation and the buyer confirms it.
4. State changes are persisted and added to the ledger. The page displays order-level status, not individual worker records. The link is a bearer credential: anyone holding it can access that order's permitted buyer actions. Keep it private.

### F. Recovery Agent and order health

1. The backend computes team risk, shortfall, available helpers, hours caps, and feasible recovery simulations.
2. The Lyzr Recovery Agent receives those tool results and returns a structured ranking/explanation, such as lend helpers, add hours, or extend deadline when feasible.
3. The backend validates the agent's output against the tool results and rejects invented/unsupported numbers or options. It records attempts/traces and creates a pending proposal.
4. The leader reviews the options and approves or rejects a proposal. The agent cannot approve, reassign, extend, or otherwise execute it. Approval remains a human action.

### G. Settlement, ledger, and exports

1. Rules must be locked before a settlement draft can be created.
2. The backend builds stage pools from approved team counts and stage rates, then apportions them across approved work hours using the configured splitting rule. It applies configured retention and any recorded liability inputs.
3. If actual revenue/materials are unavailable, surplus remains unavailable instead of being fabricated. Unallocated pools are shown separately when there are no approved hours for a stage.
4. Members acknowledge their own payout statement; a discrepancy can open a dispute and pause that line. A payout vote and leader approval are required before the settlement is marked approved.
5. The ledger hash chain is verified for tampering. The fairness-debt metric stays neutral/unavailable where historical entitlement shares are absent; it must not be presented as a complete historical fairness analysis.
6. Excel and PDF reports are generated from saved backend data. The prototype records payout decisions/receipts; it does not transfer money.

## 7. Where agentic AI is used

| AI component | What it does | What remains deterministic or human-controlled |
| --- | --- | --- |
| Lyzr Voice Agent | Conversationally guides consent, PIN verification, prepared information requests, hours/count collection, disputes, and callbacks through API tools. | API verifies consent/session/identity/role; numeric values and records come from backend responses; leader confirms/rejects provisional work. |
| Lyzr Recovery Agent | Ranks/explains recovery options using risk and simulation results supplied by backend tools. | Backend calculates all numbers and validates the result; leader approves/rejects; agent has no execution/approval tool. |
| No LLM in these calculations | Not applicable. | Costing, offer floor, cash-flow schedule, targets, team constraints, risk simulations, decimal-hour storage, settlement allocation, and ledger integrity are code-driven. |

The agent improves access to workflow through natural conversation and provides a readable explanation of options. It is not the authority for money, identity, eligibility, approval, or factual records.

## 8. Technology and repository map

| Path/component | Responsibility |
| --- | --- |
| `app/main.py`, `app/routers/` | FastAPI startup, API routes, authentication, voice and worker-session endpoints. |
| `app/models.py` | SQLAlchemy relational entities such as orders, members, teams, attendance, counts, disputes, votes, payouts, events, and ledger rows. |
| `app/engines/` | Deterministic costing, cash-flow, rules, team, risk, and settlement calculations. |
| `app/seed.py` | Synthetic demo seed/reset data. Reset is destructive to the selected demo database; do not run against real data. |
| `dashboard/` | Static leader-facing browser interface. |
| `app/` plus `render-staging.yaml` | FastAPI staging API and separate PostgreSQL deployment configuration. |
| `app/routers/voice_agent.py`, `/worker` app | Server-side Lyzr session broker plus worker PWA. |
| Root Next.js app (`app/api/buyer/[token]`, buyer pages) | Server-side buyer adapter and buyer portal. API key stays on server. |
| `docs/` | API contract, deployment notes, evaluation/status files, field-validation plan, and this handoff. |
| `phone-experience/`, `quality-check/`, `exports/`, `integration/` | Supporting voice-flow, quality, reporting, and integration modules. |

Local development dependencies: Python packages in `requirements.txt`; Node packages in `package.json`; current frontend scripts include `npm run dev`, `npm run build`, and `npm test`. Render uses the repository's Blueprint YAML files. Local state/config belongs in an untracked `.env`; never commit secrets.

## 9. Environments and links

| Environment | URL / use | Data boundary |
| --- | --- | --- |
| Staging API | `https://sakhi-sutra-api-staging.onrender.com` | Dedicated staging PostgreSQL, synthetic evaluation records. |
| Staging API health | `https://sakhi-sutra-api-staging.onrender.com/health` | Read-only health check. |
| Voice OpenAPI | `https://sakhi-sutra-api-staging.onrender.com/openapi/voice.json` | Tool contract for Lyzr staging voice tools. |
| Leader dashboard | `https://sakhi-sutra-leader-dashboard.onrender.com` | Public page; sign-in required. Deploy is manual; confirm latest commit. |
| Worker PWA | `https://sakhi-sutra-worker-voice.onrender.com/worker` | Verify exact URL in Render service details before sharing. |
| GitHub | `https://github.com/devanshgehlot/Sakhi-Sutra` | Public source repository. |

**Secret rules:** Never put `SAKHI_API_KEY`, Lyzr API keys, leader password, member PINs, voice session tokens, consent tokens, or buyer bearer URLs in source, presentations, public chat, screenshots, or logs. Staging test credentials are synthetic and should be delivered privately if needed. The team has rotated keys during setup; use the current Render value, not old terminal history.

## 10. Build, run, and operate

### Local API and dashboard

1. From the repository root, install Python dependencies with `py -m pip install -r requirements.txt` and configure a private local `.env` based on `.env.example`.
2. Start the API with `.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload` (or `uvicorn app.main:app --reload` when the environment is active). The API is normally at `http://127.0.0.1:8000`.
3. Set local CORS to include the dashboard's exact origin, for example `http://127.0.0.1:8080`.
4. In a second terminal, serve the `dashboard/` folder using `python -m http.server 8080 --bind 127.0.0.1`, then open `http://127.0.0.1:8080`.
5. Sign in with the local leader credentials configured for the backend. A running dashboard without a running API will show “Could not reach”/“Failed to fetch”; a wrong environment/order can show empty queues or “Order not found.”

### Local worker app

Install Node dependencies with `npm ci`, then run `npm run dev`. The worker development page is normally `http://localhost:3000/worker`. Start the FastAPI backend separately and configure the local API base. Microphone access on a phone requires a secure HTTPS origin; use the deployed worker service for phone testing.

### Render operations

The services use manual deploys (`autoDeploy: false`). After pushing intended code, deploy the matching commit separately to API and dashboard; deploy the worker service if its code changed. Confirm each service says **Live**, open the health URL, sign in, and check one read and one harmless workflow. Never use demo reset/tamper actions on shared or production data. Match dashboard, worker tools, and backend to the same staging base/order.

## 11. Testing and evidence status

- The owner reports that VA-01 through VA-30 passed. `docs/voice-agent-evaluation.csv` now records them as `PASS_REPORTED`; per-case trace references were not provided, so these remain team-reported rather than independently audited results.
- The owner recalls testing RA-01 through RA-20. `docs/recovery-agent-evaluation.csv` retains prior live evidence for RA-01 through RA-11 and RA-20 and records RA-12 through RA-19 as `PASS_REPORTED`; attach sanitized per-case evidence if available. All cases have automated/unit evidence recorded as `PASS_UNIT`.
- The repository includes Node tests and Python tests/integration scripts. A previous local report records two Node tests passing and a successful Next.js production build; rerun only if needed for the final release and record the actual command/output/date.
- The project has been exercised against synthetic staging fixtures and by its owners/team. That is not the same as independent QA, an SHG participant study, or production acceptance.
- Voice call-log records events/outcomes, not audio/transcripts. Check the Lyzr/Render/provider retention controls before making any broader data-retention promise.

## 12. Limitations and decisions

- No SHG leader/member/owner interview or usability session is documented; field validation remains outstanding.
- No actual worker/customer database is included. The seed and added earnings/payout fixtures are synthetic.
- The phone experience is an HTTPS installable PWA using WebRTC, not a native Android APK, an ordinary dialable phone number, or a confirmed PSTN/DTMF service.
- Current voice interactions are English-only. Other languages require translation, native-speaker review, tool-flow testing, and updated prepared messages.
- Photo-based defect recognition is not implemented. Quality checks are entered/reviewed by a leader.
- Settlement figures are calculations and recorded approvals, not real bank transfers or payouts.
- Buyer sample and delivery actions record milestone confirmations; they do not inspect the physical sample or prove physical delivery.
- Historical entitlement data is missing, so the fairness ledger cannot claim a historical fairness score.
- The public dashboard is intended for a controlled, operator-led demo. Do not hand out shared leader credentials to judges. The worker/buyer links and service credentials also need controlled handling.
- Render free services may sleep or have resource/retention limitations. Confirm current plan/database persistence and backups before relying on long-lived records.

## 13. Remaining closeout checklist

1. **Deploy and verify the latest leader workflow commits** on the staging API and dashboard. Confirm leader sign-in, member creation with the intended role/team, PIN reset/unlock, member verification from the rules vote booth, readable hours/count inbox details, dispute description and resolution, and the selected order.
2. **Reconcile the Voice evaluation matrix.** Ask the teammate for sanitized case results/evidence, update VA-01–VA-30 honestly, and identify any skipped, blocked, or provider-limited cases. Never include secrets or raw personal information.
3. **Finish a fresh end-to-end staging rehearsal:** worker consent → member verification → submit a new hours/count request → leader approval → dispute/callback review if demonstrated → recovery proposal review → lock rules → settlement draft/vote/approval → ledger verification → Excel/PDF export → buyer sample/delivery milestone. Use unique synthetic entries or a reset only when the team agrees and only on isolated staging.
4. **Prepare the final judge package:** presentation, public demo video, stable links, a private credential plan, and an explicit slide on limitations/user-research status. Upload/share only after checking for secrets and private buyer URLs.

The closeout is complete when the latest intended code is live, smoke checks pass on the public staging URLs, evaluation evidence is reflected in the repository, and the team has a reproducible demo path. This does not imply readiness for real SHG production use.

## 14. Suggested judge walkthrough (5–7 minutes)

1. Introduce the problem and clearly identify the prototype's synthetic-data boundary.
2. Sign in to the leader dashboard and select the staging test order.
3. Show the quote and cash-flow assumptions; explain the backend calculates the values.
4. On the worker phone PWA, demonstrate consent, verification, and one read-only message; then submit one confirmed synthetic work record.
5. Return to the dashboard Requests inbox and approve/reject that record. Show the dispute detail/resolution only if a separate synthetic dispute has been created.
6. Show one recovery proposal and point out that the leader, not the AI, selects whether to approve it.
7. Briefly show settlement/ledger/export and the buyer milestone if prepared. State that payouts are simulated.
8. Close with limitations: no participant interviews yet, English baseline, no automated photo analysis, and no real-money transfer.

Before screen recording, hide API keys, passwords, PINs, session tokens, buyer bearer links, browser autofill, and unrelated personal information. Prefer synthetic staging data and a fresh browser profile.
