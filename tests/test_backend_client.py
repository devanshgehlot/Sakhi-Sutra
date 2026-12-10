"""Client tests over REAL HTTP against tests/fake_backend.py (a stand-in that mimics the contract as I read it from Person 1's code).
These prove my client sends the right headers/bodies and maps the documented status codes. They do NOT prove the real backend behaves identically."""
import os, sys, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "integration")); sys.path.insert(0, str(Path(__file__).parent))
import sakhi_client as sc  # noqa: E402
from fake_backend import FakeBackend, KEY  # noqa: E402


def hdr(be, path):
    h = next(h for m, p, h in reversed(be.state.requests) if p == path)
    return {k.lower(): v for k, v in h.items()}


class ClientTests(unittest.TestCase):
    def verify(self, client, member_id, pin):
        consent, response = client.voice_consent(True)
        self.assertTrue(response["consent_given"])
        return client.voice_verify(member_id, pin, consent)

    def test_config_needs_a_key_and_reads_only_the_environment(self):
        old = os.environ.pop("SAKHI_API_KEY", None)
        try:
            with self.assertRaises(sc.ConfigError):
                sc.SakhiClient.from_env()
            os.environ["SAKHI_API_KEY"] = "abc"; os.environ["SAKHI_API_BASE"] = "http://example.test/"
            c = sc.SakhiClient.from_env()
            self.assertEqual(c.base_url, "http://example.test")
            self.assertNotIn("abc", repr(c))
        finally:
            os.environ.pop("SAKHI_API_BASE", None)
            os.environ.pop("SAKHI_API_KEY", None)
            if old: os.environ["SAKHI_API_KEY"] = old

    def test_wrong_api_key_is_refused_on_every_route(self):
        with FakeBackend() as be:
            bad = sc.SakhiClient(be.url, "wrong")
            with self.assertRaises(sc.SessionRequired):
                bad.voice_consent(True)
            self.assertTrue(bad.health()["ok"])           # /health needs no key

    def test_verify_sends_api_key_and_returns_session_without_leaking_token(self):
        with FakeBackend() as be:
            c = sc.SakhiClient(be.url, KEY)
            s, resp = self.verify(c, "2", "1002")
            self.assertEqual((s.member_id, s.role), ("2", "team_lead"))
            self.assertEqual(hdr(be, "/voice/verify")["x-api-key"], KEY)
            self.assertNotIn(s.token, repr(s))

    def test_voice_routes_send_session_header_and_need_it(self):
        with FakeBackend() as be:
            c = sc.SakhiClient(be.url, KEY)
            s, _ = self.verify(c, "1", "1001")
            r = c.voice_message(s, "1", "my_hours")
            self.assertEqual(hdr(be, "/voice/message")["x-voice-session"], s.token)
            self.assertTrue(r["ready_to_speak"])
            with self.assertRaises(sc.SessionRequired):
                c.voice_message(sc.VoiceSession("forged.token", "1", "member"), "1", "my_hours")

    def test_three_wrong_pins_lock_with_423_and_right_pin_stays_locked(self):
        with FakeBackend() as be:
            c = sc.SakhiClient(be.url, KEY)
            with self.assertRaises(sc.VerifyFailed) as e1:
                self.verify(c, "3", "0000")
            self.assertEqual(e1.exception.attempts_remaining, 2)
            with self.assertRaises(sc.VerifyFailed) as e2:
                self.verify(c, "3", "0000")
            self.assertEqual(e2.exception.attempts_remaining, 1)
            with self.assertRaises(sc.PinLocked):
                self.verify(c, "3", "0000")
            with self.assertRaises(sc.PinLocked):
                self.verify(c, "3", "1003")            # correct PIN no longer works

    def test_unknown_member_is_a_failed_verify(self):
        with FakeBackend() as be, self.assertRaises(sc.VerifyFailed):
            c = sc.SakhiClient(be.url, KEY)
            self.verify(c, "99", "1099")

    def test_member_cannot_read_or_act_for_someone_else(self):
        with FakeBackend() as be:
            c = sc.SakhiClient(be.url, KEY)
            s, _ = self.verify(c, "1", "1001")
            with self.assertRaises(sc.Forbidden):
                c.voice_message(s, "2", "my_earnings")
            with self.assertRaises(sc.Forbidden):
                c.voice_callback(s, "2")

    def test_log_hours_client_converts_exact_hundredths_to_decimal_api_hours(self):
        with FakeBackend() as be:
            c = sc.SakhiClient(be.url, KEY)
            s, _ = self.verify(c, "1", "1001")
            with self.assertRaises(sc.Conflict):
                c.voice_log_hours(s, "1", "team-stitching", 450, False)
            for bad in (4.5, "450", True, None):
                with self.assertRaises(ValueError):
                    c.voice_log_hours(s, "1", "team-stitching", bad, True)
            r = c.voice_log_hours(s, "1", "team-stitching", 450, True)
            self.assertEqual((r["status"], r["hours"], r["hours_hundredths"], r["leader_confirmation_required"]),
                             ("provisional", 4.5, 450, True))
            with self.assertRaises(sc.Conflict):                      # same day twice
                c.voice_log_hours(s, "1", "team-stitching", 100, True)
            self.assertEqual(be.state.hours[("1", "team-stitching", 6)], 450)

    def test_only_a_team_lead_can_report_a_count(self):
        with FakeBackend() as be:
            c = sc.SakhiClient(be.url, KEY)
            member, _ = self.verify(c, "1", "1001")
            lead, _ = self.verify(c, "2", "1002")
            with self.assertRaises(sc.Forbidden):
                c.voice_report_count(member, "1", "team-stitching", 20, True)
            r = c.voice_report_count(lead, "2", "team-stitching", 20, True)
            self.assertEqual((r["status"], r["qty"]), ("provisional", 20))
            with self.assertRaises(sc.Conflict):
                c.voice_report_count(lead, "2", "team-stitching", 20, False)

    def test_dispute_and_callback_are_recorded(self):
        with FakeBackend() as be:
            c = sc.SakhiClient(be.url, KEY)
            s, _ = self.verify(c, "1", "1001")
            self.assertEqual(c.voice_dispute(s, "1", "hours look wrong")["status"], "open")
            self.assertEqual(c.voice_callback(s, "1")["status"], "callback_requested")
            self.assertEqual((be.state.disputes, be.state.callbacks), ([("1", "hours look wrong")], ["1"]))

    def test_leader_routes_need_the_leader_session_and_wrap_bodies_in_data(self):
        with FakeBackend() as be:
            c = sc.SakhiClient(be.url, KEY)
            leader = c.leader_login()
            body = {"team_id": "team-stitching", "day": 6, "sample_size": 5, "defects": 1, "defect_tag": "uneven_collar", "cause_code": "workmanship", "photo_url": None, "first_article": False}
            r = c.post_quality_check(leader, body)
            self.assertEqual((r["stub"], r["defects"]), (False, 1))
            self.assertEqual(hdr(be, "/api/quality-checks")["x-sakhi-session"], leader)
            self.assertEqual(be.state.quality[0]["decided_by"], "leader")      # server-derived, not sent by us
            member, _ = self.verify(c, "1", "1001")
            with self.assertRaises(sc.SessionRequired):
                c.post_quality_check("", body)
            with self.assertRaises(sc.Unprocessable):
                c.post_quality_check(leader, {**body, "defects": 9})
            with self.assertRaises(sc.Unprocessable):
                c.post_quality_check(leader, {**body, "team_id": "nope"})

    def test_voice_session_cannot_use_leader_routes(self):
        with FakeBackend() as be:
            c = sc.SakhiClient(be.url, KEY)
            s, _ = self.verify(c, "1", "1001")
            with self.assertRaises(sc.Forbidden):
                c.get_calls(s.token)                  # a member token sent as X-Sakhi-Session is not a leader

    def test_calls_and_binary_report_download_and_ledger_verify_work(self):
        with FakeBackend() as be:
            c = sc.SakhiClient(be.url, KEY); leader = c.leader_login()
            self.assertTrue(c.get_calls(leader)["stub"])
            self.assertEqual(c.get_report("order-school-shirts", leader, "pdf"), b"%PDF-fake")
            self.assertEqual(c.get_report("order-school-shirts", leader, "xlsx"), b"PK-fake-xlsx")
            with self.assertRaises(ValueError):
                c.get_report("order-school-shirts", leader, "docx")
            self.assertTrue(c.ledger_verify(leader)["ok"])
            be.state.ledger = {"ok": False, "first_broken_seq": 3, "entries_checked": 2, "last_valid_hash": "h", "reason": "entry hash does not match its contents"}
            self.assertEqual(c.ledger_verify(leader)["first_broken_seq"], 3)

    def test_network_failure_is_its_own_error(self):
        with self.assertRaises(sc.NetworkError):
            sc.SakhiClient("http://127.0.0.1:9", KEY, timeout=1).health()


if __name__ == "__main__":
    unittest.main()
