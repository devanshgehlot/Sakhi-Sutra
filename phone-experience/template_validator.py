"""Validate the JSON-compatible YAML voice template file."""
from __future__ import annotations

import renderer


def validate() -> list[str]:
    data = renderer.load_templates()
    errors = []
    for topic, spec in data["topics"].items():
        templates = spec.get("templates", {})
        if not templates.get("en"):
            errors.append(f"{topic}: missing English template")
        variables = set(spec.get("variables", {}))
        import re
        placeholders = set(re.findall(r"\{(\w+)\}", templates.get("en", "")))
        if placeholders != variables:
            errors.append(f"{topic}: placeholders do not match variables")
    if not data.get("fallbacks", {}).get("not_verified", {}).get("en"):
        errors.append("missing English not_verified fallback")
    return errors


if __name__ == "__main__":
    problems = validate()
    if problems:
        raise SystemExit("\n".join(problems))
    print("Voice templates: OK")
