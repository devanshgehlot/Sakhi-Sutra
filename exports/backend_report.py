"""Settlement report built from REAL backend data (Person 1), with every gap shown instead of filled in.

WHAT THE BACKEND ACTUALLY GIVES TODAY (read from api-contract.md and app/routers/api.py):
  * GET /api/orders/{id}/report returns an Excel/PDF download from a saved settlement; it never creates a wage run.
  * POST /api/orders/{id}/settlement/draft returns stage pools, unallocated pools, surplus_total and payout lines. It is a MUTATING call (it creates
    the wage run on first use), so this module never calls it by itself: pass the leader's saved draft response, or opt in with call_draft=True.
  * GET /api/members/{id}/statement (leader session) returns each member's payout lines. Used to cross-check the draft figures.
  * GET /api/orders/{id} gives quote-time costing (planned). GET /api/ledger/verify gives the ledger check. GET /api/calls returns persisted voice events; it does not provide recordings or transcript text.
  * NOT available from the backend: approved hours per member, which stage a payout belongs to, income received and actual materials (these are
    inputs to the draft call and are not stored or readable), overrides/votes list, a disputes list (only lines paused by a dispute are visible).
Those items appear in the report as "NOT AVAILABLE" with the reason. Totals are checked for reconciliation; nothing is recalculated or invented.
"""
from __future__ import annotations

import sys
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / "integration"))
sys.path.insert(0, str(HERE.parent / "phone-experience"))
import sakhi_client as sc  # noqa: E402
from call_log import normalize_backend_rows  # noqa: E402
from openpyxl import Workbook  # noqa: E402
from openpyxl.styles import Alignment, Font, PatternFill  # noqa: E402
from reportlab.lib import colors  # noqa: E402
from reportlab.graphics.barcode.qr import QrCodeWidget  # noqa: E402
from reportlab.graphics.shapes import Drawing  # noqa: E402
from reportlab.lib.pagesizes import A4  # noqa: E402
from reportlab.lib.styles import getSampleStyleSheet  # noqa: E402
from reportlab.lib.units import mm  # noqa: E402
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer  # noqa: E402

NA = "NOT AVAILABLE"
INDIGO_HEX = "243B64"
INDIGO = colors.HexColor(f"#{INDIGO_HEX}")
PAYOUT_FIELDS = ("gross", "retention", "liability", "net", "surplus_share")
_STATUSES = {"draft", "acknowledged", "approved", "paid_confirmed", "paused_dispute"}


class ReportMismatch(ValueError):
    """The figures from different backend routes disagree, or do not reconcile. No report is produced."""


def _table(rows, widths):
    """Build a consistently styled ReportLab table for the backend export."""
    from reportlab.platypus import Table, TableStyle

    table = Table(rows, colWidths=widths, repeatRows=1, hAlign="LEFT")
    table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), INDIGO),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("GRID", (0, 0), (-1, -1), 0.35, colors.HexColor("#ccd4df")),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 5),
        ("RIGHTPADDING", (0, 0), (-1, -1), 5),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
    ]))
    return table


def _is_int(v) -> bool:
    return isinstance(v, int) and not isinstance(v, bool)


def collect_snapshot(client: sc.SakhiClient, leader_token: str, order_id: str, member_ids: list[str], draft_response: dict | None = None, *,
                     call_draft: bool = False, revenue_received: int | None = None, materials_actual: int | None = None,
                     member_names: dict | None = None, verify_url: str | None = None, now: str | None = None) -> dict:
    """Reads the backend and returns a plain snapshot dict (no secrets). Raises ReportMismatch if routes disagree."""
    order = client.get_order(order_id, leader_token)
    if draft_response is None:
        if not call_draft:
            raise ValueError("Pass the leader's saved settlement draft response, or call_draft=True to create/read the draft (a state-changing call).")
        data = {k: v for k, v in (("revenue_received", revenue_received), ("materials_actual", materials_actual)) if v is not None}
        draft_response = client.settlement_draft(order_id, leader_token, data)
    d = draft_response
    if d.get("stub") is not False or "payouts" not in d or "stage_pools" not in d:
        raise ReportMismatch("settlement draft response is missing payouts/stage_pools or is a stub")

    # cross-check every draft line against the member's own statement
    live: dict[str, dict] = {}
    for mid in member_ids:
        try:
            st = client.get_statement(mid, leader_token)
        except sc.NotFound:
            continue
        for row in st["statements"]:
            live[row["payout_id"]] = {**row, "member_id": mid}
    problems = []
    for p in d["payouts"]:
        row = live.get(p["id"])
        if row is None:
            problems.append(f"payout {p['id']} (member {p['member_id']}) could not be found in the statements of the members listed")
            continue
        for k in PAYOUT_FIELDS:        # figures must match; status may legitimately have moved on since the draft (e.g. approved)
            if row.get(k) != p.get(k):
                problems.append(f"payout {p['id']}: {k} differs (draft {p.get(k)!r}, statement {row.get(k)!r})")
    if problems:
        raise ReportMismatch("; ".join(problems))

    ledger = client.ledger_verify(leader_token)
    calls = normalize_backend_rows(client.get_calls(leader_token))
    costing = order.get("costing", {})
    return {
        "meta": {"order_id": order_id, "buyer": order.get("buyer"), "item": order.get("item"), "qty": order.get("qty"), "wage_run": d.get("wage_run"),
                 "data_source": "backend", "is_sample": False, "generated_at": now or datetime.now(timezone.utc).isoformat(timespec="seconds"),
                 "verify_url": verify_url or f"{client.base_url}/api/ledger/verify"},
        "supplied_by_leader": {"revenue_received": revenue_received, "materials_actual": materials_actual},
        "planned_costing": {k: costing.get(k) for k in ("materials_total", "wages_total", "overhead_total", "floor_total")},
        "stage_pools": d["stage_pools"], "unallocated_stage_pools": d.get("unallocated_stage_pools", {}),
        "surplus_total": d.get("surplus_total"),
        "payouts": [{"payout_id": p["id"], "member_id": p["member_id"], "member_name": (member_names or {}).get(p["member_id"]),
                     **{k: live[p["id"]][k] for k in PAYOUT_FIELDS}, "status": live[p["id"]]["status"]} for p in d["payouts"]],
        "ledger": {k: ledger.get(k) for k in ("ok", "first_broken_seq", "entries_checked", "last_valid_hash", "reason")},
        "calls": calls,
    }


def validate_backend_report(s: dict) -> None:
    errors = []
    pools, unalloc, payouts = s["stage_pools"], s["unallocated_stage_pools"], s["payouts"]
    for label, vals in (("stage_pools", pools.values()), ("unallocated", unalloc.values())):
        if not all(_is_int(v) and v >= 0 for v in vals):
            errors.append(f"{label} must be whole-rupee integers")
    for p in payouts:
        if not all(_is_int(p[k]) for k in PAYOUT_FIELDS):
            errors.append(f"payout {p['payout_id']}: money must be integers")
        elif p["gross"] - p["retention"] - p["liability"] != p["net"]:
            errors.append(f"payout {p['payout_id']}: net != gross - retention - liability")
        if p["status"] not in _STATUSES:
            errors.append(f"payout {p['payout_id']}: unknown status {p['status']!r}")
    if sum(p["gross"] for p in payouts) + sum(unalloc.values()) != sum(pools.values()):
        errors.append("sum of payout gross + unallocated pools != sum of stage pools")
    st = s["surplus_total"]
    if st is not None:
        if not _is_int(st):
            errors.append("surplus_total must be an integer")
        elif sum(p["surplus_share"] for p in payouts) != max(0, st):
            errors.append("sum of surplus shares != surplus_total")
    sup = s["supplied_by_leader"]
    if st is not None and _is_int(sup.get("revenue_received")) and _is_int(sup.get("materials_actual")):
        if sup["revenue_received"] - sup["materials_actual"] - sum(pools.values()) - st < 0:
            errors.append("surplus_total is larger than revenue - materials - wages, so overhead would be negative")
    if errors:
        raise ReportMismatch("Report does not reconcile: " + "; ".join(errors))


def implied_overhead(s: dict):
    """Overhead is not returned by the backend. When revenue, materials and the backend's surplus_total are all known, overhead is whatever is left.
    Shown as 'implied', never as a backend figure."""
    sup, st = s["supplied_by_leader"], s["surplus_total"]
    if st is None or not (_is_int(sup.get("revenue_received")) and _is_int(sup.get("materials_actual"))):
        return None
    return sup["revenue_received"] - sup["materials_actual"] - sum(s["stage_pools"].values()) - st


def not_available(s: dict) -> list[tuple[str, str]]:
    out = [("Approved hours per member", "no backend route returns attendance hours (only member voice sentences)"),
           ("Which stage each payout belongs to", "payout lines carry no stage"),
           ("Overrides and votes", "no backend route lists votes"),
           ("Disputes other than paused payout lines", "no backend route lists disputes (Today queue shows open ones, capped at 5)")]
    sup = s["supplied_by_leader"]
    if sup.get("revenue_received") is None:
        out.append(("Income received", "not stored by the backend; it is an input to the draft call and was not supplied here"))
    if sup.get("materials_actual") is None:
        out.append(("Actual materials cost", "not stored by the backend; not supplied here (planned costing is shown instead)"))
    if s["surplus_total"] is None:
        out.append(("Surplus and surplus shares", "the draft response had no surplus_total (needs revenue_received; a repeat draft call does not return it)"))
    if not s["calls"]["available"]:
        out.append(("Call log", s["calls"]["reason"]))
    return out


def summary_rows(s: dict) -> list[tuple[str, object]]:
    sup, plan, pools = s["supplied_by_leader"], s["planned_costing"], s["stage_pools"]
    ov = implied_overhead(s)
    rows = [("Income received (supplied by leader)", sup["revenue_received"] if sup["revenue_received"] is not None else NA),
            ("Materials, actual (supplied by leader)", sup["materials_actual"] if sup["materials_actual"] is not None else NA)]
    rows += [(f"Stage wage pool: {k}", v) for k, v in pools.items()]
    rows += [("Wages (sum of stage pools)", sum(pools.values())),
             ("Stage pools not allocated to anyone (no approved hours)", sum(s["unallocated_stage_pools"].values())),
             ("Overhead (implied by backend surplus)", ov if ov is not None else NA),
             ("Retention held", sum(p["retention"] for p in s["payouts"])), ("Liability", sum(p["liability"] for p in s["payouts"])),
             ("Surplus (backend)", s["surplus_total"] if s["surplus_total"] is not None else NA),
             ("Surplus shares paid out", sum(p["surplus_share"] for p in s["payouts"])),
             ("Planned materials (quote-time costing)", plan.get("materials_total")), ("Planned wages (quote-time costing)", plan.get("wages_total")),
             ("Planned overhead (quote-time costing)", plan.get("overhead_total"))]
    return rows


def _held(s):
    return [p for p in s["payouts"] if p["status"] == "paused_dispute"]


def build_backend_xlsx(s: dict, path) -> Path:
    validate_backend_report(s)
    meta = s["meta"]; wb = Workbook(); hf, hfont = PatternFill("solid", fgColor=INDIGO_HEX), Font(bold=True, color="FFFFFF")

    def sheet(title, head, rows, widths):
        ws = wb.create_sheet(title); ws.append(head)
        for c in ws[1]:
            c.fill, c.font = hf, hfont
        for r in rows:
            ws.append(list(r))
        for col, w in zip("ABCDEFGHIJ", widths):
            ws.column_dimensions[col].width = w
        return ws

    ws = wb.active; ws.title = "Summary"
    ws["A1"] = f"Sakhi Sutra settlement report: {meta['order_id']} ({meta['wage_run']})"; ws["A1"].font = Font(bold=True, size=14)
    ws["A2"] = f"{meta['item']} for {meta['buyer']}. Source: backend, generated {meta['generated_at']}"
    ws["A3"] = "Figures come from the backend settlement draft, cross-checked with each member's statement. Gaps are listed in 'Not available'."
    ws.append([]); ws.append(["Item", "Amount (Rs)"])
    for c in ws[5]:
        c.fill, c.font = hf, hfont
    for label, v in summary_rows(s):
        ws.append([label, v])
        if _is_int(v):
            ws.cell(row=ws.max_row, column=2).number_format = "#,##0"
    ws.column_dimensions["A"].width = 58; ws.column_dimensions["B"].width = 18
    sheet("Payouts", ["Member id", "Name", "Gross", "Retention", "Liability", "Net", "Surplus share", "Status", "Payout id"],
          [[p["member_id"], p["member_name"] or "", p["gross"], p["retention"], p["liability"], p["net"], p["surplus_share"], p["status"], p["payout_id"]] for p in s["payouts"]],
          (11, 14, 10, 11, 10, 10, 14, 16, 40))
    sheet("Disputes", ["Member id", "Payout id", "Status", "Net held (Rs)"], [[p["member_id"], p["payout_id"], "line paused by a dispute", p["net"]] for p in _held(s)] or [["none", "", "", ""]], (11, 40, 28, 14))
    sheet("Not available", ["Item", "Why"], not_available(s), (48, 100))
    lg = s["ledger"]
    sheet("Ledger", ["Check", "Result"], [("Ledger verified OK", "yes" if lg["ok"] else "NO: broken at sequence " + str(lg["first_broken_seq"])), ("Entries checked", lg["entries_checked"]),
          ("Last valid hash", lg["last_valid_hash"]), ("Verification address", meta["verify_url"]), ("Checked at", meta["generated_at"])], (28, 100))
    if s["calls"]["available"]:
        sheet("Calls", ["Member", "Time", "Language", "Steps", "Transcript ref", "Outcome"], [[r["member_id"], r["ts"], r["language"], ", ".join(r["steps_taken"]), r["transcript_ref"] or "", r["outcome"]] for r in s["calls"]["rows"]], (10, 24, 10, 50, 24, 20))
    for sh in wb.worksheets:
        for row in sh.iter_rows():
            for c in row:
                c.alignment = Alignment(vertical="top", wrap_text=True)
    path = Path(path); path.parent.mkdir(parents=True, exist_ok=True); wb.save(path)
    return path


def build_backend_pdf(s: dict, path) -> Path:
    validate_backend_report(s)
    meta, styles = s["meta"], getSampleStyleSheet()
    for n in ("Heading2", "Heading3"):
        styles[n].keepWithNext = 1
    path = Path(path); path.parent.mkdir(parents=True, exist_ok=True)
    doc = SimpleDocTemplate(str(path), pagesize=A4, leftMargin=15 * mm, rightMargin=15 * mm, topMargin=15 * mm, bottomMargin=15 * mm, title=f"Settlement report {meta['order_id']}")
    fmt = lambda v: f"Rs {v:,}" if _is_int(v) else str(v)
    story = [Paragraph(f"Sakhi Sutra settlement report: {meta['order_id']} ({meta['wage_run']})", styles["Title"]),
             Paragraph(f"{meta['item']} for {meta['buyer']}. Source: backend, generated {meta['generated_at']}", styles["Normal"]), Spacer(1, 4 * mm),
             Paragraph("Summary", styles["Heading2"]), _table([["Item", "Amount"]] + [[a, fmt(b)] for a, b in summary_rows(s)], [120 * mm, 40 * mm]), Spacer(1, 5 * mm),
             Paragraph("Payouts", styles["Heading2"]),
             _table([["Member", "Gross", "Retention", "Liability", "Net", "Surplus share", "Status"]] +
                    [[(p["member_name"] or p["member_id"]), fmt(p["gross"]), fmt(p["retention"]), fmt(p["liability"]), fmt(p["net"]), fmt(p["surplus_share"]), p["status"]] for p in s["payouts"]],
                    [26 * mm, 24 * mm, 24 * mm, 20 * mm, 24 * mm, 26 * mm, 34 * mm]), Spacer(1, 5 * mm),
             Paragraph("Disputes (payout lines paused)", styles["Heading2"]),
             _table([["Member", "Net held", "Payout id"]] + ([[p["member_id"], fmt(p["net"]), p["payout_id"]] for p in _held(s)] or [["none", "", ""]]), [26 * mm, 30 * mm, 100 * mm]), Spacer(1, 5 * mm),
             Paragraph("Not available from the backend", styles["Heading2"]),
             _table([["Item", "Why"]] + [[Paragraph(a, styles["BodyText"]), Paragraph(b, styles["BodyText"])] for a, b in not_available(s)], [55 * mm, 105 * mm]), Spacer(1, 5 * mm)]
    lg = s["ledger"]
    story += [Paragraph("Ledger verification", styles["Heading2"]),
              Paragraph(("Verified OK" if lg["ok"] else f"FAILED at sequence {lg['first_broken_seq']}") + f": {lg['entries_checked']} entries checked at {meta['generated_at']}.", styles["Normal"])]
    qr = QrCodeWidget(meta["verify_url"]); x0, y0, x1, y1 = qr.getBounds(); size = 32 * mm
    drawing = Drawing(size, size, transform=[size / (x1 - x0), 0, 0, size / (y1 - y0), 0, 0]); drawing.add(qr)
    story += [Spacer(1, 3 * mm), drawing, Paragraph(meta["verify_url"], styles["Code"]),
              Paragraph("Note: this address needs the service API key and a leader session; a plain phone scan will be refused until Person 3's ledger page exists.", styles["Normal"])]
    doc.build(story)
    return path
