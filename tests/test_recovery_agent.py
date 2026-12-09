"""Recovery output safety checks; live Lyzr evaluations are tracked separately."""
import unittest

from app.engines.number_validation import validate_agent_numbers
from app.engines.recovery_agent import run_with_one_retry, validate_recovery_output


TOOL_RESULTS = {
    "get_shortfall": {"stage_qty": 200},
    "options": {"lend_helpers": {
        "projected_finish": 194,
        "shortfall": 6,
        "helpers_added": 2,
        "risk_band": "low",
        "who_is_affected": ["5", "6"],
    }},
}


def valid_output():
    return {
        "options": [{
            "type": "lend_helpers",
            "projected_finish": 194,
            "shortfall": 6,
            "risk_band": "low",
            "who_is_affected": ["5", "6"],
            "explanation": "Two helpers reduce the remaining shortfall to 6 pieces.",
        }],
        "recommended": "lend_helpers",
        "buyer_message_draft": None,
    }


class NumberValidationTests(unittest.TestCase):
    def test_supported_digit_and_word_claims_pass(self):
        result = validate_agent_numbers("Two helpers leave 6 pieces.", TOOL_RESULTS)
        self.assertTrue(result["valid"])

    def test_unsupported_digit_and_word_claims_are_reported(self):
        result = validate_agent_numbers("Three helpers leave 9 pieces.", TOOL_RESULTS)
        self.assertFalse(result["valid"])
        self.assertEqual(result["unsupported_numbers"], [3, 9])

    def test_identifiers_are_not_treated_as_numbers(self):
        result = validate_agent_numbers("team-stitching and scenario S1", TOOL_RESULTS)
        self.assertTrue(result["valid"])


class RecoveryOutputTests(unittest.TestCase):
    def test_valid_structured_output_passes(self):
        result = validate_recovery_output(valid_output(), TOOL_RESULTS)
        self.assertTrue(result["valid"], result)

    def test_fabricated_result_is_rejected(self):
        output = valid_output()
        output["options"][0]["projected_finish"] = 999
        result = validate_recovery_output(output, TOOL_RESULTS)
        self.assertFalse(result["valid"])
        self.assertIn(999, result["number_check"]["unsupported_numbers"])

    def test_number_from_another_option_cannot_be_reused(self):
        tools = {"options": {"lend_helpers": {
            "projected_finish": 194, "shortfall": 6, "risk_band": "low",
            "who_is_affected": ["5", "6"]},
            "add_hours": {"projected_finish": 189, "shortfall": 11,
            "risk_band": "medium", "who_is_affected": []}}}
        output = valid_output()
        output["options"][0]["shortfall"] = 11
        result = validate_recovery_output(output, tools)
        self.assertFalse(result["valid"])
        self.assertTrue(any("differs from its tool result" in error
                            for error in result["errors"]))

    def test_rejects_unknown_fields_and_recommendation(self):
        output = valid_output()
        output["execute_now"] = True
        output["recommended"] = "unknown"
        result = validate_recovery_output(output, TOOL_RESULTS)
        self.assertFalse(result["valid"])

    def test_rejects_extension_message_for_another_recommendation(self):
        output = valid_output()
        output["buyer_message_draft"] = "Please allow more time."
        result = validate_recovery_output(output, TOOL_RESULTS)
        self.assertFalse(result["valid"])

    def test_missing_tool_projection_is_rejected_for_human_review(self):
        tools = {"options": {"lend_helpers": {
            "shortfall": 6, "risk_band": "low", "who_is_affected": ["5", "6"]}}}
        result = validate_recovery_output(valid_output(), tools)
        self.assertFalse(result["valid"])
        self.assertTrue(any("projected_finish differs" in error for error in result["errors"]))

    def test_invalid_tool_risk_band_is_rejected(self):
        tools = {"options": {"lend_helpers": {
            "projected_finish": 194, "shortfall": 6, "risk_band": "critical",
            "who_is_affected": ["5", "6"]}}}
        output = valid_output()
        output["options"][0]["risk_band"] = "critical"
        result = validate_recovery_output(output, tools)
        self.assertFalse(result["valid"])
        self.assertTrue(any("risk_band is unsupported" in error for error in result["errors"]))

    def test_spelled_unsupported_number_in_explanation_is_rejected(self):
        output = valid_output()
        output["options"][0]["explanation"] = "Three helpers leave 6 pieces."
        result = validate_recovery_output(output, TOOL_RESULTS)
        self.assertFalse(result["valid"])
        self.assertIn(3, result["number_check"]["unsupported_numbers"])

    def test_first_valid_agent_response_is_accepted_in_one_attempt(self):
        calls = []

        def invoke(errors):
            calls.append(errors)
            return valid_output()

        result = run_with_one_retry(invoke, TOOL_RESULTS)
        self.assertTrue(result["accepted"])
        self.assertEqual(len(result["attempts"]), 1)
        self.assertEqual(calls, [[]])

    def test_retries_once_then_accepts_corrected_output(self):
        calls = []

        def invoke(previous_errors):
            calls.append(previous_errors)
            if len(calls) == 1:
                result = valid_output()
                result["options"][0]["shortfall"] = 9
                return result
            return valid_output()

        result = run_with_one_retry(invoke, TOOL_RESULTS)
        self.assertTrue(result["accepted"])
        self.assertEqual(len(result["attempts"]), 2)
        self.assertTrue(calls[1])

    def test_stops_after_second_invalid_output(self):
        calls = []

        def invoke(previous_errors):
            calls.append(previous_errors)
            result = valid_output()
            result["options"][0]["shortfall"] = 9
            return result

        result = run_with_one_retry(invoke, TOOL_RESULTS)
        self.assertFalse(result["accepted"])
        self.assertEqual(len(result["attempts"]), 2)

    def test_agent_transport_error_is_traced_without_retry(self):
        calls = []

        def invoke(previous_errors):
            calls.append(previous_errors)
            raise TimeoutError("temporary service failure")

        result = run_with_one_retry(invoke, TOOL_RESULTS)
        self.assertFalse(result["accepted"])
        self.assertEqual(len(calls), 1)
        self.assertTrue(result["validator_result"]["invocation_error"])


if __name__ == "__main__":
    unittest.main()
