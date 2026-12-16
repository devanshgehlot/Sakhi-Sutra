# Sakhi Sutra API contract

Base app schema: `/openapi.json`. Separate Lyzr schemas: `/openapi/voice.json` and `/openapi/agent-tools.json`. Send `X-API-Key` with every route except `GET /health`.

## Core `/api` routes

| Method | Path | Purpose |
|---|---|---|
| POST | `/api/orders` | Create order |
| GET | `/api/orders/{order_id}` | Read order and costing shape |
| POST | `/api/orders/{order_id}/offer` | Offer evaluation / override requirement |
| GET | `/api/orders/{order_id}/cashflow?terms=A\|B\|custom` | Funding plan |
| POST | `/api/orders/{order_id}/cashflow` | Custom funding plan; body accepts `terms`, `custom_payments`, `material_purchases`, and `wage_runs`, each schedule row using `{day, amount}` |
| PUT | `/api/orders/{order_id}/rules` | Set order rules |
| POST | `/api/orders/{order_id}/rules/lock` | Lock rules |
| POST, GET | `/api/votes`, `/api/votes/{vote_id}` | Create/read vote |
| POST | `/api/orders/{order_id}/teams/form` | Propose teams |
| POST | `/api/orders/{order_id}/teams/approve` | Approve team proposal |
| GET | `/api/orders/{order_id}/targets` | Daily targets |
| POST | `/api/attendance`, `/api/team-entries` | Record hours/count |
| PATCH | `/api/attendance/{entry_id}`, `/api/team-entries/{entry_id}` | Confirm/reject entry |
| POST | `/api/quality-checks` | Record quality check |
| POST | `/api/orders/{order_id}/simulate-day` | Advance scripted day |
| GET | `/api/orders/{order_id}/today?limit=5` | Leader decision queue, capped at five items |
| POST | `/api/buyer/order-requests` | Buyer capability-token submission of a proposed order |
| GET | `/api/buyer/order-request-status/{request_id}` | Buyer reads only a request associated with its capability token |
| GET | `/api/buyer/order-requests` | Leader inbox of buyer order proposals |
| POST | `/api/buyer/order-requests/{request_id}/decision` | Leader accepts as draft or sends negotiation response/counter-offer |
| POST | `/api/buyer/order-request-status/{request_id}/decision` | Private buyer link accepts the leader counter-offer as a draft or submits a buyer counter-offer |
| GET | `/api/orders/{order_id}/risk` | Team shortfall/risk |
| GET | `/agent-tools/shortfall`; POST `/agent-tools/simulate-option` | Recovery Agent read/simulate tools |
| POST | `/api/orders/{order_id}/recovery/agent-propose` | Run configured Lyzr Recovery Agent; persist trace and pending proposal |
| POST | `/api/proposals/{proposal_id}/approve` | Leader approves proposal |
| POST | `/api/proposals/{proposal_id}/reject` | Leader rejects a pending recovery proposal |
| GET | `/api/members/{member_id}/statement`; POST `/api/members/{member_id}/statement/ack` | Statement and acknowledgement |
| POST | `/api/disputes` | Open payout dispute |
| POST | `/api/orders/{order_id}/settlement/draft`, `/api/orders/{order_id}/settlement/approve` | Draft / approve group settlement |
| POST | `/api/payouts/{payout_id}/receipt` | Record receipt |
| GET | `/api/orders/{order_id}/payouts` | Leader payment status and outstanding amount summary |
| POST | `/api/payouts/{payout_id}/payment-status` | Leader advances tracking from approved to payment initiated to paid confirmed |
| GET | `/api/calls` | Call log |
| GET | `/api/orders/{order_id}/report?format=xlsx\|pdf` | Leader-only Excel/PDF download from an already saved settlement; does not create or mutate a settlement |
| GET | `/api/ledger/verify`; POST `/api/admin/tamper`; POST `/api/admin/reset` | Ledger/admin stubs and seed reset |

## Voice `/voice` routes

`POST /voice/consent`, `POST /voice/verify`, `GET /voice/message`, `POST /voice/log-hours`, `POST /voice/report-count`, `POST /voice/dispute`, `POST /voice/callback`. Protected member routes require a valid `X-Voice-Session` issued by verification. `GET /voice/message` accepts `my_allocation`, which reads only the verified member's own recorded team/order assignment; the staging Lyzr tool and agent instructions must expose/use this topic to make it available in conversation.

## Important implementation notes

Buyer order intake is authenticated with `X-Buyer-Intake-Token` plus the service API key. The JSON request is `{ "item":"school shirts", "qty":200, "deadline_day":12, "offer":230, "note":"optional" }`; `offer` and `note` may be null. A leader decision uses `{ "data": { "decision":"accept" } }` to create a draft order, or `{ "data": { "decision":"negotiate", "leader_message":"...", "counter_offer":230 } }`. On a `negotiation_sent` request, the buyer uses their private link to POST `{ "data": { "decision":"accept_counter" } }` or `{ "data": { "decision":"counter", "counter_offer":240, "buyer_message":"optional" } }` to `/api/buyer/order-request-status/{request_id}/decision`. The matching capability token is required; the token is never placed in the JSON body. Buyer request statuses include `pending`, `negotiation_sent`, `buyer_countered`, and `accepted` (accepted as a draft only). Either party's accepted amount becomes the draft order offer; leader/group review still determines final terms. Buyer status reads require the same capability token used to create the request.

Payment tracking is leader-only. `GET /api/orders/{order_id}/payouts` returns payout lines, `amount_due`, and totals by status. `POST /api/payouts/{payout_id}/payment-status` uses `{ "data": { "status":"payment_initiated" } }` after an approved payout, followed by `{ "data": { "status":"paid_confirmed" } }` only after the external transfer completes. This is an audit/status record, not a money transfer.

- OpenAPI uses JSON, snake_case, and string IDs. Money is whole-rupee integers.
- Attendance stores hundredths of an hour as an integer (for example, 450 means 4.5 hours); the voice adapter converts exact decimal text to this representation.
- The Section 5 sample lists six stitching-skilled members, four assigned plus Kavita and Savitri on the bench. This seed assigns the four core stitchers and leaves helpers unassigned until an approved recovery action.
- Some prototype routes still use a generic `{ "data": {} }` envelope. Check each route's OpenAPI schema and the route notes below before adding a client.

## Costing and offer (implemented)


## Cash-flow planner (implemented)

`GET /api/orders/{order_id}/cashflow?terms=A|B` returns balance series, the material funding gap, and the full-order peak gap. `POST /api/orders/{order_id}/cashflow` accepts a custom schedule, for example `{ "terms":"custom", "custom_payments":[{"day":0,"amount":16800},{"day":6,"amount":16800},{"day":12,"amount":22400}], "material_purchases":[{"day":0,"amount":29000}], "wage_runs":[{"day":7,"amount":9500},{"day":12,"amount":9500}] }`. Schedule amounts are whole rupees and custom installments must total the order revenue. Preset material gaps match the handoff: A Rs 12,200; B Rs 1,000. Default milestone/wage dates are clearly included in the response as demo assumptions and can be replaced through the custom endpoint.

## Rules, votes, and offer acceptance (implemented)

`PUT /api/orders/{order_id}/rules` accepts `{ "data": { "rework_preset":"balanced" } }` (or `protective` / `strict`) with optional allowed overrides; it returns the resolved rule JSON. `POST /api/orders/{order_id}/rules/lock` locks the current rules; later updates return 409 and append a `locked_rules_mutation_rejected` ledger row. The default quorum is a leader plus two members. The vote stub is now persisted: `POST /api/votes` accepts `{ "data": { "order_id":"order-school-shirts", "type":"price_override", "options":{}, "reason":"...", "cast":[{"actor_id":"leader-1","role":"leader","choice":true},{"actor_id":"member-1","role":"member","choice":true},{"actor_id":"member-2","role":"member","choice":true}] } }`; each actor can vote once. Supported types are price_override, rules, loan_terms, payout_approval, and batch_rejection. `GET /api/votes/{vote_id}` reads its result. `POST /api/orders/{order_id}/offer/accept` accepts `{ "data": { "vote_id":"..." } }`; a below-floor offer requires a passed override vote for that same order. These prototype vote role claims are not authentication; role enforcement is part of Person 1 Task 10.

## Team formation and daily targets (implemented)

`POST /api/orders/{order_id}/teams/form` proposes the seeded stage teams, bench, stage value, and candidate score components; it returns a `proposal_id` and requires leader approval. Candidate scores are normalized from 0 to 1. Quantitative historical entitlement shares are not in the current data contract, so fairness debt is marked unavailable and neutral until those records exist. Approve with `{ "data": { "proposal_id":"..." } }`. An override supplies a replacement `teams` array and a required `reason`. `GET /api/orders/{order_id}/targets` computes targets for each stage's configured window, carries shortfalls, limits stitching by cumulative approved cutting output and finishing by cumulative approved stitching output, and persists the resulting rows. Before upstream counts are approved, the downstream cap is zero.

Team count entry now persists provisionally: `POST /api/team-entries` body `{ "data": { "team_id":"team-cutting", "day":1, "qty":20, "reported_by":"leader", "source":"leader", "idempotency_key":"cutting-day-1-demo" } }`. Confirm via `PATCH /api/team-entries/{entry_id}` with `{ "data": { "status":"approved" } }`; approved counts feed the next target calculation.

## Attendance and Simulate Day (implemented)

`POST /api/attendance` accepts `{ "data": { "member_id":"1", "team_id":"team-stitching", "day":3, "hours":450, "source":"leader" } }`; hours are integer hundredths (450 = 4.5 hours). It persists a provisional row and emits `attendance_logged`. Over 600 (6 hours) adds a neutral re-check flag. `PATCH /api/attendance/{id}` with status `approved` or `rejected` records the leader decision.

`POST /api/orders/{order_id}/simulate-day` accepts `{ "data": { "scenario":"S1" } }` and advances exactly one day. Call it six times from a reset order to reach day 6; S1 records the scripted stitching counts 22, 20, 21, 21 on days 3–6, then evaluates the stage with the same deterministic risk engine exposed by `/api/orders/{order_id}/risk` and emits `shortfall_detected` when the calculated shortfall is positive. With no recent quality samples, the reject-rate input is 0 and the API identifies it as `no_recent_sample`; the engine does not use member defect profiles as a substitute for measured recent rejection data.

Recovery action approval accepts a persisted `Proposal` whose `type` is a recovery action and `options` contains `order_id` and an `options` map; `POST /api/proposals/{id}/approve` with `{ "data": { "chosen":"lend_helpers" } }` adds skilled helper rows through the order deadline, records approval and emits `proposal_approved`. `extend_deadline` shifts the order deadline and stage end days. Hours changes remain recorded as an approved recovery choice but need a future per-stage schedule field to affect scheduling.

## Voice tools (implemented)

`GET /openapi/voice.json` publishes the full Render voice server URL and explicit Appendix A operation IDs: `verify_member`, `get_message`, `log_hours`, `report_count`, `open_dispute`, and `request_callback` (plus the consent operation). OpenAPI marks `X-API-Key` as required for every operation. Protected member operations also expose `X-Voice-Session` as a required per-call header parameter so tools can forward the session returned by `verify_member`; the backend validates it on every protected request. Consent and verification require only the service key plus the consent token in the verify body.

`POST /voice/consent` records an explicit accepted/declined choice before PIN verification. Accepted choices return a signed, short-lived `consent_token`, which must be included in `POST /voice/verify`; declined choices return no token and stop the flow. Successful verification associates the consent event with that member and sets `Member.consent_voice`. This prototype logs work events, not call audio. Verification returns active team context when available, a signed 30-minute session token, and locks the member after three failed attempts. Send both `X-API-Key` and the returned session token as `X-Voice-Session` to protected voice routes. Every protected request checks its `member_id` against the authenticated member. `GET /voice/message?member_id=1&topic=my_hours&language=en` returns a prepared English sentence generated from stored records; missing data produces a safe fallback. `POST /voice/log-hours` accepts decimal hours (for example `4.5`) and converts them exactly to integer hundredths (`450`) for storage. `POST /voice/report-count` additionally requires the verified member to be that team's lead. Disputes and callbacks are persisted and call-log events are recorded. Demo seed PINs are shared prototype credentials only; do not use them as dedicated integration credentials.

## Settlement (implemented)

`POST /api/orders/{order_id}/settlement/draft` requires locked order rules. It builds stage pools from approved team counts times the stage rate, then splits each pool by approved hours using largest remainder. Balanced retention is 5%. The optional body `{ "data": { "revenue_received":56000, "materials_actual":29000 } }` enables surplus calculation; without actual revenue input, `surplus_total` is null. Each payout line records gross, retention, liability, net, and surplus share. Pools without any approved hours are returned as `unallocated_stage_pools` rather than silently assigned. `GET /api/members/{member_id}/statement` returns that member's lines. Acknowledge with `{ "data": { "payout_id":"...", "acknowledgement":"correct" } }`; use `something_wrong` to open a dispute and pause that line. Create a passed `payout_approval` vote for the order, then include its `vote_id` in settlement approval. Disputed lines stay paused while other lines proceed. `POST /api/payouts/{id}/receipt` records receipt only for an approved line; it never moves money. Liability stays zero unless liability amounts are entered in a later quality/liability workflow; a defect flag alone is not converted into a rupee charge.

## Ledger verification (implemented)

New ledger hashes use `sha256(prev_hash + canonical_json(entry))`, where the canonical entry includes `seq`, UTC timestamp, actor, action, and payload. Verify checks both previous-hash links and entry content and returns the first broken sequence. It accepts legacy payload-only hashes from earlier prototype deploys during transition. `POST /api/admin/tamper` with `{ "data": { "seq": 1 } }` marks the selected payload without changing its hash; verify should then name that sequence. Reset clears the entire demo database, including its ledger.

## Authenticated roles and access log (implemented)

All routes still require the service `X-API-Key`. For dashboard operations, obtain a short-lived leader session with `POST /api/auth/leader` and send its token as `X-Sakhi-Session`; the service key is the trusted admin credential for this prototype. A buyer session is order-scoped via `POST /api/auth/buyer?order_id=...`. Members and team leads use the signed session returned by `/voice/verify` as `X-Voice-Session`. Server checks use the signed role and member ID: member/team-lead statements are self-only, team-lead count entry is limited to their assigned lead team, and buyers cannot read statements or wage reports. Every statement or voice-message read appends an `access_log` row. Votes are created by the leader, then each voter calls `POST /api/votes/{vote_id}/cast` with their own session and `{ "data": { "choice": true } }`; the server derives actor and role from that session, not caller-supplied role labels. Buyer links remain prototype tokens protected by the service API key and should be shared only with the intended buyer.

## Reliability data and engine tests (implemented)

`POST /api/orders/{order_id}/reliability` records a leader-confirmed `delivered_on_time` boolean once per order. `POST /api/quality-checks` persists sample and defect counts. `GET /api/reliability` reports on-time delivery, rejection rate, and disputes per order with numerator/denominator counts; unmeasured percentages are `null`. No performance values are seeded. Run the combined Python suite with `py -m unittest discover -s tests -v`.

## Recovery Agent tools and number validation

`GET /openapi/agent-tools.json` is the read-only tool contract for Person 2's Recovery Agent. `GET /agent-tools/shortfall?order_id=...&team_id=...` returns order and team identifiers, `stage`, `current_day`, `stage_qty`, cumulative `target` and `actual`, `recent_daily_rate`, `recent_reject_rate`, `reject_rate_source`, `projected_finish`, `shortfall`, `shortfall_pct`, `risk_band`, `days_left`, eligible `available_helpers`, `current_hours_per_member`, and `daily_hours_cap`. The reject rate is the defects divided by sample size across the last three recorded quality checks; when there is no sample, it is 0 and labeled `no_recent_sample`. `POST /agent-tools/simulate-option` accepts `{ "order_id":"order-school-shirts", "team_id":"team-stitching", "option":"lend_helpers", "helpers":["5","6"] }`; for hours, `extra_hours` means hours added per member (fractional values are allowed); for extension, `extend_days` is required. Each response gives the computed projected finish, shortfall, risk band, affected people, and relevant resulting inputs. Supported options are `lend_helpers`, `add_hours`, and `extend_deadline`. The tools only simulate and never execute an option; successful live responses use `stub: false`.

`app.engines.number_validation.validate_agent_numbers(agent_output, tool_results)` checks digit-form and common English number-word claims against the tool results. `app.engines.recovery_agent.validate_recovery_output` also checks the proposal JSON and ensures every option's projected finish, shortfall, risk band, and affected people exactly match that same option's tool result. `POST /api/orders/{order_id}/recovery/agent-propose` calls Lyzr, retries one invalid response with validator feedback, saves each attempt in `agent_traces`, then creates a pending proposal from server-computed results. It never approves or executes. The route requires `LYZR_API_KEY` and `LYZR_AGENT_ID` in the server environment; see `docs/recovery-agent-instructions.md` and the [Lyzr inference API](https://docs.lyzr.ai/agent-apis/agents/Chat).

`docs/recovery-agent-evaluation.csv` records live and automated status separately. RA-01 through RA-11 and RA-20 have live evidence; RA-12 through RA-19 are unit-tested fault-injection cases and remain `NOT_RUN` live. A unit-test pass is not a live Lyzr evaluation.

## Leader Today queue contract

`GET /api/orders/{order_id}/today?limit=5` is leader-session-only and returns the highest-priority pending items for the selected order. `limit` must be from 1 through 5. The response is `{ "order_id", "current_day", "items", "total_count", "has_more", "stub": false }`. Each item has a stable prefixed `id`, `kind`, `priority` (`urgent`, `high`, or `normal`), plain-language `title` and `summary`, `order_id`, optional `team_id`/`stage`/`day`, `status`, `source`, `evidence`, and `actions`.

Kinds are `attendance_confirmation`, `team_count_confirmation`, `recovery_proposal`, `quality_flag`, and `payout_dispute`. Attendance and count cards include evidence (`hours_hundredths` or `qty`, member/reporter, source, and flags) plus ready-to-call PATCH actions whose body is `{ "data": { "status":"approved" } }` or `rejected`. Recovery cards include the tool-derived option evidence and one POST action per option to `/api/proposals/{proposal_id}/approve`, plus a reject action at `/api/proposals/{proposal_id}/reject`. Quality and dispute cards currently return evidence with an empty `actions` list because those workflows do not yet have a leader resolution endpoint; the UI should present them for review without showing a false approve/reject button. `has_more` tells the dashboard when more than the requested number of items remain.
