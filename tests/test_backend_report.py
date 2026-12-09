import copy, json, sys, tempfile, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
for sub in ("exports", "integration", "phone-experience"):
    sys.path.insert(0, str(ROOT / sub))
sys.path.insert(0, str(Path(__file__).parent))
import backend_report as br  # noqa: E402
import call_log  # noqa: E402
import sakhi_client as sc  # noqa: E402
from fake_backend import FakeBackend, KEY  # noqa: E402
from openpyxl import load_workbook  # noqa: E402

# TEST FIXTURE shaped like Person 1's settlement/draft response (api.py). Figures follow the PDF v2 golden example; they are NOT backend output.
LINES = [("1", 4000, 200, 830), ("2", 4000, 200, 830), ("3", 3000, 150, 622), ("4", 3000, 150, 622), ("7", 1200, 60, 830), ("8", 1200, 60, 829), ("9", 1560, 78, 622), ("10", 1040, 52, 415)]


def make_draft(status="draft"):
    return {"order_id": "order-school-shirts", "wage_run": "order-school-shirts-week-1", "stage_pools": {"cutting": 2400, "stitching": 14000, "finishing": 2600},
            "unallocated_stage_pools": {}, "surplus_total": 5600, "status": "draft", "stub": False,
            "payouts": [{"id": f"p{m}", "member_id": m, "gross": g, "retention": r, "liability": 0, "net": g - r, "surplus_share": s, "status": status} for m, g, r, s in LINES]}


def load_statements(be, draft):
    for p in draft["payouts"]:
        be.state.payouts[p["member_id"]] = [{"payout_id": p["id"], "wage_run": draft["wage_run"], **{k: p[k] for k in br.PAYOUT_FIELDS}, "status": p["status"]}]


class BackendReportTests(unittest.TestCase):
    def snapshot(self, be, draft=None, **kw):
        draft = draft or make_draft(); load_statements(be, draft)
        c = sc.SakhiClient(be.url, KEY)
        return br.collect_snapshot(c, c.leader_login(), "order-school-shirts", [str(i) for i in range(1, 11)], draft,
                                   revenue_received=kw.get("revenue", 56000), materials_actual=kw.get("materials", 29000), now="2026-01-01T00:00:00+00:00")

    def test_snapshot_reconciles_and_matches_backend_figures(self):
        with FakeBackend() as be:
            s = self.snapshot(be)
            br.validate_backend_report(s)
            self.assertEqual(sum(s["stage_pools"].values()), 19000)
            self.assertEqual(sum(p["retention"] for p in s["payouts"]), 950)
            self.assertEqual(sum(p["surplus_share"] for p in s["payouts"]), s["surplus_total"])
            self.assertEqual(br.implied_overhead(s), 2400)
            self.assertEqual(s["planned_costing"]["overhead_total"], 2400)          # from GET /api/orders costing
            self.assertTrue(s["ledger"]["ok"]); self.assertFalse(s["calls"]["available"])

    def test_snapshot_holds_no_secrets(self):
        with FakeBackend() as be:
            text = json.dumps(self.snapshot(be))
            self.assertNotIn(KEY, text)
            self.assertNotIn("session", text.lower())

    def test_statement_that_disagrees_with_the_draft_is_refused(self):
        with FakeBackend() as be:
            draft = make_draft(); load_statements(be, draft)
            be.state.payouts["1"][0]["net"] += 1
            c = sc.SakhiClient(be.url, KEY)
            with self.assertRaisesRegex(br.ReportMismatch, "net differs"):
                br.collect_snapshot(c, c.leader_login(), "order-school-shirts", ["1", "2"], draft)

    def test_line_not_verifiable_from_listed_members_is_refused(self):
        with FakeBackend() as be:
            draft = make_draft(); load_statements(be, draft)
            c = sc.SakhiClient(be.url, KEY)
            with self.assertRaisesRegex(br.ReportMismatch, "could not be found"):
                br.collect_snapshot(c, c.leader_login(), "order-school-shirts", ["1"], draft)

    def test_status_moving_on_after_the_draft_is_not_a_mismatch(self):
        with FakeBackend() as be:
            draft = make_draft(); load_statements(be, draft)
            for rows in be.state.payouts.values():
                rows[0]["status"] = "approved"
            c = sc.SakhiClient(be.url, KEY)
            s = br.collect_snapshot(c, c.leader_login(), "order-school-shirts", [str(i) for i in range(1, 11)], draft)
            self.assertEqual({p["status"] for p in s["payouts"]}, {"approved"})

    def test_draft_is_never_created_unless_the_caller_opts_in(self):
        with FakeBackend() as be:
            c = sc.SakhiClient(be.url, KEY)
            with self.assertRaises(ValueError):
                br.collect_snapshot(c, c.leader_login(), "order-school-shirts", ["1"])
            self.assertFalse([p for m, p, h in be.state.requests if p.endswith("/settlement/draft")])

    def test_stub_or_incomplete_draft_is_refused(self):
        with FakeBackend() as be:
            c = sc.SakhiClient(be.url, KEY)
            for bad in ({"stub": True, "payouts": [], "stage_pools": {}}, {"stub": False, "payouts": []}):
                with self.assertRaises(br.ReportMismatch):
                    br.collect_snapshot(c, c.leader_login(), "order-school-shirts", ["1"], bad)

    def test_unreconciled_figures_are_refused(self):
        with FakeBackend() as be:
            s = self.snapshot(be)
        mutate = {"pool": lambda x: x["stage_pools"].__setitem__("stitching", 14001), "net": lambda x: x["payouts"][0].__setitem__("net", 1),
                  "surplus": lambda x: x.__setitem__("surplus_total", 5601), "float": lambda x: x["payouts"][0].__setitem__("gross", 4000.0),
                  "status": lambda x: x["payouts"][0].__setitem__("status", "weird")}
        for name, fn in mutate.items():
            bad = copy.deepcopy(s); fn(bad)
            with self.subTest(name), self.assertRaises(br.ReportMismatch):
                br.validate_backend_report(bad)

    def test_unallocated_pool_is_shown_not_hidden(self):
        with FakeBackend() as be:
            draft = make_draft(); draft["stage_pools"]["finishing"] = 2700; draft["unallocated_stage_pools"] = {"finishing": 100}
            s = self.snapshot(be, draft, revenue=56000, materials=29000)
        br.validate_backend_report({**s, "surplus_total": 5600})
        self.assertIn(("Stage pools not allocated to anyone (no approved hours)", 100), br.summary_rows(s))

    def test_missing_inputs_show_not_available_never_invented(self):
        with FakeBackend() as be:
            s = self.snapshot(be, revenue=None, materials=None)
        rows = dict(br.summary_rows(s))
        self.assertEqual((rows["Income received (supplied by leader)"], rows["Materials, actual (supplied by leader)"], rows["Overhead (implied by backend surplus)"]), (br.NA,) * 3)
        names = [n for n, _ in br.not_available(s)]
        for item in ("Approved hours per member", "Income received", "Actual materials cost", "Overrides and votes", "Call log"):
            self.assertIn(item, names)

    def test_disputes_come_only_from_paused_lines(self):
        with FakeBackend() as be:
            draft = make_draft(); draft["payouts"][2]["status"] = "paused_dispute"
            s = self.snapshot(be, draft)
        self.assertEqual([(p["member_id"], p["net"]) for p in br._held(s)], [("3", 2850)])

    def test_excel_and_pdf_are_built_from_backend_figures(self):
        with FakeBackend() as be:
            s = self.snapshot(be); s["payouts"][0]["member_name"] = "Meena"
        tmp = Path(tempfile.mkdtemp())
        wb = load_workbook(br.build_backend_xlsx(s, tmp / "r.xlsx"))
        self.assertEqual(wb.sheetnames, ["Summary", "Payouts", "Disputes", "Not available", "Ledger"])
        summary = {r[0].value: r[1].value for r in wb["Summary"].iter_rows(min_row=6) if r[0].value}
        self.assertEqual(summary["Stage wage pool: stitching"], 14000)
        self.assertEqual(summary["Wages (sum of stage pools)"], 19000)
        self.assertEqual(summary["Retention held"], 950)
        self.assertEqual(summary["Surplus (backend)"], 5600)
        self.assertEqual(summary["Overhead (implied by backend surplus)"], 2400)
        pay = list(wb["Payouts"].iter_rows(min_row=2, values_only=True))
        self.assertEqual((len(pay), sum(r[2] for r in pay), sum(r[6] for r in pay)), (8, 19000, 5600))
        self.assertTrue(any(r[0] == "Ledger verified OK" and r[1] == "yes" for r in wb["Ledger"].iter_rows(values_only=True)))
        self.assertGreater(len((br.build_backend_pdf(s, tmp / "r.pdf")).read_bytes()), 3000)

    def test_failed_ledger_is_reported_in_the_workbook(self):
        with FakeBackend() as be:
            be.state.ledger = {"ok": False, "first_broken_seq": 4, "entries_checked": 3, "last_valid_hash": "h", "reason": "entry hash does not match its contents"}
            s = self.snapshot(be)
        wb = load_workbook(br.build_backend_xlsx(s, Path(tempfile.mkdtemp()) / "r.xlsx"))
        self.assertTrue(any("NO: broken at sequence 4" in str(r[1]) for r in wb["Ledger"].iter_rows(values_only=True)))


class CallLogReaderTests(unittest.TestCase):
    def test_stub_is_reported_as_unavailable_not_as_zero_calls(self):
        r = call_log.normalize_backend_rows({"stub": True, "operation": "calls", "calls": []})
        self.assertEqual((r["available"], r["rows"]), (False, []))
        self.assertIn("stub", r["reason"])

    def test_real_rows_in_the_model_shape(self):   # synthetic rows: the backend returns none today
        raw = {"stub": False, "calls": [{"id": "c1", "member_id": "1", "ts": "2026-01-01T00:00:00", "language": "en", "steps_taken": ["verify"], "transcript_ref": None, "outcome": "verified"}]}
        r = call_log.normalize_backend_rows(raw)
        self.assertEqual((r["available"], r["rows"][0]["outcome"]), (True, "verified"))
        with self.assertRaises(ValueError):
            call_log.normalize_backend_rows({"calls": [{"member_id": "1"}]})

    def test_backend_step_vocabulary_is_known(self):
        self.assertEqual(call_log.unknown_steps(["verify", "message:my_hours", "log_hours", "report_count", "dispute", "callback", "bogus"]), ["bogus"])


if __name__ == "__main__":
    unittest.main()
