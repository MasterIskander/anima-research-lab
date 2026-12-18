import uuid
from dataclasses import dataclass
from typing import Protocol

from app.providers.errors import ProviderError


STRUCTURED_OUTPUT = "structured_output"
STREAMING = "streaming"
TOOL_CALLING = "tool_calling"
MULTIMODAL = "multimodal"

CAPABILITIES = frozenset({STRUCTURED_OUTPUT, STREAMING, TOOL_CALLING, MULTIMODAL})


@dataclass(frozen=True, slots=True)
class ProviderRequest:
    request_id: uuid.UUID
    agent_id: uuid.UUID
    role_key: str
    model_profile_id: uuid.UUID
    model_profile_version: int
    provider_key: str
    model_key: str
    system_instruction: str
    user_input: str
    structured_output_schema: dict | None = None
    metadata: dict | None = None
    requested_capabilities: frozenset[str] = frozenset()


@dataclass(frozen=True, slots=True)
class ProviderResponse:
    request_id: uuid.UUID
    provider_key: str
    model_key: str
    output: str
    structured_output: dict | None
    finish_reason: str
    usage: dict
    execution_metadata: dict


class Provider(Protocol):
    provider_key: str
    capabilities: frozenset[str]

    async def complete(self, request: ProviderRequest) -> ProviderResponse:
        """Return one simulation or model result. Do not write research records."""


__all__ = [
    "CAPABILITIES",
    "MULTIMODAL",
    "Provider",
    "ProviderError",
    "ProviderRequest",
    "ProviderResponse",
    "STREAMING",
    "STRUCTURED_OUTPUT",
    "TOOL_CALLING",
]
