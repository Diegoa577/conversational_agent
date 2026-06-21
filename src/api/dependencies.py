from functools import lru_cache

from src.config import constants
from src.config.settings import get_settings
from src.database.json_storage import JsonStorage
from src.repositories.conversation_repository import (
    ConversationRepository,
    JsonConversationRepository,
)
from src.repositories.extracted_data_repository import (
    ExtractedDataRepository,
    JsonExtractedDataRepository,
)
from src.services.conversation_service import ConversationService
from src.services.rag_service import RagService
from src.services.speech_service_factory import (
    create_speech_to_text_service,
    create_text_to_speech_service,
)
from src.services.speech_to_text_service import SpeechToTextService
from src.services.text_to_speech_service import TextToSpeechService
from src.services.voice_conversation_service import VoiceConversationService


@lru_cache
def get_speech_to_text_service() -> SpeechToTextService | None:
    return create_speech_to_text_service()


@lru_cache
def get_text_to_speech_service() -> TextToSpeechService | None:
    return create_text_to_speech_service()


@lru_cache
def get_voice_conversation_service() -> VoiceConversationService:
    return VoiceConversationService(
        conversation_service=get_conversation_service(),
        stt_service=get_speech_to_text_service(),
        tts_service=get_text_to_speech_service(),
    )


@lru_cache
def get_conversation_service() -> ConversationService:
    settings = get_settings()
    conversation_storage = JsonStorage(storage_dir=settings.conversations_dir)
    extracted_data_storage = JsonStorage(storage_dir=settings.extracted_data_dir)

    conversation_repository: ConversationRepository = JsonConversationRepository(
        storage=conversation_storage
    )
    extracted_data_repository: ExtractedDataRepository = JsonExtractedDataRepository(
        storage=extracted_data_storage
    )

    rag_service = None
    if constants.ENABLE_RAG:
        rag_service = RagService(settings=settings)

    return ConversationService(
        conversation_repository=conversation_repository,
        extracted_data_repository=extracted_data_repository,
        llm_service=None,
        rag_service=rag_service,
        settings=settings,
    )
