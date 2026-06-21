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


class FakeLLMService(LLMService):
    async def generate_response(self, messages, knowledge_context=None, language="en"):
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


@pytest.fixture
def test_client(tmp_path: Path, monkeypatch):
    conversation_storage = JsonStorage(storage_dir=tmp_path / "conversations")
    extracted_data_storage = JsonStorage(storage_dir=tmp_path / "extracted")
    conversation_repo = JsonConversationRepository(storage=conversation_storage)
    extracted_data_repo = JsonExtractedDataRepository(storage=extracted_data_storage)
    service = ConversationService(
        conversation_repository=conversation_repo,
        extracted_data_repository=extracted_data_repo,
        llm_service=FakeLLMService(),
    )

    def override_get_conversation_service():
        return service

    def override_get_settings():
        return Settings(
            _env_file=None,
            openai_api_key="test-key",
            kimi_api_key="test-key",
            gemini_api_key="test-key",
        )

    from src.api.dependencies import get_conversation_service

    app.dependency_overrides[get_conversation_service] = (
        override_get_conversation_service
    )
    app.dependency_overrides[get_settings] = override_get_settings

    def _fake_create(provider, model, settings):
        if provider == "unknown":
            raise UnknownLLMProviderError(
                f"Unsupported LLM provider '{provider}'."
            )
        return FakeLLMService()

    with patch.object(LLMFactory, "create", side_effect=_fake_create):
        yield TestClient(app)

    app.dependency_overrides.clear()


class TestAPI:
    def test_get_languages(self, test_client):
        response = test_client.get("/languages")
        assert response.status_code == 200
        assert response.json() == ["en", "es"]

    def test_health(self, test_client):
        response = test_client.get("/health")
        assert response.status_code == 200
        assert response.json()["status"] == "ok"

    def test_create_conversation(self, test_client):
        response = test_client.post("/conversations")
        assert response.status_code == 201
        data = response.json()
        assert "id" in data
        assert len(data["messages"]) == 0

    def test_list_conversations(self, test_client):
        create_response = test_client.post("/conversations")
        conversation_id = create_response.json()["id"]

        response = test_client.get("/conversations")
        assert response.status_code == 200
        data = response.json()
        assert len(data) >= 1
        assert any(conv["id"] == conversation_id for conv in data)

    def test_update_conversation(self, test_client):
        create_response = test_client.post("/conversations")
        conversation_id = create_response.json()["id"]

        response = test_client.patch(
            f"/conversations/{conversation_id}",
            json={
                "language": "es",
                "flags": {"requires_escalation": True},
            },
        )
        assert response.status_code == 200
        data = response.json()
        assert data["language"] == "es"
        assert data["flags"]["requires_escalation"] is True

    def test_update_unknown_conversation(self, test_client):
        response = test_client.patch(
            "/conversations/12345678-1234-5678-1234-567812345678",
            json={"language": "es"},
        )
        assert response.status_code == 404

    def test_update_conversation_unsupported_language(self, test_client):
        create_response = test_client.post("/conversations")
        conversation_id = create_response.json()["id"]

        response = test_client.patch(
            f"/conversations/{conversation_id}",
            json={"language": "xx"},
        )
        assert response.status_code == 422

    def test_delete_conversation(self, test_client):
        create_response = test_client.post("/conversations")
        conversation_id = create_response.json()["id"]

        delete_response = test_client.delete(f"/conversations/{conversation_id}")
        assert delete_response.status_code == 204

        get_response = test_client.get(f"/conversations/{conversation_id}")
        assert get_response.status_code == 404

    def test_delete_unknown_conversation(self, test_client):
        response = test_client.delete(
            "/conversations/12345678-1234-5678-1234-567812345678"
        )
        assert response.status_code == 404

    def test_send_and_get_message(self, test_client):
        create_response = test_client.post("/conversations")
        conversation_id = create_response.json()["id"]

        message_response = test_client.post(
            f"/conversations/{conversation_id}/messages",
            json={
                "content": "I want a refund",
                "provider": "openai",
                "model": "gpt-4o-mini",
            },
        )
        assert message_response.status_code == 200
        data = message_response.json()
        assert data["reply"] == "Fake reply"
        assert data["is_complete"] is True
        assert data["extracted_issue"]["order_number"] == "ORD99999"
        assert data["extracted_issue"]["category_label"] == "refund"
        assert data["extracted_issue"]["urgency_label"] == "high"
        assert data["provider"] == "openai"
        assert data["model"] == "gpt-4o-mini"

        get_response = test_client.get(f"/conversations/{conversation_id}")
        assert get_response.status_code == 200
        assert get_response.json()["is_complete"] is True

    def test_empathy_message_persisted_in_history(self, tmp_path: Path, monkeypatch):
        conversation_storage = JsonStorage(storage_dir=tmp_path / "conversations")
        extracted_data_storage = JsonStorage(storage_dir=tmp_path / "extracted")
        conversation_repo = JsonConversationRepository(storage=conversation_storage)
        extracted_data_repo = JsonExtractedDataRepository(
            storage=extracted_data_storage
        )

        class FrustratedFakeLLMService(LLMService):
            async def generate_response(
                self, messages, knowledge_context=None, language="en"
            ):
                return {
                    "reply": "I will check your order now.",
                    "extracted_issue": {
                        "order_number": "ORD99999",
                        "category": "refund",
                        "description": "The item is broken and I need my money back.",
                        "urgency": "medium",
                    },
                    "missing_fields": [],
                    "summary": {
                        "key_points": ["Refund request"],
                        "sentiment": "frustrated",
                    },
                    "is_complete": True,
                    "sentiment": "frustrated",
                }

        frustrated_llm = FrustratedFakeLLMService()
        frustrated_service = ConversationService(
            conversation_repository=conversation_repo,
            extracted_data_repository=extracted_data_repo,
            llm_service=frustrated_llm,
        )

        def fake_create(provider, model, settings):
            return frustrated_llm

        monkeypatch.setattr(LLMFactory, "create", fake_create)

        def override_get_conversation_service():
            return frustrated_service

        original_override = app.dependency_overrides.get(get_conversation_service)
        app.dependency_overrides[get_conversation_service] = (
            override_get_conversation_service
        )
        client = TestClient(app)
        try:
            create_response = client.post("/conversations")
            conversation_id = create_response.json()["id"]

            message_response = client.post(
                f"/conversations/{conversation_id}/messages",
                json={
                    "content": "This is ridiculous, I want a refund now!",
                    "provider": "openai",
                    "model": "gpt-4o-mini",
                },
            )
            assert message_response.status_code == 200
            data = message_response.json()
            assert data["empathy_message"] is not None
            assert data["reply"].startswith(data["empathy_message"])

            get_response = client.get(f"/conversations/{conversation_id}")
            assert get_response.status_code == 200
            assistant_messages = [
                m
                for m in get_response.json()["messages"]
                if m["role"] == "assistant"
            ]
            assert len(assistant_messages) == 1
            assert assistant_messages[0]["empathy_message"] == data["empathy_message"]
        finally:
            if original_override is not None:
                app.dependency_overrides[get_conversation_service] = original_override
            else:
                app.dependency_overrides.pop(get_conversation_service, None)

    def test_send_message_to_unknown_conversation(self, test_client):
        response = test_client.post(
            "/conversations/12345678-1234-5678-1234-567812345678/messages",
            json={"content": "Hi", "provider": "openai", "model": "gpt-4o-mini"},
        )
        assert response.status_code == 404

    def test_get_unknown_conversation(self, test_client):
        response = test_client.get(
            "/conversations/12345678-1234-5678-1234-567812345678"
        )
        assert response.status_code == 404

    def test_validation_empty_message(self, test_client):
        create_response = test_client.post("/conversations")
        conversation_id = create_response.json()["id"]

        response = test_client.post(
            f"/conversations/{conversation_id}/messages",
            json={"content": "", "provider": "openai", "model": "gpt-4o-mini"},
        )
        assert response.status_code == 422

    def test_send_message_with_language_override(self, test_client):
        create_response = test_client.post("/conversations")
        conversation_id = create_response.json()["id"]

        response = test_client.post(
            f"/conversations/{conversation_id}/messages",
            json={
                "content": "Hola",
                "language": "ES",
                "provider": "openai",
                "model": "gpt-4o-mini",
            },
        )
        assert response.status_code == 200
        assert response.json()["language"] == "es"

    def test_send_message_with_unsupported_language(self, test_client):
        create_response = test_client.post("/conversations")
        conversation_id = create_response.json()["id"]

        response = test_client.post(
            f"/conversations/{conversation_id}/messages",
            json={
                "content": "Hi",
                "language": "xx",
                "provider": "openai",
                "model": "gpt-4o-mini",
            },
        )
        assert response.status_code == 422

    def test_send_message_with_content_too_long(self, test_client):
        create_response = test_client.post("/conversations")
        conversation_id = create_response.json()["id"]

        response = test_client.post(
            f"/conversations/{conversation_id}/messages",
            json={
                "content": "x" * 4001,
                "provider": "openai",
                "model": "gpt-4o-mini",
            },
        )
        assert response.status_code == 422

    def test_send_message_requires_provider(self, test_client):
        create_response = test_client.post("/conversations")
        conversation_id = create_response.json()["id"]

        response = test_client.post(
            f"/conversations/{conversation_id}/messages",
            json={"content": "Hi", "model": "gpt-4o-mini"},
        )
        assert response.status_code == 422

    def test_send_message_requires_model(self, test_client):
        create_response = test_client.post("/conversations")
        conversation_id = create_response.json()["id"]

        response = test_client.post(
            f"/conversations/{conversation_id}/messages",
            json={"content": "Hi", "provider": "openai"},
        )
        assert response.status_code == 422

    def test_send_message_unknown_provider(self, test_client):
        create_response = test_client.post("/conversations")
        conversation_id = create_response.json()["id"]

        response = test_client.post(
            f"/conversations/{conversation_id}/messages",
            json={"content": "Hi", "provider": "unknown", "model": "gpt-4o-mini"},
        )
        assert response.status_code == 422

    def test_get_providers_lists_configured_providers(self, test_client):
        response = test_client.get("/providers")
        assert response.status_code == 200
        data = response.json()
        assert "providers" in data
        provider_ids = {p["id"] for p in data["providers"]}
        assert "openai" in provider_ids
        assert "kimi" in provider_ids
        assert "gemini" in provider_ids
        for provider in data["providers"]:
            assert "models" in provider
            assert len(provider["models"]) > 0
            for model in provider["models"]:
                assert "id" in model
                assert "name" in model
