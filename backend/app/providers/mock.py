import hashlib
import json
import uuid

from app.domain.events import EventRecordError
from app.domain.model_profiles import ModelProfileError, public_configuration
from app.providers.contract import (
    STREAMING,
    STRUCTURED_OUTPUT,
    TOOL_CALLING,
    MULTIMODAL,
    ProviderRequest,
    ProviderResponse,
)
from app.demonstration.scenario import demonstration_result
from app.providers.schema import build_structured_object, matches_schema
from app.providers.errors import (
    InvalidProviderResponse,
    ProviderConfigurationError,
    ProviderRateLimit,
    ProviderTimeout,
    ProviderUnavailable,
    UnsupportedCapability,
)


MOCK_PROVIDER_VERSION = "1"
MOCK_PROVIDER_KEY = "mock"

_FAULTS = {
    "unavailable": ProviderUnavailable,
    "timeout": ProviderTimeout,
    "invalid_response": InvalidProviderResponse,
    "rate_limit": ProviderRateLimit,
    "configuration": ProviderConfigurationError,
}


class MockProvider:
    """Deterministic simulator. It is not a language model and it does not do research."""

    provider_key = MOCK_PROVIDER_KEY
    capabilities = frozenset({STRUCTURED_OUTPUT})

    async def complete(self, request: ProviderRequest) -> ProviderResponse:
        _require_request(request)
        metadata = _public_metadata(request.metadata)
        fault = metadata.get("simulation_fault")
        if fault is not None:
            error_type = _FAULTS.get(fault) if isinstance(fault, str) else None
            if error_type is None:
                raise ProviderConfigurationError("The simulation fault is not recognized")
            raise error_type("The mock provider simulated a controlled failure")
        unsupported = sorted(set(request.requested_capabilities) - self.capabilities)
        if request.structured_output_schema is not None and STRUCTURED_OUTPUT not in self.capabilities:
            unsupported.append(STRUCTURED_OUTPUT)
        if unsupported:
            raise UnsupportedCapability("The provider does not support the requested capability")
        digest = _digest(request, metadata)
        scenario = _scenario_result(request)
        structured = None
        if request.structured_output_schema is not None and scenario is not None:
            structured, scenario_id, scenario_version = scenario
            output = json.dumps(structured, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
        elif request.structured_output_schema is not None:
            structured = _structured_output(request.structured_output_schema, digest)
            output = json.dumps(structured, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
            scenario_id = None
            scenario_version = None
        else:
            output = (
                f"ANIMA mock simulation {MOCK_PROVIDER_VERSION}:{digest}. "
                "This is not a language-model result and it records no research."
            )
            scenario_id = None
            scenario_version = None
        execution_metadata = {
            "provider_type": "mock",
            "deterministic": True,
            "mock_provider_version": MOCK_PROVIDER_VERSION,
            "execution_mode": "simulation",
            "provider_key": request.provider_key,
            "model_key": request.model_key,
            "model_profile_id": str(request.model_profile_id),
            "model_profile_version": request.model_profile_version,
            "capabilities": sorted(self.capabilities),
            "simulation_notice": (
                "MockProvider is a simulator. It is not a language model and it does not perform research."
            ),
        }
        if scenario_id is not None:
            execution_metadata["scenario_id"] = scenario_id
            execution_metadata["scenario_version"] = scenario_version
        return ProviderResponse(
            request_id=request.request_id,
            provider_key=request.provider_key,
            model_key=request.model_key,
            output=output,
            structured_output=structured,
            finish_reason="stop",
            usage={
                "input_characters": len(request.system_instruction) + len(request.user_input),
                "output_characters": len(output),
            },
            execution_metadata=execution_metadata,
        )


def _scenario_result(request: ProviderRequest) -> tuple[dict, str, int] | None:
    if request.structured_output_schema is None:
        return None
    found = demonstration_result(request.role_key, request.user_input)
    if found is None:
        return None
    structured, scenario_id, scenario_version = found
    if not matches_schema(structured, request.structured_output_schema):
        raise InvalidProviderResponse("The demonstration scenario does not match the result schema")
    return structured, scenario_id, scenario_version


def _require_request(request: ProviderRequest) -> None:
    if not isinstance(request, ProviderRequest):
        raise ProviderConfigurationError("The provider request is not valid")
    for field in ("request_id", "agent_id", "model_profile_id"):
        if not isinstance(getattr(request, field), uuid.UUID):
            raise ProviderConfigurationError("The provider request is not valid")
    if isinstance(request.model_profile_version, bool) or not isinstance(request.model_profile_version, int):
        raise ProviderConfigurationError("The provider request is not valid")
    if request.model_profile_version < 1:
        raise ProviderConfigurationError("The provider request is not valid")
    for field in ("role_key", "provider_key", "model_key", "system_instruction", "user_input"):
        value = getattr(request, field)
        if not isinstance(value, str) or value == "":
            raise ProviderConfigurationError("The provider request is not valid")
    if request.provider_key != MOCK_PROVIDER_KEY:
        raise ProviderConfigurationError("The provider request is not valid")
    if not isinstance(request.requested_capabilities, frozenset):
        raise ProviderConfigurationError("The provider request is not valid")
    if any(not isinstance(item, str) for item in request.requested_capabilities):
        raise ProviderConfigurationError("The provider request is not valid")
    known = {STRUCTURED_OUTPUT, STREAMING, TOOL_CALLING, MULTIMODAL}
    if not set(request.requested_capabilities) <= known:
        raise UnsupportedCapability("The provider does not support the requested capability")


def _public_metadata(value: dict | None) -> dict:
    if value is None:
        return {}
    try:
        return public_configuration(value)
    except (EventRecordError, ModelProfileError):
        raise ProviderConfigurationError(
            "request metadata contains restricted information"
        ) from None


def _digest(request: ProviderRequest, metadata: dict) -> str:
    body = {
        "agent_id": str(request.agent_id),
        "metadata": metadata,
        "mock_provider_version": MOCK_PROVIDER_VERSION,
        "model_key": request.model_key,
        "model_profile_id": str(request.model_profile_id),
        "model_profile_version": request.model_profile_version,
        "provider_key": request.provider_key,
        "requested_capabilities": sorted(request.requested_capabilities),
        "role_key": request.role_key,
        "structured_output_schema": request.structured_output_schema,
        "system_instruction": request.system_instruction,
        "user_input": request.user_input,
    }
    encoded = json.dumps(body, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(encoded.encode("utf-8")).hexdigest()


def _structured_output(schema: dict, digest: str) -> dict:
    return build_structured_object(schema, digest)
