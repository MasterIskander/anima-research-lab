from enum import StrEnum

from app.domain.events import EventRecordError, copy_json_object, json_key_is_restricted


class ProfileStatus(StrEnum):
    DRAFT = "draft"
    ACTIVE = "active"
    DEPRECATED = "deprecated"
    ARCHIVED = "archived"


class ModelProfileError(ValueError):
    """The model profile registry rejected an operation."""


_PROFILE_TRANSITIONS = {
    ProfileStatus.DRAFT: frozenset({ProfileStatus.ACTIVE, ProfileStatus.ARCHIVED}),
    ProfileStatus.ACTIVE: frozenset({ProfileStatus.DEPRECATED, ProfileStatus.ARCHIVED}),
    ProfileStatus.DEPRECATED: frozenset({ProfileStatus.ACTIVE, ProfileStatus.ARCHIVED}),
    ProfileStatus.ARCHIVED: frozenset(),
}

# Model length limits are not credentials. Any other key whose normalized name
# contains "token" is rejected, including token, auth_token, and bearer_token.
_ALLOWED_TOKEN_KEYS = frozenset({"maxtokens", "maxnewtokens", "maxoutputtokens"})


def assert_profile_status(current: ProfileStatus, target: ProfileStatus) -> None:
    if target not in _PROFILE_TRANSITIONS[current]:
        raise ModelProfileError(
            f"A model profile in status {current.value} cannot change to {target.value}"
        )


def public_configuration(value: object) -> dict:
    """Copy a JSON object and reject secret key names. Values are not scanned."""

    try:
        copied = copy_json_object(value)
    except EventRecordError as exc:
        raise ModelProfileError(str(exc)) from exc
    _reject_token_keys(copied)
    return copied


def _reject_token_keys(value: object) -> None:
    if isinstance(value, dict):
        for key, item in value.items():
            canonical = "".join(character for character in key.lower() if character.isalnum())
            if (
                "token" in canonical
                and canonical not in _ALLOWED_TOKEN_KEYS
                and not json_key_is_restricted(key)
            ):
                raise ModelProfileError("configuration contains restricted information")
            _reject_token_keys(item)
        return
    if isinstance(value, list):
        for item in value:
            _reject_token_keys(item)
