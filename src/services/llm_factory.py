from pydantic import SecretStr

from src.config.settings import Settings
from src.services.llm_service import (
    GeminiLLMService,
    KimiLLMService,
    LLMService,
    OpenAILLMService,
)


class UnknownLLMProviderError(ValueError):
    """Raised when the configured LLM provider is not supported."""


class MissingLLMCredentialError(ValueError):
    """Raised when a required API key for the selected provider is missing."""


def _secret_value(key: SecretStr | str | None) -> str | None:
    """Extract the plain string from a SecretStr or pass through a raw string."""
    if key is None:
        return None
    if isinstance(key, SecretStr):
        return key.get_secret_value()
    return key


class LLMFactory:
    """Create the appropriate LLM adapter from explicit provider/model selection."""

    _providers: dict[str, type[LLMService]] = {
        "openai": OpenAILLMService,
        "kimi": KimiLLMService,
        "gemini": GeminiLLMService,
    }

    @classmethod
    def _validate_provider(cls, provider: str) -> str:
        normalized = provider.lower().strip()
        if normalized not in cls._providers:
            raise UnknownLLMProviderError(
                f"Unsupported LLM provider '{provider}'. "
                f"Supported providers: {', '.join(sorted(cls._providers))}"
            )
        return normalized

    @classmethod
    def has_credentials(cls, provider: str, settings: Settings) -> bool:
        """Return True if the provider's required API key is configured."""
        normalized = cls._validate_provider(provider)
        if normalized == "openai":
            return bool(settings.openai_api_key)
        if normalized == "kimi":
            return bool(settings.kimi_api_key)
        if normalized == "gemini":
            return bool(settings.gemini_api_key)
        return False

    @classmethod
    def create(
        cls,
        provider: str,
        model: str,
        settings: Settings,
    ) -> LLMService:
        """Create an LLM service for the given provider and model.

        The provider's API key is read from ``settings``. Raises
        ``UnknownLLMProviderError`` or ``MissingLLMCredentialError`` for
        invalid or unconfigured providers.
        """
        normalized = cls._validate_provider(provider)

        if not model or not model.strip():
            raise ValueError("A model identifier must be provided.")
        model = model.strip()

        if not cls.has_credentials(normalized, settings):
            raise MissingLLMCredentialError(
                f"Provider '{normalized}' requires its API key to be set."
            )

        if normalized == "openai":
            return OpenAILLMService(
                api_key=_secret_value(settings.openai_api_key),
                model=model,
                base_url=settings.openai_base_url,
            )

        if normalized == "kimi":
            return KimiLLMService(
                api_key=_secret_value(settings.kimi_api_key),
                model=model,
                base_url=settings.kimi_base_url,
            )

        if normalized == "gemini":
            return GeminiLLMService(
                api_key=_secret_value(settings.gemini_api_key),
                model=model,
            )

        # Unreachable because of _validate_provider, but keeps type checkers happy.
        raise UnknownLLMProviderError(f"Unsupported LLM provider '{provider}'")
