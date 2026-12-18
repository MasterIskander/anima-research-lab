class ProviderError(Exception):
    """A provider failed without revealing secrets or internal configuration."""

    code = "provider_error"


class ProviderUnavailable(ProviderError):
    code = "provider_unavailable"


class ProviderTimeout(ProviderError):
    code = "timeout"


class InvalidProviderResponse(ProviderError):
    code = "invalid_response"


class UnsupportedCapability(ProviderError):
    code = "unsupported_capability"


class ProviderRateLimit(ProviderError):
    code = "rate_limit"


class ProviderConfigurationError(ProviderError):
    code = "configuration_error"
