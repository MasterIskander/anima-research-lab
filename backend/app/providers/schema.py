"""Deterministic JSON Schema subset for MockProvider.

Supported keywords are explicit. Any other keyword is rejected. A generated
value is checked against the same rules before it is returned.
"""

import math
import re
from dataclasses import dataclass

from app.providers.errors import InvalidProviderResponse, UnsupportedCapability


SUPPORTED_SCHEMA_KEYWORDS = frozenset(
    {
        "type",
        "properties",
        "required",
        "enum",
        "const",
        "minimum",
        "maximum",
        "minLength",
        "maxLength",
        "pattern",
        "minItems",
        "maxItems",
        "items",
        "additionalProperties",
    }
)

_SCHEMA_TYPES = frozenset({"object", "array", "string", "integer", "number", "boolean"})


class _PatternError(Exception):
    """The pattern cannot be turned into one deterministic match."""


@dataclass(frozen=True, slots=True)
class _Atom:
    text: str
    minimum: int
    maximum: int | None


def build_structured_object(schema: object, digest: str) -> dict:
    _reject_unknown(schema, depth=0)
    if not isinstance(schema, dict):
        raise InvalidProviderResponse("The structured output schema is not supported")
    value = _generate(schema, digest, "value")
    if not isinstance(value, dict):
        raise InvalidProviderResponse("The structured output schema is not supported")
    if not matches_schema(value, schema):
        raise InvalidProviderResponse("The structured output does not match the schema")
    return value


def matches_schema(value: object, schema: dict) -> bool:
    if "const" in schema and value != schema["const"]:
        return False
    if "enum" in schema and value not in schema["enum"]:
        return False
    schema_type = _declared_type(schema, value)
    if schema_type == "object":
        return isinstance(value, dict) and not isinstance(value, list) and _object_matches(value, schema)
    if schema_type == "array":
        return isinstance(value, list) and _array_matches(value, schema)
    if schema_type == "string":
        return isinstance(value, str) and _string_matches(value, schema)
    if schema_type == "integer":
        return _is_integer(value) and _number_matches(value, schema)
    if schema_type == "number":
        return _is_number(value) and _number_matches(value, schema)
    if schema_type == "boolean":
        return isinstance(value, bool)
    return False


def _reject_unknown(schema: object, *, depth: int) -> None:
    if depth > 8:
        raise UnsupportedCapability("The structured output schema is not supported")
    if not isinstance(schema, dict):
        raise InvalidProviderResponse("The structured output schema is not supported")
    for key in schema:
        if key not in SUPPORTED_SCHEMA_KEYWORDS:
            raise UnsupportedCapability("The structured output schema is not supported")
    properties = schema.get("properties")
    if isinstance(properties, dict):
        for child in properties.values():
            _reject_unknown(child, depth=depth + 1)
    items = schema.get("items")
    if isinstance(items, dict):
        _reject_unknown(items, depth=depth + 1)
    additional = schema.get("additionalProperties")
    if isinstance(additional, dict):
        _reject_unknown(additional, depth=depth + 1)


def _generate(schema: dict, digest: str, label: str) -> object:
    if "const" in schema:
        value = schema["const"]
        if not matches_schema(value, {key: item for key, item in schema.items() if key != "const"} | {"const": value}):
            raise InvalidProviderResponse("The structured output schema constraints conflict")
        return value
    if "enum" in schema:
        values = schema["enum"]
        if not isinstance(values, list) or not values:
            raise InvalidProviderResponse("The structured output schema constraints conflict")
        for candidate in values:
            narrowed = {key: item for key, item in schema.items() if key != "enum"}
            narrowed["const"] = candidate
            if matches_schema(candidate, narrowed):
                return candidate
        raise InvalidProviderResponse("The structured output schema constraints conflict")
    schema_type = schema.get("type")
    if schema_type is None and "properties" in schema:
        schema_type = "object"
    if schema_type not in _SCHEMA_TYPES:
        raise UnsupportedCapability("The structured output schema is not supported")
    if schema_type == "object":
        return _generate_object(schema, digest)
    if schema_type == "array":
        return _generate_array(schema, digest, label)
    if schema_type == "string":
        return _generate_string(schema, digest, label)
    if schema_type == "integer":
        return _generate_integer(schema, digest)
    if schema_type == "number":
        return _generate_number(schema, digest)
    return int(digest[:2], 16) % 2 == 0


def _generate_object(schema: dict, digest: str) -> dict:
    properties = schema.get("properties", {})
    if not isinstance(properties, dict):
        raise InvalidProviderResponse("The structured output schema is not supported")
    required = schema.get("required", [])
    if not isinstance(required, list) or any(not isinstance(name, str) for name in required):
        raise InvalidProviderResponse("The structured output schema is not supported")
    additional = schema.get("additionalProperties", True)
    missing = [name for name in required if name not in properties]
    if missing and additional is False:
        raise InvalidProviderResponse("The structured output schema constraints conflict")
    if missing and not isinstance(additional, dict):
        raise InvalidProviderResponse("The structured output schema constraints conflict")
    built: dict[str, object] = {}
    for name in sorted(properties):
        built[name] = _generate(properties[name], digest, name)
    for name in required:
        if name not in built and isinstance(additional, dict):
            built[name] = _generate(additional, digest, name)
    return built


def _generate_array(schema: dict, digest: str, label: str) -> list:
    minimum = _count(schema.get("minItems"), "minItems")
    maximum = _count(schema.get("maxItems"), "maxItems")
    if minimum is None:
        minimum = 1 if maximum is None or maximum >= 1 else 0
    if maximum is not None and minimum > maximum:
        raise InvalidProviderResponse("The structured output schema constraints conflict")
    count = minimum if maximum is None else min(minimum, maximum)
    if count == 0:
        return []
    items = schema.get("items")
    if not isinstance(items, dict):
        raise UnsupportedCapability("The structured output schema is not supported")
    return [_generate(items, digest, f"{label}-{index}") for index in range(count)]


def _generate_string(schema: dict, digest: str, label: str) -> str:
    minimum = _count(schema.get("minLength"), "minLength") or 0
    maximum = _count(schema.get("maxLength"), "maxLength")
    if maximum is not None and minimum > maximum:
        raise InvalidProviderResponse("The structured output schema constraints conflict")
    pattern = schema.get("pattern")
    if pattern is not None:
        if not isinstance(pattern, str):
            raise InvalidProviderResponse("The structured output schema is not supported")
        return _string_for_pattern(pattern, minimum, maximum)
    value = f"mock:{label}:{digest[:12]}"
    if len(value) < minimum:
        value = value + ("a" * (minimum - len(value)))
    if maximum is not None and len(value) > maximum:
        value = value[:maximum]
    if len(value) < minimum:
        raise InvalidProviderResponse("The structured output schema constraints conflict")
    return value


def _generate_integer(schema: dict, digest: str) -> int:
    low = _integer_floor(schema.get("minimum"))
    high = _integer_ceiling(schema.get("maximum"))
    if low is None and high is None:
        return int(digest[:8], 16) % 1000
    if low is None:
        low = high
    if high is None:
        high = low + 999
    if low > high:
        raise InvalidProviderResponse("The structured output schema constraints conflict")
    return low + (int(digest[:8], 16) % (high - low + 1))


def _generate_number(schema: dict, digest: str) -> float:
    low = schema.get("minimum")
    high = schema.get("maximum")
    if low is None and high is None:
        return (int(digest[:8], 16) % 1000) / 10
    if low is not None and not _is_number(low):
        raise InvalidProviderResponse("The structured output schema is not supported")
    if high is not None and not _is_number(high):
        raise InvalidProviderResponse("The structured output schema is not supported")
    lower = float(low) if low is not None else float(high)
    upper = float(high) if high is not None else lower
    if lower > upper:
        raise InvalidProviderResponse("The structured output schema constraints conflict")
    if lower == upper:
        return lower
    fraction = (int(digest[:8], 16) % 1000) / 999
    return lower + (upper - lower) * fraction


def _string_for_pattern(pattern: str, minimum: int, maximum: int | None) -> str:
    try:
        compiled = re.compile(pattern)
    except re.error as exc:
        raise UnsupportedCapability("The structured output schema is not supported") from exc
    anchored = pattern.startswith("^") and pattern.endswith("$")
    try:
        body = pattern[1:-1] if anchored else pattern
        atoms = _parse_pattern(body)
        value = _emit_pattern(atoms, max(minimum, 0))
    except _PatternError as exc:
        raise UnsupportedCapability("The structured output schema is not supported") from exc
    if anchored:
        if maximum is not None and len(value) > maximum:
            raise InvalidProviderResponse("The structured output schema constraints conflict")
        if len(value) < minimum or compiled.fullmatch(value) is None:
            raise InvalidProviderResponse("The structured output schema constraints conflict")
        return value
    if len(value) < minimum:
        value = value + ("a" * (minimum - len(value)))
    if maximum is not None and len(value) > maximum:
        raise InvalidProviderResponse("The structured output schema constraints conflict")
    if compiled.search(value) is None:
        raise InvalidProviderResponse("The structured output schema constraints conflict")
    return value


def _parse_pattern(pattern: str) -> list[_Atom]:
    atoms: list[_Atom] = []
    index = 0
    while index < len(pattern):
        if pattern[index] == "|":
            raise _PatternError(pattern)
        atom, index = _parse_piece(pattern, index)
        atoms.append(atom)
    return atoms


def _parse_piece(pattern: str, index: int) -> tuple[_Atom, int]:
    if pattern.startswith("(?:", index) or pattern[index] == "(":
        end_token = 3 if pattern.startswith("(?:", index) else 1
        depth = 1
        cursor = index + end_token
        while cursor < len(pattern) and depth:
            if pattern[cursor] == "\\":
                cursor += 2
                continue
            if pattern[cursor] == "(":
                depth += 1
            elif pattern[cursor] == ")":
                depth -= 1
            cursor += 1
        if depth:
            raise _PatternError(pattern)
        inner = _parse_pattern(pattern[index + end_token : cursor - 1])
        text = _emit_pattern(inner, 0)
        index = cursor
    elif pattern[index] == "[":
        close = pattern.find("]", index + 1)
        if close < 0 or pattern[index + 1] == "^":
            raise _PatternError(pattern)
        text = _class_character(pattern[index + 1 : close])
        index = close + 1
    elif pattern[index] == "\\":
        if index + 1 >= len(pattern):
            raise _PatternError(pattern)
        text = _escaped(pattern[index + 1])
        index += 2
    elif pattern[index] == ".":
        text = "a"
        index += 1
    elif pattern[index] in "^$":
        text = ""
        index += 1
    elif pattern[index] in "*+?{|)":
        raise _PatternError(pattern)
    else:
        text = pattern[index]
        index += 1
    minimum, maximum, index = _quantifier(pattern, index)
    return _Atom(text, minimum, maximum), index


def _quantifier(pattern: str, index: int) -> tuple[int, int | None, int]:
    if index >= len(pattern):
        return 1, 1, index
    marker = pattern[index]
    if marker == "?":
        return 0, 1, index + 1
    if marker == "*":
        return 0, None, index + 1
    if marker == "+":
        return 1, None, index + 1
    if marker != "{":
        return 1, 1, index
    close = pattern.find("}", index)
    if close < 0:
        raise _PatternError(pattern)
    body = pattern[index + 1 : close]
    if "," not in body:
        count = int(body)
        return count, count, close + 1
    left, right = body.split(",", 1)
    minimum = int(left) if left else 0
    maximum = int(right) if right else None
    return minimum, maximum, close + 1


def _emit_pattern(atoms: list[_Atom], target: int) -> str:
    counts = [atom.minimum for atom in atoms]
    needed = target
    for index, atom in enumerate(atoms):
        produced = len(atom.text) * counts[index]
        if needed > produced and atom.text and atom.maximum != atom.minimum:
            room = (needed - produced) // len(atom.text)
            if atom.maximum is not None:
                room = min(room, atom.maximum - atom.minimum)
            counts[index] += max(room, 0)
            produced = len(atom.text) * counts[index]
        needed -= produced
    return "".join(atom.text * count for atom, count in zip(atoms, counts, strict=True))


def _class_character(body: str) -> str:
    if not body:
        raise _PatternError(body)
    if len(body) >= 3 and body[1] == "-":
        return body[0]
    return body[0]


def _escaped(character: str) -> str:
    if character == "d":
        return "0"
    if character == "w":
        return "a"
    if character == "s":
        return " "
    if character in ".\\[](){}*+?|^$":
        return character
    raise _PatternError(character)


def _object_matches(value: dict, schema: dict) -> bool:
    properties = schema.get("properties", {})
    if not isinstance(properties, dict):
        return False
    required = schema.get("required", [])
    if any(name not in value for name in required):
        return False
    additional = schema.get("additionalProperties", True)
    for key, item in value.items():
        if key in properties:
            if not matches_schema(item, properties[key]):
                return False
            continue
        if additional is False:
            return False
        if isinstance(additional, dict) and not matches_schema(item, additional):
            return False
    return True


def _array_matches(value: list, schema: dict) -> bool:
    minimum = schema.get("minItems")
    maximum = schema.get("maxItems")
    if isinstance(minimum, int) and not isinstance(minimum, bool) and len(value) < minimum:
        return False
    if isinstance(maximum, int) and not isinstance(maximum, bool) and len(value) > maximum:
        return False
    items = schema.get("items")
    if isinstance(items, dict):
        return all(matches_schema(item, items) for item in value)
    return items is None


def _string_matches(value: str, schema: dict) -> bool:
    minimum = schema.get("minLength")
    maximum = schema.get("maxLength")
    if isinstance(minimum, int) and not isinstance(minimum, bool) and len(value) < minimum:
        return False
    if isinstance(maximum, int) and not isinstance(maximum, bool) and len(value) > maximum:
        return False
    pattern = schema.get("pattern")
    if isinstance(pattern, str):
        return re.search(pattern, value) is not None
    return pattern is None


def _number_matches(value: object, schema: dict) -> bool:
    if not _is_number(value):
        return False
    minimum = schema.get("minimum")
    maximum = schema.get("maximum")
    if minimum is not None and _is_number(minimum) and float(value) < float(minimum):
        return False
    if maximum is not None and _is_number(maximum) and float(value) > float(maximum):
        return False
    return True


def _declared_type(schema: dict, value: object) -> str | None:
    schema_type = schema.get("type")
    if isinstance(schema_type, str):
        return schema_type
    if "properties" in schema or isinstance(value, dict):
        return "object"
    if isinstance(value, list):
        return "array"
    if isinstance(value, bool):
        return "boolean"
    if _is_integer(value):
        return "integer"
    if _is_number(value):
        return "number"
    if isinstance(value, str):
        return "string"
    return None


def _count(value: object, field: str) -> int | None:
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        raise InvalidProviderResponse("The structured output schema is not supported")
    return value


def _integer_floor(value: object) -> int | None:
    if value is None:
        return None
    if not _is_number(value):
        raise InvalidProviderResponse("The structured output schema is not supported")
    return math.ceil(float(value))


def _integer_ceiling(value: object) -> int | None:
    if value is None:
        return None
    if not _is_number(value):
        raise InvalidProviderResponse("The structured output schema is not supported")
    return math.floor(float(value))


def _is_integer(value: object) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _is_number(value: object) -> bool:
    return (isinstance(value, int) and not isinstance(value, bool)) or (
        isinstance(value, float) and math.isfinite(value)
    )
