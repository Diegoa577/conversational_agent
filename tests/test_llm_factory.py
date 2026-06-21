from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from src.config import constants
from src.config.settings import Settings
from src.services.llm_factory import (
    LLMFactory,
    MissingLLMCredentialError,
    UnknownLLMProviderError,
)
from src.services.llm_service import GeminiLLMService, KimiLLMService, OpenAILLMService


def _settings(**kwargs) -> Settings:
    defaults = {
        "openai_api_key": "sk-test",
        "openai_base_url": None,
        "kimi_api_key": None,
        "gemini_api_key": None,
        "data_dir": Path("data"),
        "chroma_host": "localhost",
        "chroma_port": 8001,
    }
    defaults.update(kwargs)
    return Settings(**defaults)


class TestLLMFactory:
    def test_creates_openai_service(self):
        settings = _settings()
        service = LLMFactory.create("openai", "gpt-4o-mini", settings)
        assert isinstance(service, OpenAILLMService)
        assert service.model == "gpt-4o-mini"

    def test_creates_openai_service_with_base_url(self):
        settings = _settings(
            openai_base_url="https://custom.openai.example/v1",
        )
        service = LLMFactory.create("openai", "gpt-4o", settings)
        assert isinstance(service, OpenAILLMService)
        assert (
            str(service.client.base_url).rstrip("/")
            == "https://custom.openai.example/v1"
        )

    def test_creates_kimi_service(self):
        settings = _settings(
            openai_api_key=None,
            kimi_api_key="kimi-key",
        )
        service = LLMFactory.create("kimi", "kimi-k2.6", settings)
        assert isinstance(service, KimiLLMService)
        assert service.model == "kimi-k2.6"
        assert (
            str(service.client.base_url).rstrip("/")
            == constants.KIMI_BASE_URL.rstrip("/")
        )

    def test_creates_kimi_service_with_custom_base_url(self):
        settings = _settings(
            openai_api_key=None,
            kimi_api_key="kimi-key",
            kimi_base_url="https://api.kimi.com/coding/v1",
        )
        service = LLMFactory.create("kimi", "kimi-k2.6", settings)
        assert isinstance(service, KimiLLMService)
        assert (
            str(service.client.base_url).rstrip("/")
            == "https://api.kimi.com/coding/v1"
        )

    @patch("src.services.llm_service.genai")
    def test_creates_gemini_service(self, mock_genai):
        mock_genai.configure = MagicMock()
        mock_model_class = MagicMock()
        mock_genai.GenerativeModel = mock_model_class
        settings = _settings(
            openai_api_key=None,
            gemini_api_key="gemini-key",
        )
        service = LLMFactory.create("gemini", "gemini-1.5-pro", settings)
        assert isinstance(service, GeminiLLMService)
        assert service.model_name == "gemini-1.5-pro"

    def test_raises_for_unknown_provider(self):
        settings = _settings()
        with pytest.raises(UnknownLLMProviderError):
            LLMFactory.create("unknown", "gpt-4o-mini", settings)

    def test_openai_requires_api_key(self):
        settings = _settings(openai_api_key=None)
        with pytest.raises(MissingLLMCredentialError, match="openai"):
            LLMFactory.create("openai", "gpt-4o-mini", settings)

    def test_kimi_requires_api_key(self):
        settings = _settings(openai_api_key=None, kimi_api_key=None)
        with pytest.raises(MissingLLMCredentialError, match="kimi"):
            LLMFactory.create("kimi", "kimi-k2.6", settings)

    def test_gemini_requires_api_key(self):
        settings = _settings(openai_api_key=None, gemini_api_key=None)
        with pytest.raises(MissingLLMCredentialError, match="gemini"):
            LLMFactory.create("gemini", "gemini-1.5-pro", settings)

    def test_has_credentials_true_when_key_present(self):
        settings = _settings()
        assert LLMFactory.has_credentials("openai", settings) is True

    def test_has_credentials_false_when_key_missing(self):
        settings = _settings(openai_api_key=None)
        assert LLMFactory.has_credentials("openai", settings) is False
