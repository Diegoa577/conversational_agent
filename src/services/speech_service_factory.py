from __future__ import annotations

import logging

from src.config import constants
from src.services.speech_to_text_service import (
    FasterWhisperSpeechToTextService,
    SpeechToTextService,
)
from src.services.text_to_speech_service import (
    GTTSService,
    PiperTextToSpeechService,
    TextToSpeechService,
)

logger = logging.getLogger(__name__)


def create_speech_to_text_service() -> SpeechToTextService | None:
    """Create the configured STT service, or None if speech is disabled."""
    if not constants.ENABLE_SPEECH:
        return None

    if constants.SPEECH_STT_PROVIDER.lower() != "whisper":
        logger.warning(
            "Unknown STT provider '%s'; falling back to whisper.",
            constants.SPEECH_STT_PROVIDER,
        )

    try:
        return FasterWhisperSpeechToTextService(
            model_size=constants.WHISPER_MODEL_SIZE,
            device=constants.WHISPER_DEVICE,
            compute_type=constants.WHISPER_COMPUTE_TYPE,
        )
    except Exception as exc:
        logger.error("Could not load Whisper STT service: %s", exc)
        return None


def create_text_to_speech_service() -> TextToSpeechService | None:
    """Create the configured TTS service, or None if speech is disabled."""
    if not constants.ENABLE_SPEECH:
        return None

    provider = constants.SPEECH_TTS_PROVIDER.lower()
    logger.info("Creating TTS service with provider '%s'", provider)

    if provider == "gtts":
        try:
            return GTTSService()
        except Exception as exc:
            logger.error("Could not load gTTS service: %s", exc)
            return None

    if provider == "piper":
        try:
            return PiperTextToSpeechService(
                models_dir=constants.SPEECH_MODELS_DIR,
                voice_en=constants.PIPER_VOICE_EN,
                voice_es=constants.PIPER_VOICE_ES,
                output_format=constants.SPEECH_AUDIO_OUTPUT_FORMAT,
            )
        except Exception as exc:
            logger.error("Could not load Piper TTS service: %s", exc)
            return None

    logger.warning(
        "Unknown TTS provider '%s'; falling back to gTTS.",
        constants.SPEECH_TTS_PROVIDER,
    )
    return GTTSService()
