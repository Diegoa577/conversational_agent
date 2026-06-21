from __future__ import annotations

import asyncio
import logging

from fastapi import (
    APIRouter,
    Depends,
    File,
    Form,
    HTTPException,
    Request,
    UploadFile,
    status,
)
from fastapi.responses import Response

from src.api.i18n_helpers import get_request_language
from src.api.rate_limiter import get_rate_limiter
from src.api.upload_utils import validate_audio_upload
from src.config.settings import Settings, get_settings
from src.domain.exceptions import SpeechProcessingError
from src.models.schemas import SynthesisRequest, TranscriptionResponse
from src.services.speech_to_text_service import SpeechToTextService
from src.services.text_to_speech_service import TextToSpeechService
from src.utils.i18n import (
    SUPPORTED_LANGUAGES,
    detect_language,
    translate_error_message,
    translate_speech_not_available,
    translate_tts_not_available,
    translate_unsupported_language,
    translate_validation_error,
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/speech", tags=["speech"])

# Audio endpoints are expensive; apply the same tight rate limit as text messages.
_speech_rate_limit = Depends(get_rate_limiter(max_requests=30, window_seconds=60))


def _validate_language_hint(language: str | None) -> str | None:
    """Return a normalized language code or raise 422 for unsupported codes."""
    if language is None:
        return None
    code = language.lower().strip()
    if code not in SUPPORTED_LANGUAGES:
        # Language hint errors are shown before we know the request language,
        # so we default to English here; the frontend can override if needed.
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=translate_unsupported_language(
                value=language,
                language="en",
                supported=SUPPORTED_LANGUAGES,
            ),
        )
    return code


def _get_stt_or_503(language: str = "en") -> SpeechToTextService:
    """Return the STT service or raise 503 if speech is disabled/unavailable."""
    from src.api.dependencies import get_speech_to_text_service

    stt = get_speech_to_text_service()
    if stt is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=translate_speech_not_available(language),
        )
    return stt


def _get_tts_or_503(language: str = "en") -> TextToSpeechService:
    """Return the TTS service or raise 503 if speech is disabled/unavailable."""
    from src.api.dependencies import get_text_to_speech_service

    tts = get_text_to_speech_service()
    if tts is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=translate_tts_not_available(language),
        )
    return tts


def _synthesis_media_type_and_filename(settings: Settings) -> tuple[str, str]:
    """Return the correct media type and filename for the configured output format."""
    output_format = settings.speech_audio_output_format.lower()
    if output_format == "wav":
        return "audio/wav", "speech.wav"
    return "audio/mpeg", "speech.mp3"


@router.post(
    "/transcribe",
    response_model=TranscriptionResponse,
    dependencies=[_speech_rate_limit],
)
async def transcribe_audio(
    request: Request,
    audio: UploadFile = File(..., description="Audio file to transcribe"),
    language: str | None = Form(
        default=None,
        description="Optional ISO 639-1 language hint.",
    ),
    settings: Settings = Depends(get_settings),
) -> TranscriptionResponse:
    """Transcribe an audio file to text using the local Whisper model."""
    language = _validate_language_hint(language)
    request_language = get_request_language(request, default=language)
    stt = _get_stt_or_503(language=request_language)

    audio_bytes = await validate_audio_upload(audio, request=request)

    try:
        result = await asyncio.wait_for(
            stt.transcribe(audio_bytes, language=language),
            timeout=settings.speech_timeout_seconds,
        )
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
    except asyncio.TimeoutError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=translate_validation_error(
                "audio_processing_failed",
                request_language,
                message=f"timeout after {settings.speech_timeout_seconds}s",
            ),
        ) from exc
    except RuntimeError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=translate_validation_error(
                "audio_processing_failed",
                request_language,
                message=str(exc),
            ),
        ) from exc

    return TranscriptionResponse(
        text=result.get("text", ""),
        language=result.get("language", language or "en"),
        confidence=result.get("confidence", 0.0),
    )


@router.post(
    "/synthesize",
    responses={
        200: {
            "content": {
                "audio/mpeg": {},
                "audio/wav": {},
            }
        }
    },
    dependencies=[_speech_rate_limit],
)
async def synthesize_speech(
    request: Request,
    request_payload: SynthesisRequest,
    settings: Settings = Depends(get_settings),
) -> Response:
    """Synthesize text into an audio file using the configured TTS provider."""
    request_language = get_request_language(request, default=request_payload.language)
    tts = _get_tts_or_503(language=request_language)

    # Use the actual language of the text for TTS. This prevents mismatches
    # where the conversation language metadata differs from the response text
    # (e.g. English text synthesized with a Spanish voice).
    synthesis_language = detect_language(request_payload.text) or request_payload.language or "en"
    logger.info(
        "Synthesis request: requested_language=%s detected_language=%s",
        request_payload.language,
        synthesis_language,
    )

    media_type, filename = _synthesis_media_type_and_filename(settings)

    try:
        audio_bytes = await asyncio.wait_for(
            tts.synthesize(
                request_payload.text,
                language=synthesis_language,
            ),
            timeout=settings.speech_timeout_seconds,
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=translate_error_message(str(exc), request_language),
        ) from exc
    except asyncio.TimeoutError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=translate_validation_error(
                "audio_processing_failed",
                request_language,
                message=f"timeout after {settings.speech_timeout_seconds}s",
            ),
        ) from exc
    except RuntimeError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=translate_validation_error(
                "audio_processing_failed",
                request_language,
                message=str(exc),
            ),
        ) from exc

    return Response(
        content=audio_bytes,
        media_type=media_type,
        headers={
            "Content-Disposition": f"attachment; filename={filename}",
        },
    )
