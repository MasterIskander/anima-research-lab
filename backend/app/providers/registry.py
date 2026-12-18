from app.providers.contract import Provider
from app.providers.errors import ProviderConfigurationError
from app.providers.mock import MOCK_PROVIDER_KEY, MockProvider


_PROVIDERS: dict[str, Provider] = {MOCK_PROVIDER_KEY: MockProvider()}


def get_provider(provider_key: str) -> Provider:
    """Return a registered adapter. Unknown keys fail before any call is made."""

    if not isinstance(provider_key, str):
        raise ProviderConfigurationError("The provider is not registered")
    provider = _PROVIDERS.get(provider_key)
    if provider is None:
        raise ProviderConfigurationError("The provider is not registered")
    return provider


def registered_provider_keys() -> tuple[str, ...]:
    return tuple(sorted(_PROVIDERS))
