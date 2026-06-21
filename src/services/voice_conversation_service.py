from __future__ import annotations

import base64
import logging
from typing import Any
from uuid import UUID

from src.models.schemas import SendMessageRequest
from src.services.conversation_service import ConversationService
from src.services.llm_service import LLMService
from src.services.speech_to_text_service import SpeechToTextService
from src.services.text_to_speech_service import TextToSpeechService
from src.utils.i18n import detect_language, translate_empty_transcription
from src.utils.tracing import get_tracer

logger = logging.getLogger(__name__)
tracer = get_tracer(__name__)


class VoiceConversationService:
    """
    Bridge between audio I/O and the text-based ConversationService.

    Responsibilities:
    1. Transcribe incoming audio to text.
    2. Delegate the text message to ConversationService.
    3. Optionally synthesize the assistant reply into audio.

    This keeps ConversationService free of speech concerns.
    """

    def __init__(
        self,
        conversation_service: ConversationService,
        stt_service: SpeechToTextService | None,
        tts_service: TextToSpeechService | None,
    ) -> None:
        self.conversation_service = conversation_service
        self.stt_service = stt_service
        self.tts_service = tts_service

    async def send_audio_message(
        self,
        conversation_id: UUID,
        audio_bytes: bytes,
        provider: str,
        model: str,
        language: str | None,
        llm_service: LLMService,
        synthesize_reply: bool = True,
    ) -> dict[str, Any]:
        """
        Handle an audio user message end-to-end.

        Returns a dict that extends SendMessageResponse with:
        - transcription: str
        - reply_audio: str | None (base64 MP3 when synthesize_reply=True)
        """
        with tracer.start_as_current_span("voice.send_audio_message") as span:
            span.set_attribute("voice.conversation_id", str(conversation_id))
            span.set_attribute("voice.provider", provider)
            span.set_attribute("voice.model", model)
            span.set_attribute("voice.language", language or "unknown")
            return await self._send_audio_message(
                conversation_id,
                audio_bytes,
                provider,
                model,
                language,
                llm_service,
                synthesize_reply,
            )

    async def _send_audio_message(
        self,
        conversation_id: UUID,
        audio_bytes: bytes,
        provider: str,
        model: str,
        language: str | None,
        llm_service: LLMService,
        synthesize_reply: bool = True,
    ) -> dict[str, Any]:
        if self.stt_service is None:
            raise RuntimeError("Speech-to-text is not available")

        logger.info(
            "Processing audio message: conversation=%s, bytes=%d, language=%s",
            conversation_id,
            len(audio_bytes),
            language,
        )

        transcription_result = await self.stt_service.transcribe(
            audio_bytes,
            language=language,
        )
        transcript = transcription_result["text"]

        if not transcript:
            logger.warning(
                "Empty transcription for conversation=%s (confidence=%.3f, language=%s)",
                conversation_id,
                transcription_result.get("confidence", 0.0),
                transcription_result.get("language", "unknown"),
            )
            raise ValueError(translate_empty_transcription(language or "en"))

        text_request = SendMessageRequest(
            content=transcript,
            provider=provider,
            model=model,
            language=language,
        )
        response = await self.conversation_service.send_message(
            conversation_id,
            text_request,
            llm_service=llm_service,
        )

        reply_audio_b64: str | None = None
        if synthesize_reply and self.tts_service is not None:
            # Synthesize using the actual language of the assistant reply,
            # falling back to the conversation language if detection fails.
            tts_language = detect_language(response.reply) or response.language
            audio_bytes_reply = await self.tts_service.synthesize(
                response.reply,
                language=tts_language,
            )
            reply_audio_b64 = base64.b64encode(audio_bytes_reply).decode("utf-8")

        # Convert the Pydantic response to a dict so we can inject speech fields.
        result = response.model_dump()
        result["transcription"] = transcript
        result["reply_audio"] = reply_audio_b64
        return result
