"""
Prompt assembly for local models.

Hosted models follow a JSON schema natively; small local models do better
when the schema and the rules are also spelled out in the prompt. This
module owns that wording, the repair prompt used after an invalid answer,
and a small validator for AMY's strict JSON schemas.

Agents keep their own task prompts (``agents/<name>/prompts.py``); this file
only wraps them for the model.
"""

import json
from typing import Any

JSON_RULES = (
    "Answer with ONE JSON object only. No markdown, no code fences, no text "
    "before or after it. Use exactly the keys of the schema, fill every key, "
    "use [] for an empty list. Never invent statistics, URLs, dates, quotes or "
    "company names that are not in the material you were given."
)

MAX_SCHEMA_CHARS = 6000


def json_system_prompt(instructions: str, schema: dict[str, Any]) -> str:
    schema_text = json.dumps(schema, ensure_ascii=False, separators=(",", ":"))
    if len(schema_text) > MAX_SCHEMA_CHARS:
        schema_text = schema_text[:MAX_SCHEMA_CHARS]
    return f"{instructions.strip()}\n\n{JSON_RULES}\n\nJSON schema:\n{schema_text}"


def text_system_prompt(instructions: str) -> str:
    return instructions.strip()


def repair_prompt(errors: list[str]) -> str:
    listed = "\n".join(f"- {error}" for error in errors[:12])
    return (
        "Your previous answer did not match the JSON schema:\n"
        f"{listed}\n"
        "Send the corrected, complete JSON object only."
    )


# ---------------------------------------------------------------------------
# Validation for the strict subset of JSON Schema AMY uses
# (object/array/string/number/integer/boolean/null, enum, required,
# additionalProperties: false).
# ---------------------------------------------------------------------------

_TYPES: dict[str, tuple[type, ...]] = {
    "object": (dict,),
    "array": (list,),
    "string": (str,),
    "integer": (int,),
    "number": (int, float),
    "boolean": (bool,),
    "null": (type(None),),
}


def validate(data: Any, schema: dict[str, Any], path: str = "$") -> list[str]:
    errors: list[str] = []
    expected = schema.get("type")
    if expected is not None:
        names = expected if isinstance(expected, list) else [expected]
        ok = False
        for name in names:
            types = _TYPES.get(name, ())
            if isinstance(data, types) and not (
                name in {"integer", "number"} and isinstance(data, bool)
            ):
                ok = True
                break
        if not ok:
            return [f"{path} must be {' or '.join(names)}"]

    if "enum" in schema and data not in schema["enum"]:
        errors.append(f"{path} must be one of {schema['enum']}")

    if isinstance(data, dict):
        properties = schema.get("properties", {})
        for key in schema.get("required", []):
            if key not in data:
                errors.append(f"{path}.{key} is missing")
        if schema.get("additionalProperties") is False:
            for key in data:
                if key not in properties:
                    errors.append(f"{path}.{key} is not allowed")
        for key, sub in properties.items():
            if key in data:
                errors.extend(validate(data[key], sub, f"{path}.{key}"))

    if isinstance(data, list) and "items" in schema:
        for index, item in enumerate(data):
            errors.extend(validate(item, schema["items"], f"{path}[{index}]"))

    return errors


def extract_json(text: str) -> Any:
    """Parse a JSON object, tolerating code fences or chatter around it."""

    text = text.strip()
    if text.startswith("```"):
        text = text.strip("`")
        if text.lower().startswith("json"):
            text = text[4:]
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        start, end = text.find("{"), text.rfind("}")
        if start == -1 or end <= start:
            raise
        return json.loads(text[start : end + 1])
