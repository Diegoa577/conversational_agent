#!/usr/bin/env python3
"""Pre-download local speech models (Whisper + optional Piper voices)."""

from __future__ import annotations

import argparse
import logging

from src.config.settings import Settings
from src.services.text_to_speech_service import PiperTextToSpeechService

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


def download_whisper_model(model_size: str, device: str, compute_type: str) -> None:
    """Trigger faster-whisper model download by instantiating the model."""
    from faster_whisper import WhisperModel

    logger.info("Downloading Whisper model '%s'...", model_size)
    WhisperModel(model_size, device=device, compute_type=compute_type)
    logger.info("Whisper model '%s' is ready.", model_size)


def download_piper_voices(
    models_dir,
    voice_en: str,
    voice_es: str,
) -> None:
    """Download Piper voice model and config files if missing."""
    service = PiperTextToSpeechService(
        models_dir=models_dir,
        voice_en=voice_en,
        voice_es=voice_es,
        output_format="mp3",
    )
    for voice_name in {voice_en, voice_es}:
        logger.info("Ensuring Piper voice '%s' is downloaded...", voice_name)
        service._ensure_voice(voice_name)
    logger.info("Piper voices are ready.")


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Download local STT/TTS models for the conversational agent."
    )
    parser.add_argument(
        "--whisper-only",
        action="store_true",
        help="Only download the Whisper model.",
    )
    parser.add_argument(
        "--piper-only",
        action="store_true",
        help="Only download Piper voices.",
    )
    args = parser.parse_args()

    settings = Settings()

    if not args.piper_only:
        download_whisper_model(
            model_size=settings.whisper_model_size,
            device=settings.whisper_device,
            compute_type=settings.whisper_compute_type,
        )

    if not args.whisper_only:
        download_piper_voices(
            models_dir=settings.speech_models_dir,
            voice_en=settings.piper_voice_en,
            voice_es=settings.piper_voice_es,
        )

    logger.info("All requested speech models are ready.")


if __name__ == "__main__":
    main()
