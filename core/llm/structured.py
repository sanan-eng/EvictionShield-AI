"""Project Pydantic schemas onto a conservative strict-output subset."""

from copy import deepcopy
from typing import Any


def strict_schema(schema: dict[str, Any]) -> dict[str, Any] | None:
    """Make fields required, retaining nullability and validation in Pydantic.

    Open-ended dictionary schemas cannot use the strict closed-object contract.
    NoticeFacts confidence is a special known set of field names; close only
    that map. Other open-ended objects use JSON object mode, never a false
    claim of strict enforcement. No input model is modified.
    """
    data = deepcopy(schema)
    props = data.get("properties")
    if data.get("title") == "NoticeFacts" and isinstance(props, dict):
        original = props.get("confidence")
        if isinstance(original, dict) and isinstance(original.get("additionalProperties"), dict):
            props["confidence"] = {
                "type": "object",
                "properties": {name: {"type": "number"} for name in props if name != "confidence"},
                "additionalProperties": False,
            }

    def normalize(value: Any) -> None:
        if isinstance(value, dict):
            # These constraints stay in the original Pydantic schema, not the
            # reduced provider schema. Avoid provider-specific regex/format issues.
            for name in ("default", "title", "format", "pattern", "examples"):
                value.pop(name, None)
            if value.get("type") == "object":
                members = value.get("properties")
                if not isinstance(members, dict):
                    raise ValueError("Open-ended object")
                value["required"] = list(members)
                value["additionalProperties"] = False
                for child in members.values():
                    normalize(child)
            if isinstance(value.get("$defs"), dict):
                for child in value["$defs"].values():
                    normalize(child)
            if "items" in value:
                normalize(value["items"])
            for tag in ("anyOf", "oneOf", "allOf"):
                if tag in value:
                    normalize(value[tag])
        elif isinstance(value, list):
            for item in value:
                normalize(item)

    try:
        if data.get("type") != "object":
            return None
        normalize(data)
    except ValueError:
        return None
    return data
