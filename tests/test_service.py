from typing import Any
from uuid import UUID

import pytest

from src.database.json_storage import JsonStorage
from src.domain.exceptions import (
    ConversationNotFoundError,
    ValidationError,
)
from src.models.schemas import ConversationUpdateRequest, SendMessageRequest
from src.repositories.conversation_repository import JsonConversationRepository
from src.repositories.extracted_data_repository import JsonExtractedDataRepository
from src.services.conversation_service import ConversationService
from src.services.llm_service import LLMService


class StubLLMService(LLMService):
    def __init__(self, response: dict[str, Any] | None = None) -> None:
        self.response = response or {
            "reply": "Thanks, noted.",
            "extracted_issue": {
                "order_number": "ORD12345",
                "category": "delivery",
                "description": "Package arrived late.",
                "urgency": "medium",
            },
            "missing_fields": [],
            "summary": {"key_points": ["Late package"], "sentiment": "negative"},
            "is_complete": True,
            "sentiment": "neutral",
        }
        self.last_language: str | None = None

    async def generate_response(
        self,
        messages: list[dict[str, str]],
        knowledge_context: str | None = None,
        language: str = "en",
    ) -> dict[str, Any]:
        self.last_language = language
        self.last_knowledge_context = knowledge_context
        return self.response


@pytest.fixture
def service(tmp_path):
    conversation_storage = JsonStorage(storage_dir=tmp_path / "conversations")
    extracted_data_storage = JsonStorage(storage_dir=tmp_path / "extracted")
    conversation_repo = JsonConversationRepository(storage=conversation_storage)
    extracted_data_repo = JsonExtractedDataRepository(storage=extracted_data_storage)
    return ConversationService(
        conversation_repository=conversation_repo,
        extracted_data_repository=extracted_data_repo,
        llm_service=StubLLMService(),
    )


class TestConversationService:
    def test_create_conversation(self, service):
        dto = service.create_conversation()
        assert dto.id is not None
        assert len(dto.messages) == 0
        assert dto.language == "en"
        assert dto.flags.requires_escalation is False

    async def test_send_message_completes_conversation(self, service):
        conv = service.create_conversation()
        response = await service.send_message(
            conv.id,
            SendMessageRequest(
                content="My package arrived late",
                provider="openai",
                model="gpt-4o-mini",
            ),
        )
        assert response.reply == "Thanks, noted."
        assert response.extracted_issue.order_number == "ORD12345"
        assert response.extracted_issue.category_label == "delivery"
        assert response.extracted_issue.urgency_label == "medium"
        assert response.is_complete
        assert response.sentiment == "neutral"
        assert response.language == "en"
        assert response.requires_escalation is False
        assert response.empathy_message is None

    async def test_send_message_creates_extracted_data(self, service):
        conv = service.create_conversation()
        await service.send_message(
            conv.id,
            SendMessageRequest(
                content="My package arrived late",
                provider="openai",
                model="gpt-4o-mini",
            ),
        )

        extracted = service.extracted_data_repository.get_by_conversation_id(conv.id)
        assert extracted is not None
        assert extracted.conversation_id == conv.id
        assert extracted.order_number == "ORD12345"
        assert extracted.category.value == "delivery"
        assert extracted.urgency.value == "medium"
        assert extracted.sentiment == "negative"

    async def test_send_message_to_unknown_conversation(self, service):
        with pytest.raises(ConversationNotFoundError):
            await service.send_message(
                UUID("12345678-1234-5678-1234-567812345678"),
                SendMessageRequest(
                    content="Hi", provider="openai", model="gpt-4o-mini"
                ),
            )

    async def test_get_conversation(self, service):
        conv = service.create_conversation()
        loaded = service.get_conversation(conv.id)
        assert loaded.id == conv.id

    async def test_get_unknown_conversation(self, service):
        with pytest.raises(ConversationNotFoundError):
            service.get_conversation(UUID("12345678-1234-5678-1234-567812345678"))

    async def test_list_conversations(self, service):
        conv1 = service.create_conversation()
        conv2 = service.create_conversation()

        conversations = service.list_conversations()
        assert len(conversations) == 2
        assert {conv.id for conv in conversations} == {conv1.id, conv2.id}

    async def test_list_conversations_sorted_by_updated_at_desc(self, service):
        conv1 = service.create_conversation()
        conv2 = service.create_conversation()

        # Update the older conversation so its updated_at is newer.
        service.update_conversation(conv1.id, ConversationUpdateRequest(language="es"))

        conversations = service.list_conversations()
        assert conversations[0].id == conv1.id
        assert conversations[1].id == conv2.id

    async def test_update_conversation_language(self, service):
        conv = service.create_conversation()
        updated = service.update_conversation(
            conv.id,
            ConversationUpdateRequest(language="es"),
        )
        assert updated.language == "es"

        loaded = service.get_conversation(conv.id)
        assert loaded.language == "es"

    async def test_update_conversation_flags(self, service):
        conv = service.create_conversation()
        updated = service.update_conversation(
            conv.id,
            ConversationUpdateRequest(
                flags={"requires_escalation": True, "empathy_injected": True}
            ),
        )
        assert updated.flags.requires_escalation is True
        assert updated.flags.empathy_injected is True

    async def test_update_unknown_conversation(self, service):
        with pytest.raises(ConversationNotFoundError):
            service.update_conversation(
                UUID("12345678-1234-5678-1234-567812345678"),
                ConversationUpdateRequest(language="es"),
            )

    async def test_delete_conversation(self, service):
        conv = service.create_conversation()
        service.delete_conversation(conv.id)

        with pytest.raises(ConversationNotFoundError):
            service.get_conversation(conv.id)

    async def test_delete_unknown_conversation(self, service):
        with pytest.raises(ConversationNotFoundError):
            service.delete_conversation(UUID("12345678-1234-5678-1234-567812345678"))

    async def test_send_message_to_completed_conversation_is_rejected(self, service):
        conv = service.create_conversation()
        await service.send_message(
            conv.id,
            SendMessageRequest(
                content="My package arrived late",
                provider="openai",
                model="gpt-4o-mini",
            ),
        )

        with pytest.raises(ValidationError, match="already complete"):
            await service.send_message(
                conv.id,
                SendMessageRequest(
                    content="Another message",
                    provider="openai",
                    model="gpt-4o-mini",
                ),
            )

    async def test_partial_extracted_issue_is_preserved(self, tmp_path):
        conversation_storage = JsonStorage(storage_dir=tmp_path / "conversations")
        extracted_data_storage = JsonStorage(storage_dir=tmp_path / "extracted")
        conversation_repo = JsonConversationRepository(storage=conversation_storage)
        extracted_data_repo = JsonExtractedDataRepository(
            storage=extracted_data_storage
        )
        partial_client = StubLLMService(
            response={
                "reply": "Got the order number.",
                "extracted_issue": {
                    "order_number": "ORD12345",
                    "category": None,
                    "description": None,
                    "urgency": None,
                },
                "missing_fields": ["category", "description", "urgency"],
                "summary": None,
                "is_complete": False,
                "sentiment": "neutral",
            }
        )
        service = ConversationService(
            conversation_repository=conversation_repo,
            extracted_data_repository=extracted_data_repo,
            llm_service=partial_client,
        )
        conv = service.create_conversation()
        response = await service.send_message(
            conv.id,
            SendMessageRequest(
                content="My order is ORD12345", provider="openai", model="gpt-4o-mini"
            ),
        )
        assert response.extracted_issue is not None
        assert response.extracted_issue.order_number == "ORD12345"
        assert response.missing_fields == ["category", "description", "urgency"]
        assert not response.is_complete

        loaded = service.get_conversation(conv.id)
        assert loaded.extracted_issue.order_number == "ORD12345"

    async def test_invalid_extracted_issue_is_ignored(self, tmp_path):
        conversation_storage = JsonStorage(storage_dir=tmp_path / "conversations")
        extracted_data_storage = JsonStorage(storage_dir=tmp_path / "extracted")
        conversation_repo = JsonConversationRepository(storage=conversation_storage)
        extracted_data_repo = JsonExtractedDataRepository(
            storage=extracted_data_storage
        )
        bad_client = StubLLMService(
            response={
                "reply": "Could you clarify?",
                "extracted_issue": {
                    "order_number": "x",
                    "category": "invalid",
                    "description": "short",
                    "urgency": "now",
                },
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
        )
        service = ConversationService(
            conversation_repository=conversation_repo,
            extracted_data_repository=extracted_data_repo,
            llm_service=bad_client,
        )
        conv = service.create_conversation()
        response = await service.send_message(
            conv.id,
            SendMessageRequest(content="bad", provider="openai", model="gpt-4o-mini"),
        )
        assert response.extracted_issue is None
        assert not response.is_complete

    async def test_null_category_in_extracted_issue_is_ignored(self, tmp_path):
        conversation_storage = JsonStorage(storage_dir=tmp_path / "conversations")
        extracted_data_storage = JsonStorage(storage_dir=tmp_path / "extracted")
        conversation_repo = JsonConversationRepository(storage=conversation_storage)
        extracted_data_repo = JsonExtractedDataRepository(
            storage=extracted_data_storage
        )
        partial_client = StubLLMService(
            response={
                "reply": "Could you provide more details?",
                "extracted_issue": {
                    "order_number": None,
                    "category": None,
                    "description": None,
                    "urgency": None,
                },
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
        )
        service = ConversationService(
            conversation_repository=conversation_repo,
            extracted_data_repository=extracted_data_repo,
            llm_service=partial_client,
        )
        conv = service.create_conversation()
        response = await service.send_message(
            conv.id,
            SendMessageRequest(
                content="I have a problem", provider="openai", model="gpt-4o-mini"
            ),
        )
        assert response.extracted_issue is None
        assert not response.is_complete

    async def test_frustrated_sentiment_triggers_escalation_and_empathy(self, tmp_path):
        conversation_storage = JsonStorage(storage_dir=tmp_path / "conversations")
        extracted_data_storage = JsonStorage(storage_dir=tmp_path / "extracted")
        conversation_repo = JsonConversationRepository(storage=conversation_storage)
        extracted_data_repo = JsonExtractedDataRepository(
            storage=extracted_data_storage
        )
        frustrated_client = StubLLMService(
            response={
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
        )
        service = ConversationService(
            conversation_repository=conversation_repo,
            extracted_data_repository=extracted_data_repo,
            llm_service=frustrated_client,
        )
        conv = service.create_conversation()
        response = await service.send_message(
            conv.id,
            SendMessageRequest(
                content="This is ridiculous, I want a refund now!",
                provider="openai",
                model="gpt-4o-mini",
            ),
        )

        assert response.sentiment == "frustrated"
        assert response.requires_escalation is True
        assert response.empathy_message is not None
        assert response.reply.startswith(response.empathy_message)
        assert response.extracted_issue.urgency.value == "high"

        loaded = service.get_conversation(conv.id)
        assert loaded.flags.requires_escalation is True
        assert loaded.extracted_issue is not None
        assert loaded.extracted_issue.urgency.value == "high"

        assistant_messages = [m for m in loaded.messages if m.role == "assistant"]
        assert len(assistant_messages) == 1
        assert assistant_messages[0].empathy_message is not None

        # Verify extracted data repository also stores the raised urgency.
        extracted = service.extracted_data_repository.get_by_conversation_id(conv.id)
        assert extracted is not None
        assert extracted.urgency.value == "high"

    async def test_spanish_message_sets_conversation_language(self, tmp_path):
        conversation_storage = JsonStorage(storage_dir=tmp_path / "conversations")
        extracted_data_storage = JsonStorage(storage_dir=tmp_path / "extracted")
        conversation_repo = JsonConversationRepository(storage=conversation_storage)
        extracted_data_repo = JsonExtractedDataRepository(
            storage=extracted_data_storage
        )
        client = StubLLMService(
            response={
                "reply": "Gracias por la información.",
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
        )
        service = ConversationService(
            conversation_repository=conversation_repo,
            extracted_data_repository=extracted_data_repo,
            llm_service=client,
        )
        conv = service.create_conversation()
        response = await service.send_message(
            conv.id,
            SendMessageRequest(
                content="Mi pedido no ha llegado todavía y estoy muy preocupado",
                provider="openai",
                model="gpt-4o-mini",
            ),
        )

        assert response.language == "es"
        assert client.last_language == "es"

        loaded = service.get_conversation(conv.id)
        assert loaded.language == "es"

    async def test_translated_labels_match_conversation_language(self, tmp_path):
        conversation_storage = JsonStorage(storage_dir=tmp_path / "conversations")
        extracted_data_storage = JsonStorage(storage_dir=tmp_path / "extracted")
        conversation_repo = JsonConversationRepository(storage=conversation_storage)
        extracted_data_repo = JsonExtractedDataRepository(
            storage=extracted_data_storage
        )
        spanish_client = StubLLMService(
            response={
                "reply": "Gracias por la información.",
                "extracted_issue": {
                    "order_number": "ORD12345",
                    "category": "refund",
                    "description": "El producto llegó roto y quiero un reembolso.",
                    "urgency": "high",
                },
                "missing_fields": [],
                "summary": {
                    "key_points": ["Solicitud de reembolso"],
                    "sentiment": "negative",
                },
                "is_complete": True,
                "sentiment": "negative",
            }
        )
        service = ConversationService(
            conversation_repository=conversation_repo,
            extracted_data_repository=extracted_data_repo,
            llm_service=spanish_client,
        )
        conv = service.create_conversation()
        response = await service.send_message(
            conv.id,
            SendMessageRequest(
                content="El producto llegó roto",
                language="es",
                provider="openai",
                model="gpt-4o-mini",
            ),
        )

        assert response.language == "es"
        assert response.extracted_issue.category_label == "reembolso"
        assert response.extracted_issue.urgency_label == "alta"

        loaded = service.get_conversation(conv.id)
        assert loaded.extracted_issue.category_label == "reembolso"
        assert loaded.extracted_issue.urgency_label == "alta"

    async def test_auto_summary_is_translated_to_conversation_language(
        self, tmp_path
    ):
        conversation_storage = JsonStorage(storage_dir=tmp_path / "conversations")
        extracted_data_storage = JsonStorage(storage_dir=tmp_path / "extracted")
        conversation_repo = JsonConversationRepository(storage=conversation_storage)
        extracted_data_repo = JsonExtractedDataRepository(
            storage=extracted_data_storage
        )
        spanish_client = StubLLMService(
            response={
                "reply": "Gracias por la información.",
                "extracted_issue": {
                    "order_number": "ORD12345",
                    "category": "refund",
                    "description": "El producto llegó roto y quiero un reembolso.",
                    "urgency": "high",
                },
                "missing_fields": [],
                "summary": None,
                "is_complete": True,
                "sentiment": "negative",
            }
        )
        service = ConversationService(
            conversation_repository=conversation_repo,
            extracted_data_repository=extracted_data_repo,
            llm_service=spanish_client,
        )
        conv = service.create_conversation()
        response = await service.send_message(
            conv.id,
            SendMessageRequest(
                content="El producto llegó roto",
                language="es",
                provider="openai",
                model="gpt-4o-mini",
            ),
        )

        assert response.is_complete is True
        assert response.summary is not None
        key_points = response.summary.key_points
        assert any("pedido" in point.lower() for point in key_points)
        assert any("categoría" in point.lower() for point in key_points)
        assert any("problema" in point.lower() for point in key_points)

    async def test_explicit_language_override(self, tmp_path):
        conversation_storage = JsonStorage(storage_dir=tmp_path / "conversations")
        extracted_data_storage = JsonStorage(storage_dir=tmp_path / "extracted")
        conversation_repo = JsonConversationRepository(storage=conversation_storage)
        extracted_data_repo = JsonExtractedDataRepository(
            storage=extracted_data_storage
        )
        client = StubLLMService(
            response={
                "reply": "Merci.",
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
        )
        service = ConversationService(
            conversation_repository=conversation_repo,
            extracted_data_repository=extracted_data_repo,
            llm_service=client,
        )
        conv = service.create_conversation()
        response = await service.send_message(
            conv.id,
            SendMessageRequest(
                content="Hello",
                language="es",
                provider="openai",
                model="gpt-4o-mini",
            ),
        )

        assert response.language == "es"
        assert client.last_language == "es"


class MultiTurnLLMService(LLMService):
    """Stub that returns a different response on each call."""

    def __init__(self, responses: list[dict[str, Any]]) -> None:
        self.responses = responses
        self.call_index = 0
        self.last_knowledge_context: str | None = None

    async def generate_response(
        self,
        messages: list[dict[str, str]],
        knowledge_context: str | None = None,
        language: str = "en",
    ) -> dict[str, Any]:
        self.last_knowledge_context = knowledge_context
        response = self.responses[self.call_index]
        self.call_index = (self.call_index + 1) % len(self.responses)
        return response


class StubRagService:
    """Stub RAG service that returns a fixed context string."""

    def __init__(self, context: str) -> None:
        self.context = context
        self.last_query: str | None = None
        self.last_language: str | None = None

    def search(self, query: str, top_k: int = 2, language: str | None = None) -> str:
        self.last_query = query
        self.last_language = language
        return self.context


class TestPartialExtraction:
    async def test_partial_extraction_progresses_across_turns(self, tmp_path):
        conversation_storage = JsonStorage(storage_dir=tmp_path / "conversations")
        extracted_data_storage = JsonStorage(storage_dir=tmp_path / "extracted")
        conversation_repo = JsonConversationRepository(storage=conversation_storage)
        extracted_data_repo = JsonExtractedDataRepository(
            storage=extracted_data_storage
        )
        llm = MultiTurnLLMService(
            responses=[
                {
                    "reply": "Got the order number.",
                    "extracted_issue": {
                        "order_number": "ORD12345",
                        "category": None,
                        "description": None,
                        "urgency": None,
                    },
                    "missing_fields": ["category", "description", "urgency"],
                    "summary": None,
                    "is_complete": False,
                    "sentiment": "neutral",
                },
                {
                    "reply": "Noted the category.",
                    "extracted_issue": {
                        "order_number": None,
                        "category": "delivery",
                        "description": None,
                        "urgency": None,
                    },
                    "missing_fields": ["description", "urgency"],
                    "summary": None,
                    "is_complete": False,
                    "sentiment": "neutral",
                },
                {
                    "reply": "Complete.",
                    "extracted_issue": {
                        "order_number": None,
                        "category": None,
                        "description": "Package arrived late.",
                        "urgency": "high",
                    },
                    "missing_fields": [],
                    "summary": {"key_points": ["Late package"], "sentiment": "negative"},
                    "is_complete": True,
                    "sentiment": "negative",
                },
            ]
        )
        service = ConversationService(
            conversation_repository=conversation_repo,
            extracted_data_repository=extracted_data_repo,
            llm_service=llm,
        )

        conv = service.create_conversation()
        r1 = await service.send_message(
            conv.id,
            SendMessageRequest(
                content="My order is ORD12345", provider="openai", model="gpt-4o-mini"
            ),
        )
        assert r1.extracted_issue.order_number == "ORD12345"
        assert r1.missing_fields == ["category", "description", "urgency"]
        assert not r1.is_complete

        r2 = await service.send_message(
            conv.id,
            SendMessageRequest(
                content="It's a delivery issue", provider="openai", model="gpt-4o-mini"
            ),
        )
        assert r2.extracted_issue.order_number == "ORD12345"
        assert r2.extracted_issue.category_label == "delivery"
        assert r2.missing_fields == ["description", "urgency"]
        assert not r2.is_complete

        r3 = await service.send_message(
            conv.id,
            SendMessageRequest(
                content="Package arrived late, urgent",
                provider="openai",
                model="gpt-4o-mini",
            ),
        )
        assert r3.extracted_issue.order_number == "ORD12345"
        assert r3.extracted_issue.category_label == "delivery"
        assert r3.extracted_issue.description == "Package arrived late."
        assert r3.extracted_issue.urgency_label == "high"
        assert r3.is_complete


class TestRAGIntegration:
    async def test_rag_context_passed_to_llm(self, tmp_path):
        conversation_storage = JsonStorage(storage_dir=tmp_path / "conversations")
        extracted_data_storage = JsonStorage(storage_dir=tmp_path / "extracted")
        conversation_repo = JsonConversationRepository(storage=conversation_storage)
        extracted_data_repo = JsonExtractedDataRepository(
            storage=extracted_data_storage
        )
        llm = StubLLMService()
        rag = StubRagService(context="Source: Refund Policy\nRefunds take 5-10 days.")
        service = ConversationService(
            conversation_repository=conversation_repo,
            extracted_data_repository=extracted_data_repo,
            llm_service=llm,
            rag_service=rag,
        )

        conv = service.create_conversation()
        await service.send_message(
            conv.id,
            SendMessageRequest(
                content="I want a refund", provider="openai", model="gpt-4o-mini"
            ),
        )

        assert rag.last_query == "I want a refund"
        assert rag.last_language == "en"
        assert llm.last_knowledge_context == rag.context


class TestConcurrency:
    async def test_concurrent_messages_do_not_lose_updates(self, tmp_path):
        conversation_storage = JsonStorage(storage_dir=tmp_path / "conversations")
        extracted_data_storage = JsonStorage(storage_dir=tmp_path / "extracted")
        conversation_repo = JsonConversationRepository(storage=conversation_storage)
        extracted_data_repo = JsonExtractedDataRepository(
            storage=extracted_data_storage
        )
        llm = MultiTurnLLMService(
            responses=[
                {
                    "reply": "Acknowledged.",
                    "extracted_issue": None,
                    "missing_fields": ["order_number", "category", "description", "urgency"],
                    "summary": None,
                    "is_complete": False,
                    "sentiment": "neutral",
                }
            ]
        )
        service = ConversationService(
            conversation_repository=conversation_repo,
            extracted_data_repository=extracted_data_repo,
            llm_service=llm,
        )

        conv = service.create_conversation()
        import asyncio

        async def send(content: str) -> None:
            await service.send_message(
                conv.id,
                SendMessageRequest(
                    content=content, provider="openai", model="gpt-4o-mini"
                ),
            )

        await asyncio.gather(
            send("First concurrent message"),
            send("Second concurrent message"),
            send("Third concurrent message"),
        )

        loaded = service.get_conversation(conv.id)
        # User message + 3 assistant replies = 6 messages total.
        assert len(loaded.messages) == 6
