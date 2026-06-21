import time
from pathlib import Path
from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient

from src.api.dependencies import get_conversation_service
from src.config.settings import Settings, get_settings
from src.database.json_storage import JsonStorage
from src.main import app
from src.repositories.conversation_repository import JsonConversationRepository
from src.repositories.extracted_data_repository import JsonExtractedDataRepository
from src.services.conversation_service import ConversationService
from src.services.llm_factory import LLMFactory, UnknownLLMProviderError
from src.services.llm_service import LLMService
from src.utils.metrics import LLM_REQUEST_DURATION, LLM_REQUEST_TOTAL


class FakeLLMService(LLMService):
    async def generate_response(self, messages, knowledge_context=None, language="en"):
        start = time.perf_counter()
        try:
            return {
                "reply": "Fake reply",
                "extracted_issue": {
                    "order_number": "ORD99999",
                    "category": "refund",
                    "description": "I want a refund because the item is defective.",
                    "urgency": "high",
                },
                "missing_fields": [],
                "summary": {"key_points": ["Refund request"], "sentiment": "negative"},
                "is_complete": True,
                "sentiment": "negative",
            }
        finally:
            duration = time.perf_counter() - start
            LLM_REQUEST_DURATION.labels(
                provider="openai", model="gpt-4o-mini"
            ).observe(duration)
            LLM_REQUEST_TOTAL.labels(
                provider="openai", model="gpt-4o-mini", status="success"
            ).inc()


@pytest.fixture
def test_client(tmp_path: Path, monkeypatch):
    # Avoid starting an OTLP exporter during tests and skip Chroma readiness.
    monkeypatch.setattr("src.main.configure_tracing", lambda settings: None)

    def override_get_settings():
        return Settings(
            _env_file=None,
            data_dir=tmp_path,
            openai_api_key="test-key",
            kimi_api_key="test-key",
            gemini_api_key="test-key",
            enable_rag=False,
        )

    def override_get_conversation_service():
        settings = override_get_settings()
        conversation_storage = JsonStorage(storage_dir=settings.conversations_dir)
        extracted_data_storage = JsonStorage(storage_dir=settings.extracted_data_dir)
        conversation_repo = JsonConversationRepository(storage=conversation_storage)
        extracted_data_repo = JsonExtractedDataRepository(storage=extracted_data_storage)
        return ConversationService(
            conversation_repository=conversation_repo,
            extracted_data_repository=extracted_data_repo,
            llm_service=FakeLLMService(),
        )

    app.dependency_overrides[get_settings] = override_get_settings
    app.dependency_overrides[get_conversation_service] = override_get_conversation_service

    def _fake_create(provider, model, settings):  # noqa: ARG001
        if provider == "unknown":
            raise UnknownLLMProviderError(
                f"Unsupported LLM provider '{provider}'."
            )
        return FakeLLMService()

    with patch.object(LLMFactory, "create", side_effect=_fake_create):
        with TestClient(app) as client:
            yield client

    app.dependency_overrides.clear()


class TestObservability:
    def test_health(self, test_client):
        response = test_client.get("/health")
        assert response.status_code == 200
        assert response.json()["status"] == "ok"

    def test_ready(self, test_client):
        response = test_client.get("/ready")
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "ready"
        assert data["checks"]["data"]["status"] == "ok"
        assert data["checks"]["chroma"]["status"] == "skipped"
        for provider in ("openai", "kimi", "gemini"):
            assert data["checks"]["llm_providers"][provider]["status"] == "ok"

    def test_ready_degraded_without_providers(self, tmp_path: Path, monkeypatch):
        monkeypatch.setattr("src.main.configure_tracing", lambda settings: None)

        def override_get_settings():
            return Settings(
                _env_file=None,
                data_dir=tmp_path,
                enable_rag=False,
            )

        app.dependency_overrides[get_settings] = override_get_settings
        with TestClient(app) as client:
            response = client.get("/ready")
            # Orchestrators expect 5xx when the app is not fully ready.
            assert response.status_code == 503
            assert response.json()["status"] == "degraded"
        app.dependency_overrides.clear()

    def test_metrics_endpoint(self, test_client):
        # Trigger at least one request so RED metrics are populated.
        test_client.get("/health")
        response = test_client.get("/metrics")
        assert response.status_code == 200
        payload = response.text
        assert "http_request_duration_seconds" in payload
        assert "app_info" in payload

    def test_metrics_includes_llm_domain_metrics(self, test_client):
        create_response = test_client.post("/conversations")
        conversation_id = create_response.json()["id"]

        test_client.post(
            f"/conversations/{conversation_id}/messages",
            json={
                "content": "I want a refund",
                "provider": "openai",
                "model": "gpt-4o-mini",
            },
        )

        response = test_client.get("/metrics")
        assert response.status_code == 200
        payload = response.text
        assert "llm_request_total" in payload
        assert "llm_request_duration_seconds" in payload
        assert 'provider="openai"' in payload

    def test_openapi_docs(self, test_client):
        response = test_client.get("/docs")
        assert response.status_code == 200
        assert "text/html" in response.headers["content-type"]

    def test_openapi_json(self, test_client):
        response = test_client.get("/openapi.json")
        assert response.status_code == 200
        data = response.json()
        assert data["info"]["title"] == "Conversational Customer Support Agent"
        assert "/health" in data["paths"]
        assert "/ready" in data["paths"]
        assert "/metrics" in data["paths"]

    def test_request_id_header(self, test_client):
        response = test_client.get("/health")
        assert response.status_code == 200
        assert "X-Request-ID" in response.headers

    def test_request_id_propagation(self, test_client):
        request_id = "test-request-123"
        response = test_client.get(
            "/health", headers={"X-Request-ID": request_id}
        )
        assert response.headers["X-Request-ID"] == request_id
