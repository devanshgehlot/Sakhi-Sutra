# Report data schema v2 (stage pools split by approved hours, PDF v2)

`report_builder.py` takes ONE dict. `sample_report_data.json` is a full example, stamped **SAMPLE** (fixture for local tests, not engine output).
The old per-member piece-rate shape (PDF 1) is no longer accepted and gives a clear error.

| Key | Type | Notes |
|---|---|---|
| `meta.schema_version`, `order_id`, `buyer`, `item`, `qty`, `wage_run` | | `wage_run` is a payouts field |
| `meta.is_sample`, `meta.label` | bool / text | `true` prints a red SAMPLE banner. Set `false` for real data |
| `meta.verify_url` | text | QR code + Excel "Verify" sheet. Today `GET /api/ledger/verify` (in contract). Better: Person 3's ledger page URL |
| `income.revenue_received` | int | whole rupees |
| `costs.materials`, `costs.overhead`, `costs.group_absorbed_liabilities` | int | |
| `wages.total` | int | must equal the sum of stage pools |
| `retention_pct` | int | display only (e.g. 5) |
| `surplus.rule`, `surplus.total` | text / int | rule per the locked rules JSON |
| `stage_pools[]` | list | `stage` (cutting/stitching/finishing), `approved_pieces`, `stage_rate`, `pool`, `members[]` |
| `stage_pools[].members[]` | list | `name, approved_hours, gross, retention, liability, net, surplus_share, payout_status` (money = int; status = draft / acknowledged / approved / paid_confirmed) |
| `overrides[]` | list | `when, type, detail, reason, voted_by` |
| `disputes[]` | list | `member, line, status, amount_held` |

## What the builder CHECKS (it never recalculates or rounds money)
pool = approved_pieces x stage_rate; member gross adds up to the pool; each gross is within 1 rupee of its exact hours share (largest-remainder rounding);
net = gross - retention - liability; wages.total = sum of pools; surplus = revenue - materials - wages - overhead - absorbed liabilities (formula 4.4);
member surplus shares add up to surplus.total; all money values are integers. Any failure raises `ValueError` and no file is written.

## STILL REQUIRED FROM PERSON 1 (not in the contract yet)
The response of `GET /api/orders/{id}/report` (and the statement/settlement data) is not published, so the mapping from it to this dict is still to be written.
Needed fields: per stage `approved_pieces`; per member `approved_hours`, `gross`, `retention`, `liability`, `net`, `surplus_share`, `payout_status`;
overrides (from votes/ledger incl. reason); disputes (from `disputes`); `revenue_received`, `materials_actual`, `overhead`, `group_absorbed_liabilities`.
Report totals must match Person 3's settlement screen: compare them once both use real data.

## Backend-driven report (new): `backend_report.py` and `build_backend_report.py`
Separate from the sample-based schema above, because the real backend does not return everything the sample has. Verified against Person 1's code:
* `GET /api/orders/{id}/report` now downloads Excel/PDF from an already saved settlement. It is read-only and returns 409 until a wage run exists. The standalone builder below can still consume a saved draft JSON.
* Payout lines are re-read from `GET /api/members/{id}/statement` and must equal the draft response, or the report is refused.
* Income received and actual materials are **not stored** by the backend: pass `--revenue-received` and `--materials-actual` (same values given when drafting) or they print as "not available".
* **Not available:** approved hours per member, stage of each payout line, member names for payout lines, a list of overrides (pass `--vote-id`), and disputes not tied to a payout line. The call log is available as individual persisted voice events, but audio/transcripts are not captured.
* Reconciliation: payout gross + unallocated pools = stage pools; net = gross - retention - liability; surplus shares = surplus total; integers only. The ledger result is read live from `GET /api/ledger/verify`.
* The QR/verify address defaults to `{base}/api/ledger/verify`, which needs the API key and a leader session: **a phone cannot open it**. Person 3's ledger page URL is needed (`--verify-url`).
Run: `python exports/build_backend_report.py --order-id order-school-shirts --member-ids 1-10 --draft-json draft.json --revenue-received 56000 --materials-actual 29000`

## Reports from the REAL backend (`backend_report.py`, `build_backend_report.py`)
`GET /api/orders/{id}/report` now builds a downloadable report from persisted wage-run and payout records. The standalone builder can also use the leader's saved `settlement/draft` response (stage pools, unallocated pools, surplus_total, payout lines),
each member's `GET /api/members/{id}/statement` (cross-check: figures must match or no report is made), `GET /api/orders/{id}` (planned costing), `GET /api/ledger/verify` and `GET /api/calls`.
**Not available from the backend** (shown as NOT AVAILABLE with the reason): approved hours per member, stage per payout, income received and actual materials (inputs to the draft call, not stored), overrides/votes, disputes other than paused lines, call recordings/transcripts.
`settlement/draft` changes backend state, so the builder never calls it unless `--call-draft` is given. Overhead appears only as "implied by backend surplus" when revenue, materials and surplus are all known.
The sample-data report (`report_builder.py`, schema v2 above) is unchanged and keeps its SAMPLE stamp.
