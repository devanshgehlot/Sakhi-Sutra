# quality-check: team-level quality check (Person 4, P1 Task 5)

Quality is checked **per stage team** (cutting, stitching, finishing), never per individual member. **Humans make the final decision.**
The photo model only assists with counts, colour mismatch, a missing button and gross errors. **We do not claim stitch-defect detection.**

| File | What it is | Status |
|---|---|---|
| `quality_check.py` | Checklist, check planning, structured-result validation, confidence routing, pattern flag, quality payload builder, photo-check adapters | Done + unit tested. **No real model was called** |
| `evaluation/evaluate.py` | Precision / recall / count-accuracy harness for 40 to 60 real samples | Done + unit tested on synthetic rows only |
| `evaluation/labels_template.csv`, `predictions_template.csv` | Header-only templates | Done |
| `evaluation/RESULTS_PENDING.md` | What to photograph and how to run it | **Evaluation PENDING: 0 real samples collected, no results** |

## The workflow (as built into the code)
1. **Reference:** the buyer's reference sample photo plus the **5-point checklist**: collar stitching, buttons, size label, colour match, packing (`CHECKLIST`).
2. **First two pieces** of each stage team are checked before the team continues (`plan_checks` returns `first_article`, 2 pieces).
3. **Daily sample** of each stage team's output. The PDF gives **no sample size**, so `plan_checks` requires you to pass one: the leader/team sets it (nothing is invented).
4. **Photo:** the leader (or team) uploads the sample photo. `DirectMultimodalAdapter.check(reference, sample)` returns `{count, issues, confidence}` routed by `route_result`.
5. **Confidence threshold:** below it, or on an invalid reply, or a count that differs from the expected count, the result goes to **leader review**. Default threshold 0.7 is an **assumption** (the PDF names none): tune it from the real evaluation.
   Above the threshold the result is still only an "assist": the leader records the decision.
6. **Leader records the check** with `build_quality_payload` for `POST /api/quality-checks` (fields exactly as the `quality_checks` table: `team_id, day, sample_size, defects, defect_tag, cause_code, photo_url, first_article, decided_by`).
   `decided_by` must be a human: "model", "AI" or "lyzr" is refused. The **cause code** (`workmanship`, `material_or_spec`, `handling`) is chosen by the leader. The model never sets a wage deduction or liability.
7. **Pattern flag (plain code):** `detect_pattern` flags a stage team when 3 or more rejected pieces share one defect tag in its most recent checks (default last 10 checks, an assumption). It emits a `quality_flag` event payload.
   The model may only summarise it (`summary_prompt` passes it the numbers from code and forbids money and blame). It never decides the flag.

## Defect tags (my proposal: agree with Persons 1 and 3)
`uneven_collar, missing_button, wrong_colour, wrong_count, size_label, packing, other`. The PDF defines cause codes but not defect tags. Person 3 needs the same list for the picker.

## Which model call? (decision pending Person 2's Day 1 test)
* If Person 2's test shows **Lyzr agents accept images**: Person 2 configures a Lyzr agent and an adapter is written around it. `LyzrImageAdapter` is a stub that raises `NotConfigured` until then: I did not build Person 2's agent.
* Otherwise: **direct multimodal call.** `DirectMultimodalAdapter(model_call)` takes ANY function `model_call(prompt, [reference_photo, sample_photo]) -> text`. No vendor SDK or key is in this project.
  Replies are parsed (code fences stripped) and validated; any failure routes to the leader, never to a guess.

## Interfaces with others
* **Person 1:** the `POST /api/quality-checks` route stores the row; the photo check function can be called from a route or the dashboard flow. The PDF lists no separate photo-check endpoint, so none is invented: tell me if you want one.
  `quality_flag` event and the "team quality pattern" feed into Person 2's risk (rework time).
* **Person 3:** quality queue, sample photo review, tag and cause-code pickers (use `DEFECT_TAGS` and `CAUSE_CODES`).
* **Person 2:** Day 1 image-input result; model choice; evaluation tables on slides are separate (voice/recovery).

## Backend integration (new): `backend_quality.py`
* `record_quality_check(client, leader_token, payload)` sends `POST /api/quality-checks` with the `{"data": {...}}` envelope. `decided_by` is **not sent**: the server sets it from the leader session. Backend fields: `team_id, day, sample_size, defects, defect_tag, cause_code, photo_url, first_article`.
* `checklist_from_order(order)` reads the order's checklist from `GET /api/orders/{id}` and checks it is exactly the agreed five points.
* `evaluate_photo(adapter, order, reference_photo, sample_photo, expected_count)` returns `{route, reasons, result}`; **nothing is written to the backend** until a leader records the decision.
* `pattern_flags_from_today(today)` runs the deterministic 3-rejection flag over the `quality_flag` items of `GET /api/orders/{id}/today`.
**Not available on the backend (nothing invented):** a photo-evaluation endpoint, a "pending leader review" queue, a list endpoint for past checks (the flag only sees defect rows, capped at 5), validation of `defect_tag`/`cause_code`, and the order's reference photo in `GET /api/orders/{id}`.
Photos: `photo_url` is a text field; there is no upload endpoint, so send a link/reference, not image data. Tested against a stand-in backend only.

## Backend connection (new): `backend_quality.py`
Person 1's backend has **one** quality route: `POST /api/quality-checks` (leader session `X-Sakhi-Session`; body `{"data": {team_id, day, sample_size, defects, defect_tag, cause_code, photo_url, first_article}}`; reply `{id, team_id, sample_size, defects, stub:false}`).
It validates only `team_id` (e.g. `team-stitching`) and that `sample_size`/`defects` are non-negative integers with defects <= sample_size. It does **not** validate tags or cause codes (we do, client-side), and `decided_by` is stamped by the server from the leader session.
* `record_quality_check` sends a human-confirmed check and refuses to treat a stub or a mismatched echo as success.
* `evaluate_for_leader` runs the photo adapter with the order's own five-point checklist (`GET /api/orders/{id}`) and returns `{count, issues, confidence}` + route. Low confidence, an invalid reply or a count mismatch gives `leader_review`. **Nothing is written until a human decides.**
* `pattern_flags_from_today` applies the 3-same-tag rule to `quality_flag` cards from `GET /api/orders/{id}/today`.
* No photo-evaluation endpoint exists and none was invented. Still needed from Person 1: a way to list past checks (the Today queue is capped at 5 and shows only checks with defects), a "needs leader review" queue item, a `quality_flag` event, photo upload (only a `photo_url` string is stored) and the reference photo in the order response. Person 3: the review screen.

## Run
```
python -m unittest discover -s tests -p "test_*.py"
python quality-check/evaluation/evaluate.py --labels labels.csv --predictions predictions.csv --out RESULTS.md   # only when you have 40 to 60 real samples
```
