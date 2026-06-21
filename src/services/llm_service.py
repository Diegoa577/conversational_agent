import asyncio
import json
import logging
import os
import re
from abc import ABC, abstractmethod
from typing import Any, Awaitable, Callable, TypeVar, cast

from openai import APIConnectionError, APIStatusError, AsyncOpenAI, RateLimitError

from src.infrastructure.llm.llm_catalog import (
    GeminiModel,
    LLMModelConfig,
    LLMProvider,
    get_model_config,
)
from src.utils.i18n import (
    translate_fallback_reply,
    translate_llm_connection_error,
)
from src.utils.metrics import LLM_REQUEST_DURATION, LLM_REQUEST_TOTAL
from src.utils.prompts import (
    build_gemini_contents,
    build_knowledge_context_prompt,
    build_system_prompt,
)

# Optional provider SDKs. They are loaded lazily so the project can run with
# only the providers it actually uses installed.
try:
    import google.generativeai as genai
except ImportError:  # pragma: no cover - covered by import tests
    genai = None  # type: ignore[import]


try:
    from google.api_core.exceptions import GoogleAPIError
except ImportError:  # pragma: no cover
    GoogleAPIError = Exception  # type: ignore[misc,assignment]


logger = logging.getLogger(__name__)


def _fallback_response(language: str = "en") -> dict[str, Any]:
    """Safe response to return when the LLM provider fails."""
    return {
        "reply": translate_llm_connection_error(language),
        "extracted_issue": None,
        "missing_fields": ["order_number", "category", "description", "urgency"],
        "summary": None,
        "is_complete": False,
        "sentiment": "neutral",
    }


T = TypeVar("T")


# Exceptions that are worth retrying with backoff for OpenAI-compatible APIs.
# APIStatusError is included so 5xx responses can be retried; 4xx responses
# are explicitly excluded inside ``_call_with_retries``.
_OPENAI_RETRYABLE = (APIConnectionError, RateLimitError, APIStatusError)

_GEMINI_RETRYABLE: tuple[type[Exception], ...] = (GoogleAPIError,)


async def _call_with_retries(
    call: Callable[[], Awaitable[T]],
    provider: str,
    max_retries: int = 2,
    base_delay: float = 1.0,
    retryable_exceptions: tuple[type[Exception], ...] = (),
) -> T:
    """Execute an async LLM call with exponential backoff and log failures."""
    last_exception: Exception | None = None
    for attempt in range(max_retries + 1):
        try:
            return await call()
        except retryable_exceptions as exc:
            last_exception = exc

            # Do not retry client errors (4xx) on any attempt.
            if isinstance(exc, APIStatusError) and exc.status_code < 500:
                break

            if attempt == max_retries:
                break

            delay = base_delay * (2 ** attempt)
            logger.warning(
                "%s LLM call failed (attempt %d/%d): %s. Retrying in %.1fs...",
                provider.capitalize(),
                attempt + 1,
                max_retries + 1,
                exc,
                delay,
            )
            await asyncio.sleep(delay)

    logger.error(
        "%s LLM call failed after %d attempts: %s",
        provider.capitalize(),
        max_retries + 1,
        last_exception,
    )
    raise last_exception  # type: ignore[misc]


class LLMService(ABC):
    """Abstract port for LLM interactions."""

    @abstractmethod
    async def generate_response(
        self,
        messages: list[dict[str, str]],
        knowledge_context: str | None = None,
        language: str = "en",
    ) -> dict[str, Any]:
        """
        Generate the next assistant response plus structured extraction.

        Expected return shape:
        {
            "reply": str,
            "extracted_issue": dict | None,
            "missing_fields": list[str],
            "summary": {"key_points": list[str], "sentiment": str} | None,
            "is_complete": bool,
            "sentiment": str,
        }
        """


class BaseLLMService(LLMService):
    """Shared response parsing and fallback behaviour."""

    @staticmethod
    def _extract_json(raw_content: str) -> dict[str, Any] | None:
        """Try to extract a JSON object from the raw LLM output.

        Handles plain JSON, markdown code fences, and the first top-level
        object/array found in the text. Uses ``json.JSONDecoder.raw_decode``
        so braces inside JSON strings are not treated as object boundaries.
        """
        text = raw_content.strip()
        if not text:
            return None

        try:
            return cast(dict[str, Any] | None, json.loads(text))
        except json.JSONDecodeError:
            pass

        # Try markdown code fences (with or without language tag).
        fence_match = re.search(
            r"```(?:json)?\s*(.*?)\s*```", text, re.DOTALL | re.IGNORECASE
        )
        if fence_match:
            try:
                return cast(dict[str, Any] | None, json.loads(fence_match.group(1)))
            except json.JSONDecodeError:
                pass

        # Fallback: find candidate JSON start positions and parse with the
        # standard decoder so string boundaries are respected.
        decoder = json.JSONDecoder()
        for match in re.finditer(r"[\{\[]", text):
            try:
                obj, _ = decoder.raw_decode(text, match.start())
                return cast(dict[str, Any] | None, obj)
            except json.JSONDecodeError:
                continue

        return None

    @staticmethod
    def _parse_response(raw_content: str, language: str = "en") -> dict[str, Any]:
        parsed = BaseLLMService._extract_json(raw_content)
        if parsed is None:
            logger.warning("Failed to parse LLM response as JSON: %r", raw_content)
            return {
                "reply": translate_fallback_reply(language),
                "extracted_issue": None,
                "missing_fields": [
                    "order_number",
                    "category",
                    "description",
                    "urgency",
                ],
                "summary": None,
                "is_complete": False,
                "sentiment": "neutral",
            }

        return {
            "reply": parsed.get("reply", ""),
            "extracted_issue": parsed.get("extracted_issue"),
            "missing_fields": parsed.get("missing_fields", []),
            "summary": parsed.get("summary"),
            "is_complete": bool(parsed.get("is_complete", False)),
            "sentiment": parsed.get("sentiment", "neutral"),
        }


class _OpenAICompatibleService(BaseLLMService):
    """Shared adapter for providers exposing an OpenAI-compatible chat endpoint."""

    def __init__(
        self,
        *,
        client: AsyncOpenAI,
        model: str,
        provider: str,
    ) -> None:
        self.client = client
        self.model = model
        self.provider = provider
        self.model_config = get_model_config(provider, model) or LLMModelConfig(
            provider=LLMProvider(provider),
            model_id=model,
            display_name=model,
        )

    def _build_messages(
        self,
        messages: list[dict[str, str]],
        knowledge_context: str | None,
        language: str,
    ) -> list[dict[str, str]]:
        api_messages: list[dict[str, str]] = [
            {"role": "system", "content": build_system_prompt(language)},
        ]

        context_prompt = build_knowledge_context_prompt(knowledge_context)
        if context_prompt:
            api_messages.append({"role": "system", "content": context_prompt})

        api_messages.extend(messages)
        return api_messages

    async def generate_response(
        self,
        messages: list[dict[str, str]],
        knowledge_context: str | None = None,
        language: str = "en",
    ) -> dict[str, Any]:
        api_messages = self._build_messages(messages, knowledge_context, language)

        async def _create():
            return await self.client.chat.completions.create(
                model=self.model,
                messages=api_messages,  # type: ignore[arg-type]
                **self.model_config.get_generation_kwargs(),
            )

        with LLM_REQUEST_DURATION.labels(
            provider=self.provider, model=self.model
        ).time():
            try:
                response = await _call_with_retries(
                    _create,
                    provider=self.provider,
                    retryable_exceptions=_OPENAI_RETRYABLE,
                )
                LLM_REQUEST_TOTAL.labels(
                    provider=self.provider, model=self.model, status="success"
                ).inc()
            except Exception:
                LLM_REQUEST_TOTAL.labels(
                    provider=self.provider, model=self.model, status="error"
                ).inc()
                logger.exception(
                    "%s adapter failed; returning fallback response.",
                    self.provider.capitalize(),
                )
                return _fallback_response(language)

        raw_content = response.choices[0].message.content or "{}"
        return self._parse_response(raw_content, language=language)


class OpenAILLMService(_OpenAICompatibleService):
    """Adapter for the OpenAI API."""

    def __init__(
        self,
        api_key: str | None = None,
        model: str | None = None,
        base_url: str | None = None,
    ) -> None:
        resolved_key = api_key or os.getenv("OPENAI_API_KEY")
        if not resolved_key:
            raise ValueError(
                "OpenAI provider requires an API key. "
                "Set OPENAI_API_KEY or pass api_key explicitly."
            )
        client = AsyncOpenAI(
            api_key=resolved_key,
            base_url=base_url or os.getenv("OPENAI_BASE_URL"),
            timeout=60,
            max_retries=0,
        )
        resolved_model = model or "gpt-4o-mini"
        super().__init__(
            client=client,
            model=resolved_model,
            provider="openai",
        )


class KimiLLMService(_OpenAICompatibleService):
    """Adapter for the Moonshot Kimi API (OpenAI-compatible endpoint).

    Kimi models expose an OpenAI-compatible chat completions API. This adapter
    applies Moonshot-specific rules: ``top_p=0.95``, ``max_tokens=8192``,
    ``timeout=300``, ``max_retries=0``, and a forced ``temperature`` that
    depends on whether the ``thinking`` parameter is present in the request.
    """

    _THINK_PATTERN = re.compile(r"</?think>", re.IGNORECASE)

    def __init__(
        self,
        api_key: str | None = None,
        model: str | None = None,
        base_url: str | None = None,
    ) -> None:
        resolved_key = api_key or os.getenv("KIMI_API_KEY")
        if not resolved_key:
            raise ValueError(
                "Kimi provider requires an API key. "
                "Set KIMI_API_KEY or pass api_key explicitly."
            )
        from src.config import constants

        client = AsyncOpenAI(
            api_key=resolved_key,
            base_url=base_url or constants.KIMI_BASE_URL,
            timeout=300,
            max_retries=0,
        )
        resolved_model = model or "kimi-k2.6"
        super().__init__(
            client=client,
            model=resolved_model,
            provider="kimi",
        )

    @staticmethod
    def _extract_content(message: Any) -> str:
        """Return visible content, falling back to cleaned reasoning content."""
        content = message.content or ""
        if content:
            return content

        reasoning = getattr(message, "reasoning_content", None) or ""
        if reasoning:
            return KimiLLMService._THINK_PATTERN.sub("", reasoning)

        return ""

    async def generate_response(
        self,
        messages: list[dict[str, str]],
        knowledge_context: str | None = None,
        language: str = "en",
    ) -> dict[str, Any]:
        api_messages = self._build_messages(messages, knowledge_context, language)

        async def _create():
            return await self.client.chat.completions.create(
                model=self.model,
                messages=api_messages,  # type: ignore[arg-type]
                **self.model_config.get_generation_kwargs(),
            )

        with LLM_REQUEST_DURATION.labels(
            provider=self.provider, model=self.model
        ).time():
            try:
                response = await _call_with_retries(
                    _create,
                    provider="kimi",
                    retryable_exceptions=_OPENAI_RETRYABLE,
                )
                LLM_REQUEST_TOTAL.labels(
                    provider=self.provider, model=self.model, status="success"
                ).inc()
            except Exception:
                LLM_REQUEST_TOTAL.labels(
                    provider=self.provider, model=self.model, status="error"
                ).inc()
                logger.exception("Kimi adapter failed; returning fallback response.")
                return _fallback_response(language)

        raw_content = self._extract_content(response.choices[0].message) or "{}"
        logger.debug("Kimi raw response content: %r", raw_content)
        return self._parse_response(raw_content)


class GeminiLLMService(BaseLLMService):
    """Adapter for Google's Gemini API.

    .. note::
        The ``google-generativeai`` SDK stores the API key in a module-level
        global configuration. This means the adapter does **not** support using
        multiple Gemini API keys in the same process. Creating a second instance
        with a different key replaces the global key and emits a warning.
    """

    # The google-generativeai SDK uses a global configuration. We keep track of
    # the last configured key to avoid unnecessary side effects when multiple
    # instances are created with the same credentials.
    _configured_key: str | None = None

    def __init__(
        self,
        api_key: str | None = None,
        model: str | None = None,
    ) -> None:
        if genai is None:
            raise ImportError(
                "Gemini support requires 'google-generativeai'. "
                "Install it with: pip install google-generativeai"
            )

        self.api_key = api_key or os.getenv("GEMINI_API_KEY")
        if not self.api_key:
            raise ValueError(
                "Gemini provider requires an API key. "
                "Set GEMINI_API_KEY or pass api_key explicitly."
            )
        resolved_model = model or GeminiModel.GEMINI_2_5_FLASH.value
        self.model_name = resolved_model
        self._configure_api_key()
        self.client = None
        self.model_config = get_model_config(
            "gemini", self.model_name
        ) or LLMModelConfig(
            provider=LLMProvider.GEMINI,
            model_id=self.model_name,
            display_name=self.model_name,
            supports_json_mode=False,
        )

    def _configure_api_key(self) -> None:
        if GeminiLLMService._configured_key == self.api_key:
            return
        if GeminiLLMService._configured_key is not None:
            logger.warning(
                "Gemini adapter does not support multiple API keys in the same "
                "process. Replacing the previously configured key with a new one."
            )
        genai.configure(api_key=self.api_key)
        GeminiLLMService._configured_key = self.api_key

    def _get_client(self, language: str = "en"):
        if self.client is None or getattr(self, "_client_language", None) != language:
            self.client = genai.GenerativeModel(
                model_name=self.model_name,
                system_instruction=build_system_prompt(language),
            )
            self._client_language = language
        return self.client

    async def generate_response(
        self,
        messages: list[dict[str, str]],
        knowledge_context: str | None = None,
        language: str = "en",
    ) -> dict[str, Any]:
        contents = build_gemini_contents(messages, knowledge_context)

        temperature = (
            1.0
            if self.model_config.requires_temperature_one
            else self.model_config.default_temperature
        )

        async def _generate():
            return await self._get_client(language).generate_content_async(
                contents,
                generation_config={
                    "response_mime_type": "application/json",
                    "temperature": temperature,
                },
            )

        with LLM_REQUEST_DURATION.labels(
            provider="gemini", model=self.model_name
        ).time():
            try:
                response = await asyncio.wait_for(
                    _call_with_retries(
                        _generate,
                        provider="gemini",
                        retryable_exceptions=_GEMINI_RETRYABLE,
                    ),
                    timeout=60,
                )
                LLM_REQUEST_TOTAL.labels(
                    provider="gemini", model=self.model_name, status="success"
                ).inc()
            except Exception:
                LLM_REQUEST_TOTAL.labels(
                    provider="gemini", model=self.model_name, status="error"
                ).inc()
                logger.exception("Gemini adapter failed; returning fallback response.")
                return _fallback_response(language)

        raw_content = response.text or "{}"
        return self._parse_response(raw_content, language=language)
