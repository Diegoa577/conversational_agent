import asyncio
import logging
from uuid import UUID

from fastapi import (
    APIRouter,
    Depends,
    File,
    Form,
    HTTPException,
    Query,
    Request,
    UploadFile,
    status,
)

from src.api.dependencies import (
    get_conversation_service,
    get_settings,
    get_voice_conversation_service,
)
from src.api.i18n_helpers import get_request_language
from src.api.rate_limiter import get_rate_limiter
from src.api.routes.speech_routes import _validate_language_hint
from src.api.upload_utils import validate_audio_upload
from src.config.settings import Settings
from src.domain.exceptions import (
    ConversationNotFoundError,
    SpeechProcessingError,
    ValidationError,
)
from src.models.schemas import (
    AudioMessageResponse,
    ConversationSchema,
    ConversationUpdateRequest,
    SendMessageRequest,
    SendMessageResponse,
)
from src.services.conversation_service import ConversationService
from src.services.llm_factory import (
    LLMFactory,
    MissingLLMCredentialError,
    UnknownLLMProviderError,
)
from src.services.voice_conversation_service import VoiceConversationService
from src.utils.i18n import (
    translate_domain_validation_error,
    translate_error_message,
    translate_speech_not_available,
    translate_validation_error,
)

router = APIRouter(prefix="/conversations", tags=["conversations"])
logger = logging.getLogger(__name__)

# Default rate limit for conversation endpoints: 60 requests per minute per IP.
_default_rate_limit = Depends(get_rate_limiter(max_requests=60, window_seconds=60))

# Tighter limit for message sending because it triggers an LLM call.
_message_rate_limit = Depends(get_rate_limiter(max_requests=30, window_seconds=60))


@router.post(
    "",
    status_code=status.HTTP_201_CREATED,
    response_model=ConversationSchema,
    dependencies=[_default_rate_limit],
)
async def create_conversation(
    service: ConversationService = Depends(get_conversation_service),
) -> ConversationSchema:
    return service.create_conversation()


@router.get(
    "",
    response_model=list[ConversationSchema],
    dependencies=[_default_rate_limit],
)
async def list_conversations(
    limit: int = Query(100, ge=1, le=1000),
    offset: int = Query(0, ge=0),
    service: ConversationService = Depends(get_conversation_service),
) -> list[ConversationSchema]:
    return service.list_conversations(limit=limit, offset=offset)


@router.get(
    "/{conversation_id}",
    response_model=ConversationSchema,
    dependencies=[_default_rate_limit],
)
async def get_conversation(
    request: Request,
    conversation_id: UUID,
    service: ConversationService = Depends(get_conversation_service),
) -> ConversationSchema:
    try:
        return service.get_conversation(conversation_id)
    except ConversationNotFoundError as exc:
        language = get_request_language(request)
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=translate_validation_error(
                "conversation_not_found",
                language,
                conversation_id=str(conversation_id),
            ),
        ) from exc


@router.patch(
    "/{conversation_id}",
    response_model=ConversationSchema,
    dependencies=[_default_rate_limit],
)
async def update_conversation(
    request: Request,
    conversation_id: UUID,
    request_payload: ConversationUpdateRequest,
    service: ConversationService = Depends(get_conversation_service),
) -> ConversationSchema:
    try:
        return service.update_conversation(conversation_id, request_payload)
    except ConversationNotFoundError as exc:
        language = get_request_language(request)
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=translate_validation_error(
                "conversation_not_found",
                language,
                conversation_id=str(conversation_id),
            ),
        ) from exc
    except ValidationError as exc:
        language = get_request_language(request)
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=translate_domain_validation_error(
                message=str(exc),
                code=exc.code,
                params=exc.params,
                language=language,
            ),
        ) from exc


@router.delete(
    "/{conversation_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[_default_rate_limit],
)
async def delete_conversation(
    request: Request,
    conversation_id: UUID,
    service: ConversationService = Depends(get_conversation_service),
) -> None:
    try:
        service.delete_conversation(conversation_id)
    except ConversationNotFoundError as exc:
        language = get_request_language(request)
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=translate_validation_error(
                "conversation_not_found",
                language,
                conversation_id=str(conversation_id),
            ),
        ) from exc


@router.post(
    "/{conversation_id}/messages",
    response_model=SendMessageResponse,
    dependencies=[_message_rate_limit],
)
async def send_message(
    request: Request,
    conversation_id: UUID,
    request_payload: SendMessageRequest,
    service: ConversationService = Depends(get_conversation_service),
    settings: Settings = Depends(get_settings),
) -> SendMessageResponse:
    try:
        llm_service = LLMFactory.create(
            provider=request_payload.provider,
            model=request_payload.model,
            settings=settings,
        )
    except UnknownLLMProviderError as exc:
        language = get_request_language(request)
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=translate_validation_error(
                "unknown_provider",
                language,
                provider=request_payload.provider,
            ),
        ) from exc
    except MissingLLMCredentialError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(exc),
        ) from exc

    try:
        return await service.send_message(
            conversation_id,
            request_payload,
            llm_service=llm_service,
        )
    except ConversationNotFoundError as exc:
        language = get_request_language(request)
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=translate_validation_error(
                "conversation_not_found",
                language,
                conversation_id=str(conversation_id),
            ),
        ) from exc
    except ValidationError as exc:
        language = get_request_language(request)
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=translate_domain_validation_error(
                message=str(exc),
                code=exc.code,
                params=exc.params,
                language=language,
            ),
        ) from exc



@router.post(
    "/{conversation_id}/audio-messages",
    response_model=AudioMessageResponse,
    dependencies=[_message_rate_limit],
)
async def send_audio_message(
    request: Request,
    conversation_id: UUID,
    audio: UploadFile = File(..., description="Audio message from the user"),
    provider: str = Form(..., description="LLM provider to use"),
    model: str = Form(..., description="LLM model to use"),
    language: str | None = Form(
        default=None,
        description="Optional ISO 639-1 language code.",
    ),
    synthesize_reply: bool = Form(
        default=True,
        description="Whether to synthesize the assistant reply into audio.",
    ),
    voice_service: VoiceConversationService = Depends(get_voice_conversation_service),
    settings: Settings = Depends(get_settings),
) -> AudioMessageResponse:
    """
    Send an audio message to a conversation.

    The audio is transcribed with Whisper, processed by the LLM, and the reply
    is returned as text plus an optional base64-encoded MP3 audio.
    """
    language = _validate_language_hint(language)
    request_language = get_request_language(request, default=language)

    audio_bytes = await validate_audio_upload(audio, request=request)
    logger.info(
        "Received audio upload: conversation=%s, content_type=%s, bytes=%d",
        conversation_id,
        audio.content_type,
        len(audio_bytes),
    )

    if voice_service.stt_service is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=translate_speech_not_available(request_language),
        )

    try:
        llm_service = LLMFactory.create(
            provider=provider,
            model=model,
            settings=settings,
        )
    except UnknownLLMProviderError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=translate_validation_error(
                "unknown_provider",
                request_language,
                provider=provider,
            ),
        ) from exc
    except MissingLLMCredentialError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=str(exc),
        ) from exc

    try:
        result = await asyncio.wait_for(
            voice_service.send_audio_message(
                conversation_id=conversation_id,
                audio_bytes=audio_bytes,
                provider=provider,
                model=model,
                language=language,
                llm_service=llm_service,
                synthesize_reply=synthesize_reply,
            ),
            timeout=settings.speech_timeout_seconds,
        )
    except asyncio.TimeoutError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=translate_validation_error(
                "audio_processing_failed",
                request_language,
                message=f"timeout after {settings.speech_timeout_seconds}s",
            ),
        ) from exc
    except ConversationNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=translate_validation_error(
                "conversation_not_found",
                request_language,
                conversation_id=str(conversation_id),
            ),
        ) from exc
    except ValidationError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=translate_domain_validation_error(
                message=str(exc),
                code=exc.code,
                params=exc.params,
                language=request_language,
            ),
        ) from exc
    except SpeechProcessingError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=translate_validation_error(
                "audio_processing_failed",
                request_language,
                message=str(exc),
            ),
        ) from exc
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=translate_error_message(str(exc), request_language),
        ) from exc
    except RuntimeError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=translate_validation_error(
                "speech_processing_failed",
                request_language,
                message=str(exc),
            ),
        ) from exc

    return AudioMessageResponse(**result)
