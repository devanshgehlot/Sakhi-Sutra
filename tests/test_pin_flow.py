import json, sys, unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "phone-experience"))
import pin_flow as p  # noqa: E402
from call_log import build_call_log, unknown_steps  # noqa: E402

CREDS = json.loads((ROOT / "phone-experience" / "mock_seed_credentials.json").read_text(encoding="utf-8"))["members"]


def fake_verify(calls):
    """MOCK stand-in for Person 1's /voice/verify, using mock test credentials only."""
    def verify(member_id, pin):
        calls.append((member_id, pin))
        ok = any(c["member_id"] == member_id and c["pin"] == pin for c in CREDS.values())
        return {"verified": ok, "session_token": "mock-token" if ok else None}
    return verify


class SpokenDigitTests(unittest.TestCase):
    def test_digit_words_and_numerals(self):
        for text, want in [("one two three four", "1234"), ("1 2 3 4", "1234"), ("my pin is five six seven eight", "5678"),
                           ("zero oh nine", "009"), ("1234", "1234"), ("One, Two, Three", "123")]:
            self.assertEqual(p.parse_spoken_digits(text)["digits"], want, text)

    def test_unclear_and_empty(self):
        self.assertEqual(p.parse_spoken_digits("")["status"], "empty")
        self.assertEqual(p.parse_spoken_digits("   ")["status"], "empty")
        self.assertEqual(p.parse_spoken_digits("one banana three four")["status"], "unclear")
        self.assertEqual(p.parse_spoken_digits("the pin")["status"], "unclear")

    def test_length_check(self):
        self.assertEqual(p.parse_spoken_digits("one two three", expected_length=4)["status"], "unclear")
        self.assertEqual(p.parse_spoken_digits("one two three four five", expected_length=4)["status"], "unclear")
        self.assertEqual(p.parse_spoken_digits("one two three four", expected_length=4)["status"], "ok")

    def test_read_back(self):
        self.assertEqual(p.read_back("1002"), "I heard 1, 0, 0, 2. Is that right? Please say yes or no.")
        masked = p.read_back("1234", kind="pin", mask=True)
        self.assertNotIn("1", masked.replace("I heard 4 numbers", ""))   # no PIN digit spoken
        self.assertIn("4 numbers", masked)

    def test_yes_no(self):
        self.assertEqual([p.interpret_yes_no(t) for t in ("yes", "Yes, that is right", "no", "no that is wrong", "maybe", "yes no", "")],
                         ["yes", "yes", "no", "no", "unclear", "unclear", "unclear"])


class PinSessionTests(unittest.TestCase):
    def setUp(self):
        self.calls = []
        self.good = CREDS["meena"]

    def session(self, **kw):
        return p.PinSession(verify=fake_verify(self.calls), **kw)

    def test_correct_pin_verifies(self):
        s = self.session()
        step = s.submit(self.good["member_id"], self.good["pin"])
        self.assertEqual((step.action, step.end_call, step.session_token), ("verified", False, "mock-token"))
        self.assertEqual(s.steps, ["pin_verified"])

    def test_three_wrong_pins_lock_with_kind_message_and_end_call(self):
        s = self.session()
        a = s.submit(self.good["member_id"], "0000")
        b = s.submit(self.good["member_id"], "0001")
        c = s.submit(self.good["member_id"], "0002")
        self.assertEqual([a.say, b.say], [p.SAY["wrong_pin_1"], p.SAY["wrong_pin_2"]])
        self.assertEqual((a.action, b.action, c.action), ("retry", "retry", "locked"))
        self.assertTrue(c.end_call)
        self.assertIn("leader will call you", c.say)
        self.assertTrue(s.locked)

    def test_no_more_verification_calls_after_lock_even_with_right_pin(self):
        s = self.session()
        for pin in ("0000", "0001", "0002"):
            s.submit(self.good["member_id"], pin)
        n = len(self.calls)
        step = s.submit(self.good["member_id"], self.good["pin"])
        self.assertEqual((step.action, len(self.calls)), ("locked", n))

    def test_server_side_lock_wins(self):
        s = p.PinSession(verify=lambda m, pin: {"verified": False, "locked": True})
        self.assertEqual(s.submit("1001", "1111").action, "locked")

    def test_right_pin_on_third_try_still_works(self):
        s = self.session()
        s.submit(self.good["member_id"], "0000"); s.submit(self.good["member_id"], "0001")
        self.assertEqual(s.submit(self.good["member_id"], self.good["pin"]).action, "verified")

    def test_silence_then_end(self):
        s = self.session()
        first, second = s.on_silence(), s.on_silence()
        self.assertEqual((first.action, first.end_call, first.say), ("retry", False, p.SAY["silence_1"]))
        self.assertEqual((second.action, second.end_call), ("callback_and_end", True))
        self.assertEqual(s.attempts, 0)       # silence is not a wrong PIN

    def test_unclear_digits_wording_depends_on_mode_and_ends_after_three(self):
        k, sp = self.session(keypad=True), self.session(keypad=False)
        self.assertEqual(k.on_unclear().say, p.SAY["unclear_keypad"])
        self.assertEqual(sp.on_unclear().say, p.SAY["unclear_spoken"])
        k.on_unclear()
        end = k.on_unclear()
        self.assertEqual((end.action, end.end_call), ("callback_and_end", True))
        self.assertEqual(k.attempts, 0)       # unclear is not a wrong PIN

    def test_malformed_pin_is_unclear_and_not_sent_to_verify(self):
        s = self.session()
        for bad in ("12", "12345", "abcd", "", None):
            self.assertEqual(s.submit(self.good["member_id"], bad).action, "retry")
        self.assertEqual(self.calls, [])

    def test_steps_feed_call_log(self):
        s = self.session()
        s.submit(self.good["member_id"], "0000"); s.submit(self.good["member_id"], self.good["pin"])
        self.assertEqual(s.steps, ["pin_wrong", "pin_verified"])
        self.assertEqual(unknown_steps(s.steps), [])

    def test_all_spoken_text_has_no_digits(self):
        for key, text in p.SAY.items():
            self.assertFalse(any(ch.isdigit() for ch in text), key)

    def test_mock_credentials_are_labelled_mock_and_distinct(self):
        raw = json.loads((ROOT / "phone-experience" / "mock_seed_credentials.json").read_text(encoding="utf-8"))
        self.assertIn("DEMO", raw["_label"])
        self.assertEqual({c["member_id"] for c in CREDS.values()}, {str(i) for i in range(1, 11)})
        self.assertTrue(all(c["pin"] == f"{1000 + int(c['member_id']):04d}" for c in CREDS.values()))   # Person 1's seed rule
        self.assertEqual(len({c["member_id"] for c in CREDS.values()}), 10)
        self.assertEqual(len({c["pin"] for c in CREDS.values()}), 10)


class CallLogBackendTests(unittest.TestCase):
    def test_stub_calls_endpoint_is_reported_as_unavailable_not_empty_success(self):
        from call_log import normalize_backend_rows
        r = normalize_backend_rows({"stub": True, "operation": "calls", "calls": []})
        self.assertFalse(r["available"])
        self.assertIn("stub", r["reason"])

    def test_real_rows_are_normalised_and_bad_rows_rejected(self):
        from call_log import normalize_backend_rows
        row = {"id": "c1", "member_id": "1", "ts": "2026-01-01T00:00:00", "language": "en", "steps_taken": ["verify"], "transcript_ref": None, "outcome": "verified"}
        self.assertEqual(normalize_backend_rows({"stub": False, "calls": [row]})["rows"][0]["steps_taken"], ["verify"])
        with self.assertRaises(ValueError):
            normalize_backend_rows({"calls": [{"member_id": "1"}]})

    def test_backend_step_names_are_known(self):
        self.assertEqual(unknown_steps(["verify", "message:my_hours", "log_hours", "report_count", "dispute", "callback"]), [])
        self.assertEqual(unknown_steps(["made_up"]), ["made_up"])


class CallLogTests(unittest.TestCase):
    def test_builds_contract_shape(self):
        rec = build_call_log("1", "en", ["greeting", "consent_line_played", "recording_declined", "pin_verified", "goodbye"], "transcript-ref-abc", "completed", ts="2026-01-01T00:00:00+00:00")
        self.assertEqual(sorted(rec), ["language", "member_id", "outcome", "steps_taken", "transcript_ref", "ts"])
        self.assertIn("recording_declined", rec["steps_taken"])

    def test_refuses_pin_like_or_aadhaar_like_numbers(self):
        for bad in ("pin 1234", "id_1002", "aadhaar 123456789012"):
            with self.subTest(bad), self.assertRaises(ValueError):
                build_call_log("1", "en", [bad], None, "completed")

    def test_required_fields(self):
        for args in [("", "en", ["greeting"], None, "x"), ("1", "", ["greeting"], None, "x"), ("1", "en", [], None, "x"), ("1", "en", ["greeting"], None, "")]:
            with self.subTest(args), self.assertRaises(ValueError):
                build_call_log(*args)


if __name__ == "__main__":
    unittest.main()
