# Sakhi Sutra documentation index

Use this page to find the right project reference without reading every file.

## Start here

| Need to understand | Read |
|---|---|
| What the prototype does, its main workflows, Agentic AI roles, local setup, and scope limits | [README](../README.md) |
| What is implemented now, what is deployed versus still pending, and the closeout sequence | [Project status and next steps](PROJECT_STATUS_AND_NEXT_STEPS.md) |
| Short closeout snapshot, owner-reported evaluation state, and pre-production gaps | [Prototype closeout status](prototype-closeout-status.md) |
| How the system works in depth and the submission-ready project description | [Prototype workflow and submission reference](mentor_submission_and_prototype_workflow.md) |

## Build, deployment, and operations

| Need to understand | Read |
|---|---|
| API routes, request shapes, authentication, buyer intake, payouts, voice and recovery contracts | [API contract](api-contract.md) |
| Render setup for leader login, order selection, inbox, disputes, members, and payment tracking | [Leader dashboard setup](leader-dashboard-setup.md) |
| Generate and configure private buyer links; submit new order proposals; review and negotiate | [Buyer portal deployment](buyer-portal-deployment.md) |
| Install/use the worker voice PWA, configure Lyzr, and expose the member's own allocation topic | [Worker voice PWA](worker-voice-pwa.md) |
| Staging voice test setup and test fixtures | [Staging voice testing](staging-voice-testing.md) |
| Recovery Agent tools, prompt rules, validators, and operating behavior | [Recovery Agent instructions](recovery-agent-instructions.md) |

## Privacy, evaluation, and validation

| Need to understand | Read |
|---|---|
| Personal data, consent, access/correction/withdrawal/erasure behavior, retention limits, and open privacy risks | [Privacy and data handling](privacy-and-data-handling.md) |
| Voice Agent evaluation cases and reported evidence | [Voice Agent evaluation CSV](voice-agent-evaluation.csv) |
| Recovery Agent evaluation cases and reported evidence | [Recovery Agent evaluation CSV](recovery-agent-evaluation.csv) and [status summary](recovery-agent-status.txt) |
| How to organize field feedback without claiming unperformed validation | [Field validation guide](field-validation-guide.md) |
| Secondary research summary | [Secondary research slide](secondary-research-slide.md) |
| Voice-agent feasibility and deployment boundary notes | [Lyzr voice feasibility](lyzr-voice-feasibility.md) |

## Submission and handoff

- [Mentor prototype reference](mentor_prototype_reference.docx) is a concise system reference.
- [Prototype workflow and submission reference](mentor_submission_and_prototype_workflow.md) contains the broader explanation and submission content.
- Keep real API keys, passwords, member PINs, session tokens, and private capability links out of committed docs and evidence sent publicly.
- `Evidence/` is a local team evidence folder and is intentionally excluded from source-control commits.

## Fast navigation by role

- **Leader/operator:** README, leader dashboard setup, API contract, project status.
- **Worker/voice integrator:** worker voice PWA, staging voice testing, API contract.
- **Buyer-flow integrator:** buyer portal deployment, API contract.
- **Presenter/mentor:** README, mentor prototype reference, prototype workflow/submission reference, closeout status.
- **Privacy reviewer:** privacy and data handling, API contract, closeout status.
