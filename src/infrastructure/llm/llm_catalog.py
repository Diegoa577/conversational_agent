from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Any, TypeAlias


class LLMProvider(str, Enum):
    """Supported LLM providers."""

    OPENAI = "openai"
    KIMI = "kimi"
    GEMINI = "gemini"


class OpenAIModel(str, Enum):
    """OpenAI model identifiers."""

    GPT_5_4 = "gpt-5.4"
    GPT_5_4_MINI = "gpt-5.4-mini"


class KimiModel(str, Enum):
    """Moonshot Kimi model identifiers."""

    K2_5 = "kimi-k2.5"
    K2_6 = "kimi-k2.6"
    K2_7 = "kimi-k2.7"


class GeminiModel(str, Enum):
    """Google Gemini model identifiers."""

    GEMINI_3_0_FLASH = "gemini-3-flash-preview"
    GEMINI_3_5_FLASH = "gemini-3.5-flash"
    GEMINI_2_5_FLASH = "gemini-2.5-flash"


SupportedModel: TypeAlias = OpenAIModel | KimiModel | GeminiModel


@dataclass(frozen=True)
class LLMModelConfig:
    """Immutable configuration for an LLM model.

    Captures provider-specific generation behavior so adapters can apply the
    right parameters without hard-coding assumptions in the service classes.

    ``model`` is optional and used for catalogued models that have a matching
    enum member. ``model_id`` is the actual string sent to the provider API
    and is always present, which keeps the config flexible for provider-specific
    or preview model IDs that are not yet in the enum catalog.
    """

    provider: LLMProvider
    model_id: str
    display_name: str
    model: SupportedModel | None = None
    default_temperature: float = 0.3
    default_top_p: float | None = None
    supports_json_mode: bool = True
    requires_temperature_one: bool = False
    extra_params: dict[str, Any] | None = None

    def get_generation_kwargs(self) -> dict[str, Any]:
        """Return the extra kwargs to pass to the chat completion call."""
        kwargs: dict[str, Any] = {
            "temperature": (
                1.0 if self.requires_temperature_one else self.default_temperature
            ),
        }
        if self.default_top_p is not None:
            kwargs["top_p"] = self.default_top_p
        if self.supports_json_mode:
            kwargs["response_format"] = {"type": "json_object"}
        if self.extra_params:
            kwargs.update(self.extra_params)
        return kwargs


SUPPORTED_MODELS: list[LLMModelConfig] = [
    LLMModelConfig(
        provider=LLMProvider.OPENAI,
        model_id=OpenAIModel.GPT_5_4_MINI.value,
        model=OpenAIModel.GPT_5_4_MINI,
        display_name="GPT-5.4 mini",
    ),
    LLMModelConfig(
        provider=LLMProvider.OPENAI,
        model_id=OpenAIModel.GPT_5_4.value,
        model=OpenAIModel.GPT_5_4,
        display_name="GPT-5.4",
    ),
    LLMModelConfig(
        provider=LLMProvider.KIMI,
        model_id=KimiModel.K2_6.value,
        model=KimiModel.K2_6,
        display_name="Kimi K2.6",
        default_temperature=0.6,
        default_top_p=0.95,
        supports_json_mode=True,
        extra_params={
            "max_tokens": 8192,
            "extra_body": {"thinking": {"type": "disabled"}},
        },
    ),
    LLMModelConfig(
        provider=LLMProvider.KIMI,
        model_id=KimiModel.K2_5.value,
        model=KimiModel.K2_5,
        display_name="Kimi K2.5",
        default_temperature=0.6,
        default_top_p=0.95,
        supports_json_mode=True,
        extra_params={
            "max_tokens": 8192,
            "extra_body": {"thinking": {"type": "disabled"}},
        },
    ),
    LLMModelConfig(
        provider=LLMProvider.GEMINI,
        model_id=GeminiModel.GEMINI_3_5_FLASH.value,
        model=GeminiModel.GEMINI_3_5_FLASH,
        display_name="Gemini 3.5 Flash",
        supports_json_mode=False,
    ),
    LLMModelConfig(
        provider=LLMProvider.GEMINI,
        model_id=GeminiModel.GEMINI_3_0_FLASH.value,
        model=GeminiModel.GEMINI_3_0_FLASH,
        display_name="Gemini 3.0 Flash",
        supports_json_mode=False,
    ),
    LLMModelConfig(
        provider=LLMProvider.GEMINI,
        model_id=GeminiModel.GEMINI_2_5_FLASH.value,
        model=GeminiModel.GEMINI_2_5_FLASH,
        display_name="Gemini 2.5 Flash",
        supports_json_mode=False,
    ),
]

_MODEL_CONFIG_BY_KEY: dict[tuple[str, str], LLMModelConfig] = {
    (cfg.provider.value, cfg.model_id): cfg for cfg in SUPPORTED_MODELS
}

MODEL_IDS_BY_PROVIDER: dict[str, list[str]] = {}
for _model in SUPPORTED_MODELS:
    MODEL_IDS_BY_PROVIDER.setdefault(_model.provider.value, []).append(_model.model_id)


def get_model_config(provider: str, model_id: str) -> LLMModelConfig | None:
    """Return the registered config matching provider + model_id, if any."""
    return _MODEL_CONFIG_BY_KEY.get((provider, model_id))


def get_default_model_config(provider: str) -> LLMModelConfig | None:
    """Return the first registered config for a provider."""
    ids = MODEL_IDS_BY_PROVIDER.get(provider)
    if not ids:
        return None
    return get_model_config(provider, ids[0])


def get_models_for_provider(provider: str) -> list[LLMModelConfig]:
    """Return all registered model configs for a provider."""
    return [cfg for cfg in SUPPORTED_MODELS if cfg.provider.value == provider]
