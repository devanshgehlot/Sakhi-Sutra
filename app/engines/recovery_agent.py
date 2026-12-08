"""Recovery Agent output contract and one-retry validation loop.

The Lyzr client supplies the callable; this module contains no model or API
credentials. Numeric consequences must come from the read-only tool responses.
"""

from collections.abc import Callable
from typing import Any

from app.engines.number_validation import validate_agent_numbers

RECOVERY_OPTIONS = {"lend_helpers", "add_hours", "extend_deadline"}
RISK_BANDS = {"low", "medium", "high"}


def validate_recovery_output(output: Any, tool_results: Any) -> dict:
    """Validate the JSON shape and source of every digit-form numeric claim."""
    errors = []
    if not isinstance(output, dict):
        return {"valid": False, "errors": ["output must be a JSON object"],
                "number_check": validate_agent_numbers(output, tool_results)}
    allowed_top_level = {"options", "recommended", "buyer_message_draft"}
    if set(output) - allowed_top_level:
        errors.append("output contains unsupported top-level fields")

    options = output.get("options")
    if not isinstance(options, list) or not options:
        errors.append("options must be a non-empty list")
        options = []
    seen = set()
    actual_options = tool_results.get("options", {}) if isinstance(tool_results, dict) else {}
    for index, option in enumerate(options):
        if not isinstance(option, dict):
            errors.append(f"options[{index}] must be an object")
            continue
        allowed_option_fields = {"type", "projected_finish", "shortfall", "risk_band",
                                 "who_is_affected", "explanation"}
        if set(option) - allowed_option_fields:
            errors.append(f"options[{index}] contains unsupported fields")
        kind = option.get("type")
        if kind not in RECOVERY_OPTIONS:
            errors.append(f"options[{index}].type is unsupported")
        elif kind in seen:
            errors.append(f"options contains duplicate type {kind}")
        else:
            seen.add(kind)
        for field in ("projected_finish", "shortfall"):
            value = option.get(field)
            if isinstance(value, bool) or not isinstance(value, int) or value < 0:
                errors.append(f"options[{index}].{field} must be a non-negative integer")
        if option.get("risk_band") not in RISK_BANDS:
            errors.append(f"options[{index}].risk_band is unsupported")
        if not isinstance(option.get("who_is_affected"), list):
            errors.append(f"options[{index}].who_is_affected must be a list")
        if not isinstance(option.get("explanation"), str) or not option["explanation"].strip():
            errors.append(f"options[{index}].explanation must be a non-empty sentence")
        actual = actual_options.get(kind) if isinstance(actual_options, dict) else None
        if not isinstance(actual, dict):
            errors.append(f"options[{index}] has no matching successful tool result")
        else:
            for field in ("projected_finish", "shortfall", "risk_band", "who_is_affected"):
                if option.get(field) != actual.get(field):
                    errors.append(f"options[{index}].{field} differs from its tool result")

    recommended = output.get("recommended")
    if not isinstance(recommended, str) or recommended not in seen:
        errors.append("recommended must name one of the returned option types")
    elif options and isinstance(options[0], dict) and options[0].get("type") != recommended:
        errors.append("options must be ranked with the recommended option first")
    draft = output.get("buyer_message_draft")
    if draft is not None and (not isinstance(draft, str) or recommended != "extend_deadline"):
        errors.append("buyer_message_draft is allowed only when extend_deadline is recommended")

    number_check = validate_agent_numbers(output, tool_results)
    if not number_check["valid"]:
        errors.append("output contains numeric claims absent from tool results")
    return {"valid": not errors, "errors": errors, "number_check": number_check}


def run_with_one_retry(invoke: Callable[[list[str]], Any], tool_results: Any) -> dict:
    """Call the agent once, retry one time with validation errors, then stop.

    ``invoke`` receives an empty list initially and the prior validation errors
    on retry. Each attempt is returned so callers can persist full agent traces.
    """
    attempts = []
    previous_errors: list[str] = []
    for _ in range(2):
        try:
            output = invoke(previous_errors)
            validation = validate_recovery_output(output, tool_results)
        except Exception as exc:  # preserve the failed attempt in the trace
            output = None
            validation = {"valid": False, "invocation_error": True,
                          "errors": [f"agent invocation failed: {type(exc).__name__}"]}
        attempts.append({"output": output, "validator_result": validation})
        if validation.get("invocation_error"):
            break
        if validation["valid"]:
            return {"accepted": True, "output": output,
                    "validator_result": validation, "attempts": attempts}
        previous_errors = validation["errors"]
    return {"accepted": False, "output": None,
            "validator_result": attempts[-1]["validator_result"], "attempts": attempts}
