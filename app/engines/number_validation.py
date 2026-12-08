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
_NUMBER_WORDS = {
    "zero": 0, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5,
    "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10,
    "eleven": 11, "twelve": 12, "thirteen": 13, "fourteen": 14,
    "fifteen": 15, "sixteen": 16, "seventeen": 17, "eighteen": 18,
    "nineteen": 19, "twenty": 20, "thirty": 30, "forty": 40,
    "fifty": 50, "sixty": 60, "seventy": 70, "eighty": 80,
    "ninety": 90, "hundred": 100, "thousand": 1000,
}
_NUMBER_WORD_TOKEN = re.compile(
    r"\b(?:zero|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|"
    r"thirteen|fourteen|fifteen|sixteen|seventeen|eighteen|nineteen|twenty|"
    r"thirty|forty|fifty|sixty|seventy|eighty|ninety|hundred|thousand)"
    r"(?:[ -]+(?:zero|one|two|three|four|five|six|seven|eight|nine|ten|eleven|"
    r"twelve|thirteen|fourteen|fifteen|sixteen|seventeen|eighteen|nineteen|"
    r"twenty|thirty|forty|fifty|sixty|seventy|eighty|ninety|hundred|thousand|and))*\b",
    re.IGNORECASE,
)


def _parse_number_words(phrase: str) -> Decimal | None:
    total = 0
    current = 0
    for word in re.split(r"[ -]+", phrase.lower()):
        if word == "and":
            continue
        value = _NUMBER_WORDS[word]
        if value == 100:
            current = max(1, current) * value
        elif value == 1000:
            total += max(1, current) * value
            current = 0
        else:
            current += value
    return Decimal(total + current)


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
        for match in _NUMBER_WORD_TOKEN.finditer(value):
            number = _parse_number_words(match.group(0))
            if number is not None:
                yield number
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
