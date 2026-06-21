import json
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from openai import APIConnectionError

from src.services.llm_service import (
    BaseLLMService,
    GeminiLLMService,
    KimiLLMService,
    OpenAILLMService,
)


@pytest.fixture(autouse=True)
def _no_async_sleep(monkeypatch):
    """Make retry backoff instant during LLM service tests."""
    monkeypatch.setattr("src.services.llm_service.asyncio.sleep", AsyncMock())


class TestBaseLLMService:
    def test_parse_valid_json_response(self):
        payload = {
            "reply": "Got it.",
            "extracted_issue": {
                "order_number": "ORD1",
                "category": "delivery",
                "description": "Late",
                "urgency": "low",
            },
            "missing_fields": [],
            "summary": {"key_points": ["Late"], "sentiment": "negative"},
            "is_complete": True,
            "sentiment": "negative",
        }
        parsed = BaseLLMService._parse_response(json.dumps(payload))
        assert parsed["reply"] == "Got it."
        assert parsed["is_complete"] is True
        assert parsed["extracted_issue"]["order_number"] == "ORD1"

    def test_parse_invalid_json_returns_fallback(self):
        parsed = BaseLLMService._parse_response("not json")
        assert (
            parsed["reply"]
            == "I'm sorry, I didn't catch that. Could you rephrase?"
        )
        assert parsed["is_complete"] is False
        assert parsed["extracted_issue"] is None

    def test_parse_invalid_json_returns_fallback_in_spanish(self):
        parsed = BaseLLMService._parse_response("not json", language="es")
        assert "lo siento" in parsed["reply"].lower()
        assert parsed["is_complete"] is False
        assert parsed["extracted_issue"] is None

    def test_parse_json_from_markdown_code_fence(self):
        payload = {
            "reply": "Got it.",
            "extracted_issue": None,
            "missing_fields": ["order_number"],
            "summary": None,
            "is_complete": False,
            "sentiment": "neutral",
        }
        markdown = f'```json\n{json.dumps(payload)}\n```'
        parsed = BaseLLMService._parse_response(markdown)
        assert parsed["reply"] == "Got it."
        assert parsed["missing_fields"] == ["order_number"]

    def test_extract_json_finds_first_object_in_text(self):
        payload = {"reply": "Hello", "is_complete": True}
        text = f'Some text before {{"invalid"}} then {json.dumps(payload)} and after'
        parsed = BaseLLMService._parse_response(text)
        assert parsed["reply"] == "Hello"
        assert parsed["is_complete"] is True


class TestOpenAILLMService:
    @pytest.mark.asyncio
    async def test_generate_response_returns_parsed_json(self):
        service = OpenAILLMService(api_key="test-key", model="gpt-test")

        fake_choice = MagicMock()
        fake_choice.message.content = json.dumps(
            {
                "reply": "Understood.",
                "extracted_issue": None,
                "missing_fields": ["order_number"],
                "summary": None,
                "is_complete": False,
                "sentiment": "neutral",
            }
        )
        fake_response = MagicMock()
        fake_response.choices = [fake_choice]

        service.client.chat.completions.create = AsyncMock(return_value=fake_response)

        result = await service.generate_response(
            [{"role": "user", "content": "Hi"}],
            knowledge_context=None,
        )

        assert result["reply"] == "Understood."
        assert result["missing_fields"] == ["order_number"]
        assert result["is_complete"] is False

    @pytest.mark.asyncio
    async def test_generate_response_returns_fallback_on_api_error(self):
        service = OpenAILLMService(api_key="test-key", model="gpt-test")
        service.client.chat.completions.create = AsyncMock(
            side_effect=APIConnectionError(request=MagicMock())
        )

        result = await service.generate_response(
            [{"role": "user", "content": "Hi"}],
            knowledge_context=None,
        )

        assert "try again" in result["reply"].lower()
        assert result["is_complete"] is False
        assert result["extracted_issue"] is None

    def test_requires_api_key(self, monkeypatch):
        monkeypatch.delenv("OPENAI_API_KEY", raising=False)
        with pytest.raises(ValueError, match="API key"):
            OpenAILLMService(api_key=None, model="gpt-test")


class TestKimiLLMService:
    @pytest.mark.asyncio
    async def test_generate_response_returns_parsed_json(self):
        service = KimiLLMService(api_key="test-key", model="kimi-k2.6")

        fake_choice = MagicMock()
        fake_choice.message.content = json.dumps(
            {
                "reply": "Acknowledged.",
                "extracted_issue": None,
                "missing_fields": ["category"],
                "summary": None,
                "is_complete": False,
                "sentiment": "neutral",
            }
        )
        fake_response = MagicMock()
        fake_response.choices = [fake_choice]

        service.client.chat.completions.create = AsyncMock(return_value=fake_response)

        result = await service.generate_response(
            [{"role": "user", "content": "Hello"}],
            knowledge_context=None,
        )

        assert result["reply"] == "Acknowledged."
        assert result["missing_fields"] == ["category"]

        call_kwargs = service.client.chat.completions.create.call_args.kwargs
        assert call_kwargs["model"] == "kimi-k2.6"
        assert call_kwargs["temperature"] == 0.6
        assert call_kwargs["top_p"] == 0.95
        assert call_kwargs["max_tokens"] == 8192
        assert call_kwargs["extra_body"] == {"thinking": {"type": "disabled"}}
        assert call_kwargs["response_format"] == {"type": "json_object"}

    @pytest.mark.asyncio
    async def test_generate_response_returns_fallback_on_error(self):
        service = KimiLLMService(api_key="test-key", model="kimi-k2.6")
        service.client.chat.completions.create = AsyncMock(
            side_effect=Exception("boom")
        )

        result = await service.generate_response(
            [{"role": "user", "content": "Hello"}],
            knowledge_context=None,
        )

        assert "try again" in result["reply"].lower()
        assert result["is_complete"] is False

    def test_requires_api_key(self, monkeypatch):
        monkeypatch.delenv("KIMI_API_KEY", raising=False)
        with pytest.raises(ValueError, match="API key"):
            KimiLLMService(api_key=None, model="kimi-k2.6")

    def test_default_model(self):
        service = KimiLLMService(api_key="test-key")
        assert service.model == "kimi-k2.6"

    @pytest.mark.asyncio
    async def test_uses_reasoning_content_when_content_empty(self):
        service = KimiLLMService(api_key="test-key", model="kimi-k2.6")

        fake_choice = MagicMock()
        fake_choice.message.content = ""
        fake_choice.message.reasoning_content = "<think>{\"reply\": \"From reasoning\"}</think>"
        fake_response = MagicMock()
        fake_response.choices = [fake_choice]

        service.client.chat.completions.create = AsyncMock(return_value=fake_response)

        result = await service.generate_response(
            [{"role": "user", "content": "Hello"}],
            knowledge_context=None,
        )

        assert result["reply"] == "From reasoning"


class TestGeminiLLMService:
    @pytest.fixture(autouse=True)
    def _reset_configured_key(self):
        """Ensure Gemini adapter state does not leak between tests."""
        from src.services.llm_service import GeminiLLMService

        original_key = GeminiLLMService._configured_key
        GeminiLLMService._configured_key = None
        yield
        GeminiLLMService._configured_key = original_key

    @pytest.mark.asyncio
    @patch("src.services.llm_service.genai")
    async def test_generate_response_returns_parsed_json(self, mock_genai):
        mock_genai.configure = MagicMock()
        mock_model_instance = MagicMock()
        mock_genai.GenerativeModel.return_value = mock_model_instance

        service = GeminiLLMService(api_key="test-key", model="gemini-test")

        fake_response = MagicMock()
        fake_response.text = json.dumps(
            {
                "reply": "Noted.",
                "extracted_issue": None,
                "missing_fields": ["description"],
                "summary": None,
                "is_complete": False,
                "sentiment": "neutral",
            }
        )
        mock_model_instance.generate_content_async = AsyncMock(
            return_value=fake_response
        )

        result = await service.generate_response(
            [{"role": "user", "content": "Hey"}],
            knowledge_context=None,
        )

        assert result["reply"] == "Noted."
        assert result["missing_fields"] == ["description"]

    @pytest.mark.asyncio
    @patch("src.services.llm_service.genai")
    async def test_generate_response_returns_fallback_on_error(self, mock_genai):
        mock_genai.configure = MagicMock()
        mock_model_instance = MagicMock()
        mock_genai.GenerativeModel.return_value = mock_model_instance

        service = GeminiLLMService(api_key="test-key", model="gemini-test")
        mock_model_instance.generate_content_async = AsyncMock(
            side_effect=Exception("boom")
        )

        result = await service.generate_response(
            [{"role": "user", "content": "Hey"}],
            knowledge_context=None,
        )

        assert "try again" in result["reply"].lower()
        assert result["is_complete"] is False

    @patch("src.services.llm_service.genai")
    def test_requires_api_key(self, mock_genai):
        mock_genai.configure = MagicMock()
        with pytest.raises(ValueError, match="API key"):
            GeminiLLMService(api_key=None, model="gemini-test")


    @pytest.mark.asyncio
    @patch("src.services.llm_service.genai")
    async def test_gemini_uses_json_mime_not_response_format(self, mock_genai):
        mock_genai.configure = MagicMock()
        mock_model_instance = MagicMock()
        mock_genai.GenerativeModel.return_value = mock_model_instance

        service = GeminiLLMService(api_key="test-key", model="gemini-test")

        fake_response = MagicMock()
        fake_response.text = json.dumps({"reply": "OK", "is_complete": False})
        mock_model_instance.generate_content_async = AsyncMock(
            return_value=fake_response
        )

        await service.generate_response(
            [{"role": "user", "content": "Hey"}],
            knowledge_context=None,
        )

        call_kwargs = mock_model_instance.generate_content_async.call_args.kwargs
        assert call_kwargs["generation_config"]["response_mime_type"] == "application/json"
        assert "response_format" not in call_kwargs["generation_config"]
    @patch("src.services.llm_service.genai")
    def test_configure_api_key_only_once_for_same_key(self, mock_genai):
        mock_genai.configure = MagicMock()

        GeminiLLMService(api_key="same-key", model="gemini-test")
        GeminiLLMService(api_key="same-key", model="gemini-test")

        mock_genai.configure.assert_called_once_with(api_key="same-key")

    @patch("src.services.llm_service.genai")
    def test_configure_api_key_warns_on_different_key(self, mock_genai, caplog):
        import logging

        mock_genai.configure = MagicMock()

        GeminiLLMService(api_key="first-key", model="gemini-test")
        with caplog.at_level(logging.WARNING):
            GeminiLLMService(api_key="second-key", model="gemini-test")

        assert "does not support multiple API keys" in caplog.text
        assert mock_genai.configure.call_count == 2
