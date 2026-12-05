"""Check that numeric claims in agent output came from tool results.

This is a guardrail for generated Recovery Agent JSON, not a calculator. The
agent integration should validate the parsed output against the exact tool
responses it received and retry once when validation fails.
"""

from decimal import Decimal, InvalidOperation
import re
from typing import Any


_NUMBER_TOKEN = re.compile(
    r"(?<![\w.-])-?(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?%?(?![\w.-])"
)


def _numeric_values(value: Any):
    if isinstance(value, bool) or value is None:
        return
    if isinstance(value, int):
        yield Decimal(value)
        return
    if isinstance(value, float):
        # JSON numbers are converted through their decimal spelling so the
        # comparison does not depend on binary floating-point representation.
        yield Decimal(str(value))
        return
    if isinstance(value, str):
        for match in _NUMBER_TOKEN.finditer(value):
            token = match.group(0).removesuffix("%").replace(",", "")
            try:
                yield Decimal(token)
            except InvalidOperation:
                continue
        return
    if isinstance(value, dict):
        for child in value.values():
            yield from _numeric_values(child)
        return
    if isinstance(value, (list, tuple)):
        for child in value:
            yield from _numeric_values(child)


def validate_agent_numbers(agent_output: Any, tool_results: Any) -> dict:
    """Return whether every numeric value in output occurs in tool results.

    Strings are scanned for digit-form numbers too, so an unsupported number
    embedded in an explanation is rejected. Booleans and identifier fragments
    such as ``team-stitching`` are not treated as numbers.
    """

    allowed = set(_numeric_values(tool_results))
    unsupported = sorted(set(_numeric_values(agent_output)) - allowed)
    return {
        "valid": not unsupported,
        "unsupported_numbers": [int(number) if number == number.to_integral_value()
                                else float(number) for number in unsupported],
    }
