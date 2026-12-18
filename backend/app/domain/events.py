import json
import math
import re
import uuid
from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum


class ActorType(StrEnum):
    HUMAN = "human"
    AGENT = "agent"
    SYSTEM = "system"
    EXTERNAL = "external"


class EventRecordError(ValueError):
    """The event input cannot be appended to the ledger."""


EVENT_TYPE_MAX_LENGTH = 120
SUBJECT_TYPE_MAX_LENGTH = 80
ACTOR_ID_MAX_LENGTH = 200
SCHEMA_VERSION_MAX = 2_147_483_647
PAYLOAD_MAX_BYTES = 16_384
PAYLOAD_MAX_DEPTH = 8
PAYLOAD_MAX_KEYS = 50
PAYLOAD_MAX_ITEMS = 100
PAYLOAD_MAX_STRING = 4_000

_EVENT_TYPE_PATTERN = re.compile(r"^[a-z][a-z0-9_]*(\.[a-z][a-z0-9_]*){2,}$")
_SUBJECT_TYPE_PATTERN = re.compile(r"^[a-z][a-z0-9_]*(\.[a-z][a-z0-9_]*)*$")
_ACTOR_ID_PATTERN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:@/+-]{0,199}$")

# Keep this list aligned with frontend/lib/events.ts.
# A normalized key is rejected when it contains one of these tokens.
# Normalization lowercases the name and removes every character that is not a letter or digit.
# The check applies to key names only. String values are not inspected.
_RESTRICTED_KEY_TOKENS = (
    "accesstoken",
    "apikey",
    "authorisation",
    "authorization",
    "chainofthought",
    "credential",
    "hiddenreasoning",
    "internalreasoning",
    "password",
    "privatekey",
    "privateprompt",
    "refreshtoken",
    "secret",
    "systemprompt",
)


@dataclass(frozen=True, slots=True)
class EventDraft:
    event_type: object
    schema_version: object
    occurred_at: object
    actor_type: object
    subject_type: object
    payload: object
    actor_id: object = None
    subject_id: object = None
    correlation_id: object = None
    causation_id: object = None
    event_id: object = None


@dataclass(frozen=True, slots=True)
class ValidEvent:
    event_id: uuid.UUID | None
    event_type: str
    schema_version: int
    occurred_at: datetime
    actor_type: ActorType
    actor_id: str | None
    subject_type: str
    subject_id: uuid.UUID | None
    correlation_id: uuid.UUID | None
    causation_id: uuid.UUID | None
    payload: dict


def validate_event_input(draft: EventDraft) -> ValidEvent:
    event_id = _optional_uuid(draft.event_id, "event_id")
    causation_id = _optional_uuid(draft.causation_id, "causation_id")
    if event_id is not None and causation_id == event_id:
        raise EventRecordError("An event cannot cause itself")
    return ValidEvent(
        event_id=event_id,
        event_type=_event_type(draft.event_type),
        schema_version=_schema_version(draft.schema_version),
        occurred_at=_occurred_at(draft.occurred_at),
        actor_type=_actor_type(draft.actor_type),
        actor_id=_actor_id(draft.actor_id),
        subject_type=_subject_type(draft.subject_type),
        subject_id=_optional_uuid(draft.subject_id, "subject_id"),
        correlation_id=_optional_uuid(draft.correlation_id, "correlation_id"),
        causation_id=causation_id,
        payload=_payload(draft.payload),
    )


def _event_type(value: object) -> str:
    if not isinstance(value, str) or not _EVENT_TYPE_PATTERN.fullmatch(value):
        raise EventRecordError(
            "event_type must be a non-empty lowercase domain.entity.action name"
        )
    if len(value) > EVENT_TYPE_MAX_LENGTH:
        raise EventRecordError(
            "event_type must be a non-empty lowercase domain.entity.action name"
        )
    return value


def _subject_type(value: object) -> str:
    if (
        not isinstance(value, str)
        or len(value) > SUBJECT_TYPE_MAX_LENGTH
        or not _SUBJECT_TYPE_PATTERN.fullmatch(value)
    ):
        raise EventRecordError("subject_type must be a non-empty lowercase identifier")
    return value


def _actor_id(value: object) -> str | None:
    if value is None:
        return None
    if (
        not isinstance(value, str)
        or len(value) > ACTOR_ID_MAX_LENGTH
        or not _ACTOR_ID_PATTERN.fullmatch(value)
    ):
        raise EventRecordError("actor_id must be a single identifier when it is provided")
    return value


def _schema_version(value: object) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise EventRecordError("schema_version must be a positive integer")
    if value < 1 or value > SCHEMA_VERSION_MAX:
        raise EventRecordError("schema_version must be a positive integer")
    return value


def _actor_type(value: object) -> ActorType:
    if isinstance(value, ActorType):
        return value
    if isinstance(value, str):
        try:
            return ActorType(value)
        except ValueError:
            raise EventRecordError("actor_type is not recognized") from None
    raise EventRecordError("actor_type is not recognized")


def _occurred_at(value: object) -> datetime:
    if not isinstance(value, datetime):
        raise EventRecordError("occurred_at must be a timezone-aware timestamp")
    if value.tzinfo is None or value.tzinfo.utcoffset(value) is None:
        raise EventRecordError("occurred_at must be a timezone-aware timestamp")
    return value


def _optional_uuid(value: object, field: str) -> uuid.UUID | None:
    if value is None:
        return None
    if not isinstance(value, uuid.UUID):
        raise EventRecordError(f"{field} must be a UUID")
    return value


def _payload(value: object) -> dict:
    if not isinstance(value, dict):
        raise EventRecordError("payload must be a JSON object")
    _validate_json(value, depth=0)
    try:
        encoded = json.dumps(value, ensure_ascii=False, separators=(",", ":"), allow_nan=False)
    except (TypeError, ValueError) as exc:
        raise EventRecordError("payload must be a JSON object") from exc
    if len(encoded.encode("utf-8")) > PAYLOAD_MAX_BYTES:
        raise EventRecordError("payload is too large")
    parsed = json.loads(encoded)
    if not isinstance(parsed, dict):
        raise EventRecordError("payload must be a JSON object")
    return parsed


def copy_json_object(value: object) -> dict:
    """Copy a JSON object and reject restricted key names. An empty object is allowed."""

    if value is None:
        raise EventRecordError("payload must be a JSON object")
    return _payload(value)


def _validate_json(value: object, *, depth: int) -> None:
    if depth > PAYLOAD_MAX_DEPTH:
        raise EventRecordError("payload is too deep")
    if value is None or isinstance(value, str | bool):
        if isinstance(value, str) and len(value) > PAYLOAD_MAX_STRING:
            raise EventRecordError("payload is too large")
        return
    if isinstance(value, int):
        return
    if isinstance(value, float):
        if not math.isfinite(value):
            raise EventRecordError("payload must be a JSON object")
        return
    if isinstance(value, list):
        if len(value) > PAYLOAD_MAX_ITEMS:
            raise EventRecordError("payload is too large")
        for item in value:
            _validate_json(item, depth=depth + 1)
        return
    if isinstance(value, dict):
        if len(value) > PAYLOAD_MAX_KEYS:
            raise EventRecordError("payload is too large")
        for key, item in value.items():
            if not isinstance(key, str) or len(key) > 120:
                raise EventRecordError("payload must be a JSON object")
            if _key_is_restricted(key):
                raise EventRecordError("payload contains restricted information")
            _validate_json(item, depth=depth + 1)
        return
    raise EventRecordError("payload must be a JSON object")


def _canonical_key(key: str) -> str:
    return "".join(character for character in key.lower() if character.isalnum())


def json_key_is_restricted(key: str) -> bool:
    """Reject a key whose normalized name contains a restricted token.

    Normalization lowercases the name and removes every character that is not a
    letter or digit. String values are not inspected.
    """

    return _key_is_restricted(key)


def _key_is_restricted(key: str) -> bool:
    canonical = _canonical_key(key)
    if not canonical:
        return False
    return any(token in canonical for token in _RESTRICTED_KEY_TOKENS)
