import pytest

from src.domain.entities import Conversation
from src.services.conversation_service import ConversationService
from src.services.speech_to_text_service import MockSpeechToTextService
from src.services.text_to_speech_service import MockTextToSpeechService
from src.services.voice_conversation_service import VoiceConversationService


@pytest.fixture
def voice_service(tmp_path):
    conversation_storage_dir = tmp_path / "conversations"
    extracted_storage_dir = tmp_path / "extracted"
    conversation_storage_dir.mkdir()
    extracted_storage_dir.mkdir()

    from src.database.json_storage import JsonStorage
    from src.repositories.conversation_repository import JsonConversationRepository
    from src.repositories.extracted_data_repository import JsonExtractedDataRepository

    conversation_service = ConversationService(
        conversation_repository=JsonConversationRepository(
            storage=JsonStorage(storage_dir=conversation_storage_dir)
        ),
        extracted_data_repository=JsonExtractedDataRepository(
            storage=JsonStorage(storage_dir=extracted_storage_dir)
        ),
    )

    return VoiceConversationService(
        conversation_service=conversation_service,
        stt_service=MockSpeechToTextService("I need help with order ABC12345"),
        tts_service=MockTextToSpeechService(audio_bytes=b"reply-audio"),
    )


class FakeLLMService:
    async def generate_response(self, messages, knowledge_context=None, language="en"):
        return {
            "reply": "Thank you, I will help you with order ABC12345.",
            "extracted_issue": {
                "order_number": "ABC12345",
                "category": "other",
                "description": "customer needs help with order",
                "urgency": "low",
            },
            "missing_fields": ["category", "description", "urgency"],
            "summary": None,
            "is_complete": False,
            "sentiment": "neutral",
        }


async def test_send_audio_message_transcribes_and_replies(voice_service):
    conversation = Conversation()
    voice_service.conversation_service.conversation_repository.save(conversation)

    result = await voice_service.send_audio_message(
        conversation_id=conversation.id,
        audio_bytes=b"fake-audio",
        provider="openai",
        model="gpt-4o-mini",
        language=None,
        llm_service=FakeLLMService(),
        synthesize_reply=True,
    )

    assert result["transcription"] == "I need help with order ABC12345"
    assert "Thank you" in result["reply"]
    assert result["reply_audio"] is not None
    assert result["extracted_issue"]["order_number"] == "ABC12345"


async def test_send_audio_message_without_synthesis(voice_service):
    conversation = Conversation()
    voice_service.conversation_service.conversation_repository.save(conversation)

    result = await voice_service.send_audio_message(
        conversation_id=conversation.id,
        audio_bytes=b"fake-audio",
        provider="openai",
        model="gpt-4o-mini",
        language=None,
        llm_service=FakeLLMService(),
        synthesize_reply=False,
    )

    assert result["reply_audio"] is None


async def test_send_audio_message_requires_stt(voice_service):
    conversation = Conversation()
    voice_service.conversation_service.conversation_repository.save(conversation)
    voice_service.stt_service = None

    with pytest.raises(RuntimeError):
        await voice_service.send_audio_message(
            conversation_id=conversation.id,
            audio_bytes=b"fake-audio",
            provider="openai",
            model="gpt-4o-mini",
            language=None,
            llm_service=FakeLLMService(),
        )


class FakeSpanishLLMService:
    async def generate_response(self, messages, knowledge_context=None, language="en"):
        return {
            "reply": "Gracias, te ayudaré con el pedido ABC12345.",
            "extracted_issue": None,
            "missing_fields": ["order_number", "category", "description", "urgency"],
            "summary": None,
            "is_complete": False,
            "sentiment": "neutral",
        }


async def test_send_audio_message_uses_detected_reply_language(voice_service):
    captured: dict[str, object] = {}

    class CapturingTTSService:
        async def synthesize(self, text: str, language: str) -> bytes:
            captured["text"] = text
            captured["language"] = language
            return b"reply-audio"

    conversation = Conversation()
    voice_service.conversation_service.conversation_repository.save(conversation)
    voice_service.tts_service = CapturingTTSService()

    await voice_service.send_audio_message(
        conversation_id=conversation.id,
        audio_bytes=b"fake-audio",
        provider="openai",
        model="gpt-4o-mini",
        language=None,
        llm_service=FakeSpanishLLMService(),
        synthesize_reply=True,
    )

    assert captured.get("language") == "es"
