from src.api import dependencies
from src.config.settings import Settings
from src.services.rag_service import RagService


def test_conversation_service_without_rag(monkeypatch):
    monkeypatch.setattr("src.config.constants.ENABLE_RAG", False)
    dependencies.get_conversation_service.cache_clear()

    try:
        service = dependencies.get_conversation_service()
        assert service.rag_service is None
    finally:
        dependencies.get_conversation_service.cache_clear()


def test_conversation_service_with_rag():
    settings = Settings(
        _env_file=None,
        openai_api_key="test-key",
    )
    original_settings = dependencies.get_settings

    def override_settings():
        return settings

    dependencies.get_settings = override_settings
    dependencies.get_conversation_service.cache_clear()

    try:
        service = dependencies.get_conversation_service()
        assert service.rag_service is not None
        assert isinstance(service.rag_service, RagService)
    finally:
        dependencies.get_settings = original_settings
        dependencies.get_conversation_service.cache_clear()
