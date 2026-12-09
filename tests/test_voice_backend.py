import json, sys, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "phone-experience")); sys.path.insert(0, str(ROOT / "integration")); sys.path.insert(0, str(Path(__file__).parent))
import backend_conformance as bc  # noqa: E402
import pin_flow  # noqa: E402
import sakhi_client as sc  # noqa: E402
import voice_backend as vb  # noqa: E402
from fake_backend import FakeBackend, KEY  # noqa: E402

FIX = json.loads((ROOT / "phone-experience" / "backend_sentences_fixture.json").read_text(encoding="utf-8"))["sentences"]


class HoursTests(unittest.TestCase):
    def test_exact_decimal_to_hundredths(self):
        for text, want in [("4.5", 450), ("4", 400), ("0", 0), ("6", 600), ("0.25", 25), ("12.05", 1205), (4, 400), ("24", 2400)]:
            self.assertEqual(vb.hours_to_hundredths(text), want, text)

    def test_floats_negatives_and_junk_refused(self):
        for bad in (4.5, True, "-1", "4.555", "four", "", "4,5", "25", "1e2", None):
            with self.subTest(bad), self.assertRaises(ValueError):
                vb.hours_to_hundredths(bad)

    def test_format_hours_matches_backend_rule(self):
        self.assertEqual([vb.format_hours(h) for h in (450, 400, 25, 1205, 0, 610)], ["4.5", "4", "0.25", "12.05", "0", "6.1"])

    def test_round_trip(self):
        for h in range(0, 2401, 5):
            self.assertEqual(vb.hours_to_hundredths(vb.format_hours(h)), h)

    def test_count_parsing(self):
        self.assertEqual(vb.parse_count("20"), 20)
        for bad in ("", "-3", "2.5", "twenty", "12345"):
            with self.assertRaises(ValueError):
                vb.parse_count(bad)


class ConformanceTests(unittest.TestCase):
    def setUp(self):
        self.res = bc.check_all(FIX)

    def test_sentences_that_match_the_approved_templates(self):
        for topic in ("todays_target", "my_earnings", "payout_status", "dispute_ack", "callback_ack", "errors"):
            self.assertTrue(self.res[topic]["matches"], topic)

    def test_drift_is_reported_for_hours_and_progress(self):
        self.assertFalse(self.res["my_hours"]["matches"])
        self.assertEqual(self.res["my_hours"]["missing_template_sentences"], ["This week you worked {hours} hours."])
        self.assertEqual(self.res["my_hours"]["unexpected_sentences"], ["Your approved hours are 4.5 hours."])
        self.assertFalse(self.res["team_progress"]["matches"])
        self.assertEqual(self.res["team_progress"]["missing_template_sentences"], ["The team is {band_word} on time."])

    def test_raw_status_words_are_flagged(self):
        self.assertTrue(any("raw backend status" in n for n in self.res["payout_status"]["notes"]))
        ok = bc.check_sentence("payout_status", "Your last payout of 100 rupees is approved by the group.")
        self.assertTrue(ok["matches"] and not ok["notes"])

    def test_variables_are_extracted_and_typed(self):
        self.assertEqual(self.res["todays_target"]["variables"], {"stage": "stitching", "target": "25", "carry_over": "0"})
        self.assertFalse(bc.check_sentence("my_earnings", "Your share so far is lots rupees. 5 rupees are waiting for group approval.")["matches"])
        self.assertFalse(bc.check_sentence("todays_target", "Today your weaving team's target is 25 pieces. This includes 0 pieces carried over from yesterday.")["matches"])

    def test_unknown_topic(self):
        self.assertFalse(bc.check_sentence("gossip", "hello")["matches"])


class VoiceCallTests(unittest.TestCase):
    def call(self, be):
        call = vb.VoiceCall(sc.SakhiClient(be.url, KEY))
        call.consent(True)
        return call

    def test_consent_is_required_and_declining_ends_before_pin(self):
        with FakeBackend() as be:
            call = vb.VoiceCall(sc.SakhiClient(be.url, KEY))
            self.assertEqual(call.login("1", "1001").action, "consent_required")
            declined = call.consent(False)
            self.assertTrue(declined.end_call)
            self.assertEqual(declined.status, "consent_declined")
            self.assertFalse([p for m, p, h in be.state.requests if p == "/voice/verify"])

    def test_login_then_read_each_topic_verbatim(self):
        with FakeBackend() as be:
            c = self.call(be)
            self.assertEqual(c.login("2", "1002").action, "verified")
            for topic in vb.TOPICS[:-1]:
                sp = c.read(topic)
                backend_text = sc.SakhiClient(be.url, KEY).voice_message(c.session, "2", topic)["text"]
                self.assertEqual((sp.ok, sp.source, sp.text), (True, "backend", backend_text), topic)   # byte-for-byte what the backend said

    def test_nothing_is_read_before_login(self):
        with FakeBackend() as be:
            c = self.call(be)
            sp = c.read("my_earnings")
            self.assertEqual((sp.ok, sp.status, sp.text), (False, "not_verified", "Please enter your ID and PIN first."))
            self.assertNotIn("rupees", sp.text)
            self.assertFalse([p for m, p, h in be.state.requests if p == "/voice/message"])   # backend was not even asked

    def test_wrong_pin_wording_then_lockout_after_three(self):
        with FakeBackend() as be:
            c = self.call(be)
            a, b, d = (c.login("3", "0000") for _ in range(3))
            self.assertEqual([x.action for x in (a, b, d)], ["retry", "retry", "locked"])
            self.assertEqual((a.say, b.say, d.say), (pin_flow.SAY["wrong_pin_1"], pin_flow.SAY["wrong_pin_2"], pin_flow.SAY["locked"]))
            self.assertTrue(d.end_call)
            self.assertIn("leader will call you", d.say)
            self.assertEqual(c.login("3", "1003").action, "locked")       # even the right PIN is refused afterwards
            self.assertIsNone(c.session)
            self.assertEqual(c.read("my_hours").status, "not_verified")
            self.assertIn("3", be.state.locked)

    def test_spoken_wrong_pin_wording_has_no_digits_from_the_backend(self):
        with FakeBackend() as be:
            step = self.call(be).login("3", "0000")
            self.assertFalse(any(ch.isdigit() for ch in step.say))        # backend says "Attempts remaining: 2"; we never repeat it

    def test_hours_flow_read_back_yes_logs_provisional(self):
        with FakeBackend() as be:
            c = self.call(be); c.login("1", "1001")
            prep = c.prepare_hours("4.5")
            self.assertEqual((prep["ok"], prep["hundredths"]), (True, 450))
            self.assertEqual(prep["say"], "You said 4.5 hours. Is that right? Please say yes or no.")
            self.assertEqual(be.state.hours, {})                           # nothing saved before "yes"
            sp = c.submit_hours("team-stitching", 450, "yes")
            self.assertEqual((sp.ok, sp.status, sp.text), (True, "provisional", "Thank you. Your leader will confirm it."))
            self.assertEqual(list(be.state.hours.values()), [450])
            self.assertIn("log_hours", c.steps)

    def test_hours_no_and_unclear_do_not_save(self):
        with FakeBackend() as be:
            c = self.call(be); c.login("1", "1001")
            self.assertEqual(c.submit_hours("team-stitching", 450, "no").status, "declined")
            self.assertEqual(c.submit_hours("team-stitching", 450, "maybe").status, "unclear")
            self.assertEqual(c.prepare_hours("lots")["ok"], False)
            self.assertEqual(be.state.hours, {})

    def test_hours_already_reported_gets_a_kind_sentence(self):
        with FakeBackend() as be:
            c = self.call(be); c.login("1", "1001")
            c.submit_hours("team-stitching", 450, "yes")
            sp = c.submit_hours("team-stitching", 300, "yes")
            self.assertEqual((sp.ok, sp.status, sp.text), (False, "conflict", vb.LOCAL_SAY["already_saved"]))

    def test_count_only_for_the_team_lead(self):
        with FakeBackend() as be:
            m = self.call(be); m.login("1", "1001")
            sp = m.submit_count("team-stitching", 20, "yes")
            self.assertEqual((sp.ok, sp.text), (False, "Sorry, I could not find that. Your leader will call you."))
            lead = self.call(be); lead.login("2", "1002")
            self.assertEqual(lead.prepare_count("20")["say"], "You said 20 pieces. Is that right? Please say yes or no.")
            self.assertTrue(lead.submit_count("team-stitching", 20, "yes").ok)
            self.assertEqual(be.state.counts, [20])

    def test_dispute_and_callback_speak_the_backend_acknowledgement(self):
        with FakeBackend() as be:
            c = self.call(be); c.login("1", "1001")
            d = c.dispute("hours look wrong")
            self.assertEqual(d.text, "Thank you. I have noted your problem and your leader will contact you.")
            self.assertEqual(c.callback().text, "I will ask your leader to call you back.")
            self.assertEqual(c.steps[-4:], ["dispute", "message:dispute_ack", "callback", "message:callback_ack"])

    def test_expired_or_bad_session_asks_for_login_again(self):
        with FakeBackend() as be:
            c = self.call(be); c.login("1", "1001")
            c.session = sc.VoiceSession("forged.token", "1", "member")
            self.assertEqual(c.read("my_hours").status, "not_verified")
            self.assertIsNone(c.session)

    def test_backend_down_is_a_kind_sentence_not_a_crash(self):
        dead = vb.VoiceCall(sc.SakhiClient("http://127.0.0.1:9", KEY, timeout=1))
        step = dead.consent(True)
        self.assertEqual((step.status, step.end_call), ("consent_unavailable", True))
        self.assertEqual(step.text, "Sorry, I could not find that. Your leader will call you.")

    def test_bad_backend_reply_is_not_spoken(self):
        with FakeBackend() as be:
            c = self.call(be); c.login("1", "1001")
            c.client.voice_message = lambda *a, **k: {"member_id": "1", "topic": "my_hours", "text": "secret", "ready_to_speak": False}
            sp = c.read("my_hours")
            self.assertEqual((sp.ok, sp.status), (False, "bad_backend_reply"))
            self.assertNotIn("secret", sp.text)

    def test_conformance_is_informational_and_never_changes_the_text(self):
        with FakeBackend() as be:
            c = self.call(be); c.login("1", "1001")
            sp = c.read("my_hours")
            self.assertFalse(sp.conformance["matches"])
            self.assertEqual(sp.text, "Your approved hours are 4.5 hours. 0 hours are waiting for your leader to confirm.")


if __name__ == "__main__":
    unittest.main()
