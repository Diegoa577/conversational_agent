from src.infrastructure.llm.llm_catalog import (
    SUPPORTED_MODELS,
    GeminiModel,
    KimiModel,
    LLMModelConfig,
    LLMProvider,
    OpenAIModel,
    get_default_model_config,
    get_model_config,
)


class TestProviderEnums:
    def test_provider_values(self):
        assert LLMProvider.OPENAI.value == "openai"
        assert LLMProvider.KIMI.value == "kimi"
        assert LLMProvider.GEMINI.value == "gemini"


class TestModelEnums:
    def test_openai_model_values(self):
        assert OpenAIModel.GPT_5_4.value == "gpt-5.4"
        assert OpenAIModel.GPT_5_4_MINI.value == "gpt-5.4-mini"

    def test_kimi_model_values(self):
        assert KimiModel.K2_5.value == "kimi-k2.5"
        assert KimiModel.K2_6.value == "kimi-k2.6"

    def test_gemini_model_values(self):
        assert GeminiModel.GEMINI_3_5_FLASH.value == "gemini-3.5-flash"
        assert GeminiModel.GEMINI_2_5_FLASH.value == "gemini-2.5-flash"


class TestSupportedModelsRegistry:
    def test_registry_is_not_empty(self):
        assert len(SUPPORTED_MODELS) > 0

    def test_every_entry_has_required_fields(self):
        for config in SUPPORTED_MODELS:
            assert config.provider in LLMProvider
            assert config.model_id
            assert config.display_name

    def test_model_id_matches_enum_when_model_is_set(self):
        for config in SUPPORTED_MODELS:
            if config.model is not None:
                assert config.model_id == config.model.value

    def test_no_duplicate_provider_model_pairs(self):
        keys = [(cfg.provider.value, cfg.model_id) for cfg in SUPPORTED_MODELS]
        assert len(keys) == len(set(keys))


class TestModelConfigLookup:
    def test_get_model_config_finds_catalogued_model(self):
        config = get_model_config("kimi", "kimi-k2.6")
        assert config is not None
        assert config.provider == LLMProvider.KIMI
        assert config.model == KimiModel.K2_6
        assert config.supports_json_mode is True
        assert config.extra_params == {
            "max_tokens": 8192,
            "extra_body": {"thinking": {"type": "disabled"}},
        }
        assert config.default_top_p == 0.95

    def test_get_model_config_returns_none_for_unknown_model(self):
        assert get_model_config("kimi", "nonexistent-model") is None

    def test_get_model_config_returns_none_for_unknown_provider(self):
        assert get_model_config("deepseek", "deepseek-chat") is None

    def test_get_default_model_config_returns_first_for_provider(self):
        default = get_default_model_config("openai")
        assert default is not None
        assert default.provider == LLMProvider.OPENAI
        assert default == SUPPORTED_MODELS[0]

    def test_get_default_model_config_returns_none_for_unknown_provider(self):
        assert get_default_model_config("unknown") is None


class TestLLMModelConfigGenerationKwargs:
    def test_default_generation_kwargs(self):
        config = LLMModelConfig(
            provider=LLMProvider.OPENAI,
            model_id="gpt-test",
            display_name="Test",
        )
        kwargs = config.get_generation_kwargs()
        assert kwargs["temperature"] == 0.3
        assert kwargs["response_format"] == {"type": "json_object"}

    def test_kimi_generation_kwargs(self):
        config = get_model_config("kimi", "kimi-k2.6")
        assert config is not None
        kwargs = config.get_generation_kwargs()
        assert kwargs["temperature"] == 0.6
        assert kwargs["top_p"] == 0.95
        assert kwargs["max_tokens"] == 8192
        assert kwargs["response_format"] == {"type": "json_object"}
        assert kwargs["extra_body"] == {"thinking": {"type": "disabled"}}

    def test_json_mode_can_be_disabled(self):
        config = LLMModelConfig(
            provider=LLMProvider.GEMINI,
            model_id="gemini-test",
            display_name="Test",
            supports_json_mode=False,
        )
        kwargs = config.get_generation_kwargs()
        assert "response_format" not in kwargs
