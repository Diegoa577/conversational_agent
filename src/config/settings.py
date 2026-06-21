from functools import lru_cache
from pathlib import Path

from pydantic import SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

from src.config import constants


class Settings(BaseSettings):
    openai_api_key: SecretStr | None = None
    openai_base_url: str | None = None
    kimi_api_key: SecretStr | None = None
    gemini_api_key: SecretStr | None = None
    kimi_base_url: str = constants.KIMI_BASE_URL

    chroma_host: str = "localhost"
    chroma_port: int = 8001
    chroma_collection_name: str = constants.CHROMA_COLLECTION_NAME

    embedding_provider: str = constants.EMBEDDING_PROVIDER
    sentence_transformer_model: str = constants.SENTENCE_TRANSFORMER_MODEL

    enable_rag: bool = constants.ENABLE_RAG
    rag_chunk_size: int = constants.RAG_CHUNK_SIZE
    rag_chunk_overlap: int = constants.RAG_CHUNK_OVERLAP
    rag_score_threshold: float = constants.RAG_SCORE_THRESHOLD
    rag_fallback_language: str = constants.RAG_FALLBACK_LANGUAGE
    rag_timeout_seconds: float = constants.RAG_TIMEOUT_SECONDS

    enable_speech: bool = constants.ENABLE_SPEECH
    speech_timeout_seconds: float = constants.SPEECH_TIMEOUT_SECONDS
    speech_audio_output_format: str = constants.SPEECH_AUDIO_OUTPUT_FORMAT
    speech_stt_provider: str = constants.SPEECH_STT_PROVIDER
    speech_tts_provider: str = constants.SPEECH_TTS_PROVIDER
    whisper_model_size: str = constants.WHISPER_MODEL_SIZE
    whisper_device: str = constants.WHISPER_DEVICE
    whisper_compute_type: str = constants.WHISPER_COMPUTE_TYPE
    speech_models_dir: Path = constants.SPEECH_MODELS_DIR
    piper_voice_en: str = constants.PIPER_VOICE_EN
    piper_voice_es: str = constants.PIPER_VOICE_ES

    log_level: str = "INFO"
    log_format: str = constants.LOG_FORMAT
    otel_exporter_otlp_endpoint: str | None = None
    otel_service_name: str = constants.OTEL_SERVICE_NAME
    otel_traces_exporter: str = constants.OTEL_TRACES_EXPORTER
    otel_log_to_console: bool = constants.OTEL_LOG_TO_CONSOLE
    enable_metrics: bool = constants.ENABLE_METRICS
    metrics_endpoint: str = constants.METRICS_ENDPOINT
    readiness_check_llm_reachability: bool = constants.READINESS_CHECK_LLM_REACHABILITY

    cors_allow_origins: str = "http://localhost:5173,http://localhost:8000"

    data_dir: Path = constants.DATA_DIR
    conversations_dir: Path = data_dir / "conversations"
    extracted_data_dir: Path = data_dir / "extracted"
    knowledge_base_path: Path = data_dir / "knowledge_base.json"

    @field_validator("log_level")
    @classmethod
    def _validate_log_level(cls, value: str) -> str:
        value = value.upper()
        if value not in {"DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"}:
            raise ValueError(f"Invalid LOG_LEVEL '{value}'")
        return value

    @field_validator("log_format")
    @classmethod
    def _validate_log_format(cls, value: str) -> str:
        value = value.lower()
        if value not in {"console", "json"}:
            raise ValueError(f"Invalid LOG_FORMAT '{value}'")
        return value

    @field_validator("embedding_provider")
    @classmethod
    def _validate_embedding_provider(cls, value: str) -> str:
        value = value.lower().strip()
        if value not in {"sentence-transformers"}:
            raise ValueError(f"Invalid EMBEDDING_PROVIDER '{value}'")
        return value

    @field_validator("speech_tts_provider")
    @classmethod
    def _validate_speech_tts_provider(cls, value: str) -> str:
        value = value.lower().strip()
        if value not in {"gtts", "piper"}:
            raise ValueError(f"Invalid SPEECH_TTS_PROVIDER '{value}'")
        return value

    @property
    def available_providers(self) -> list[str]:
        """Return providers whose API key is configured."""
        providers = []
        if self.openai_api_key:
            providers.append("openai")
        if self.kimi_api_key:
            providers.append("kimi")
        if self.gemini_api_key:
            providers.append("gemini")
        return providers

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


@lru_cache
def get_settings() -> Settings:
    return Settings()
