from __future__ import annotations

import json
import re
from typing import Any


class LLMResponseParserError(Exception):
    """Base exception for LLM response parsing errors."""


class LLMResponseEmptyError(LLMResponseParserError):
    """Raised when the LLM response is empty."""


class LLMResponseJSONError(LLMResponseParserError):
    """Raised when no valid JSON can be extracted from the LLM response."""


class LLMResponseValidationError(LLMResponseParserError):
    """Raised when parsed JSON does not match the expected structure."""


def _normalize_response_text(text: str) -> str:
    """
    Normalize raw LLM response text.
    """
    return (text or "").strip()


def _strip_markdown_fences(text: str) -> str:
    """
    Remove optional markdown code fences around JSON content.
    """
    stripped = text.strip()

    fenced_pattern = re.compile(
        r"^```(?:json)?\s*(?P<content>[\s\S]*?)\s*```$",
        flags=re.IGNORECASE,
    )

    match = fenced_pattern.match(stripped)
    if match:
        return match.group("content").strip()

    return stripped


def _extract_first_json_object(text: str) -> str:
    """
    Extract the first top-level JSON object from a string.

    This is useful when the model returns extra commentary before or after JSON.
    """
    start_index = text.find("{")
    if start_index == -1:
        raise LLMResponseJSONError("No JSON object found in LLM response")

    depth = 0
    in_string = False
    escape = False

    for index in range(start_index, len(text)):
        char = text[index]

        if in_string:
            if escape:
                escape = False
            elif char == "\\":
                escape = True
            elif char == '"':
                in_string = False
            continue

        if char == '"':
            in_string = True
            continue

        if char == "{":
            depth += 1
        elif char == "}":
            depth -= 1
            if depth == 0:
                return text[start_index:index + 1]

    raise LLMResponseJSONError("Incomplete JSON object in LLM response")


def _load_json(text: str) -> dict[str, Any]:
    """
    Parse a JSON object string into a Python dictionary.
    """
    try:
        data = json.loads(text)
    except json.JSONDecodeError as exc:
        raise LLMResponseJSONError(f"Invalid JSON returned by LLM: {exc}") from exc

    if not isinstance(data, dict):
        raise LLMResponseValidationError("Expected top-level JSON object")

    return data


def parse_llm_json_response(response_text: str) -> dict[str, Any]:
    """
    Parse a raw LLM response into a JSON dictionary.

    Steps:
    1. normalize response text
    2. remove markdown fences if present
    3. extract first JSON object
    4. parse JSON
    """
    normalized_text = _normalize_response_text(response_text)

    if not normalized_text:
        raise LLMResponseEmptyError("LLM response is empty")

    cleaned_text = _strip_markdown_fences(normalized_text)
    json_text = _extract_first_json_object(cleaned_text)

    return _load_json(json_text)


def _validate_required_keys(
    payload: dict[str, Any],
    required_keys: set[str],
) -> None:
    """
    Validate that all required keys exist in the payload.
    """
    missing_keys = required_keys - set(payload.keys())
    if missing_keys:
        missing = ", ".join(sorted(missing_keys))
        raise LLMResponseValidationError(
            f"Missing required keys in LLM response: {missing}"
        )


def validate_tender_metadata_payload(payload: dict[str, Any]) -> dict[str, Any]:
    """
    Validate LLM payload for tender metadata extraction.
    Expected shape:
    {
      "code": "...",
      "designation": "..."
    }
    """
    _validate_required_keys(payload, {"code", "designation"})

    if not isinstance(payload["code"], str):
        raise LLMResponseValidationError("'code' must be a string")

    if not isinstance(payload["designation"], str):
        raise LLMResponseValidationError("'designation' must be a string")

    return payload


def validate_requirements_payload(payload: dict[str, Any]) -> dict[str, Any]:
    """
    Validate LLM payload for requirements extraction.
    Expected shape:
    {
      "requirements": [
        {
          "name": "...",
          "operator": "...",
          "value": "...",
          "source_type": "...",
          "source_ref": "..."
        }
      ]
    }
    """
    _validate_required_keys(payload, {"requirements"})

    requirements = payload["requirements"]
    if not isinstance(requirements, list):
        raise LLMResponseValidationError("'requirements' must be a list")

    for index, item in enumerate(requirements):
        if not isinstance(item, dict):
            raise LLMResponseValidationError(
                f"'requirements[{index}]' must be an object"
            )

        required_item_keys = {"name", "operator", "value", "source_type", "source_ref"}
        missing_keys = required_item_keys - set(item.keys())
        if missing_keys:
            missing = ", ".join(sorted(missing_keys))
            raise LLMResponseValidationError(
                f"'requirements[{index}]' missing keys: {missing}"
            )

        if not isinstance(item["name"], str):
            raise LLMResponseValidationError(
                f"'requirements[{index}].name' must be a string"
            )

        if not isinstance(item["operator"], str):
            raise LLMResponseValidationError(
                f"'requirements[{index}].operator' must be a string"
            )

        if not isinstance(item["value"], str):
            raise LLMResponseValidationError(
                f"'requirements[{index}].value' must be a string"
            )

        if not isinstance(item["source_type"], str):
            raise LLMResponseValidationError(
                f"'requirements[{index}].source_type' must be a string"
            )

        if not isinstance(item["source_ref"], str):
            raise LLMResponseValidationError(
                f"'requirements[{index}].source_ref' must be a string"
            )

    return payload


def validate_merge_payload(payload: dict[str, Any]) -> dict[str, Any]:
    """
    Validate LLM payload for merged requirements.
    Uses the same structure as requirement extraction.
    """
    return validate_requirements_payload(payload)