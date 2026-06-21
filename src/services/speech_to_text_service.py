from __future__ import annotations

import asyncio
import io
import logging
import subprocess
import threading
import time
from abc import ABC, abstractmethod
from typing import Any

import librosa
import numpy as np

from src.domain.exceptions import SpeechProcessingError
from src.utils.i18n import (
    translate_speech_decode_error,
    translate_speech_empty_audio,
    translate_speech_transcription_failed,
)
from src.utils.metrics import SPEECH_TRANSCRIPTION_DURATION
from src.utils.tracing import get_tracer

logger = logging.getLogger(__name__)
tracer = get_tracer(__name__)


def _convert_to_wav(audio_bytes: bytes, language: str | None = None) -> bytes:
    """Convert arbitrary audio bytes to 16 kHz mono WAV using ffmpeg."""
    lang_code = language or "en"
    try:
        result = subprocess.run(
            [
                "ffmpeg",
                "-i", "pipe:0",
                "-ar", "16000",
                "-ac", "1",
                "-f", "wav",
                "pipe:1",
            ],
            input=audio_bytes,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            check=True,
        )
    except subprocess.CalledProcessError as exc:
        stderr = exc.stderr.decode("utf-8", errors="ignore") if exc.stderr else ""
        logger.warning("ffmpeg audio conversion failed: %s", stderr)
        # Return a concise message to the client; the full stderr is in the logs.
        raise SpeechProcessingError(translate_speech_decode_error(lang_code)) from exc
    except FileNotFoundError as exc:
        raise SpeechProcessingError(translate_speech_decode_error(lang_code)) from exc

    if not result.stdout:
        raise SpeechProcessingError(translate_speech_decode_error(lang_code))

    return result.stdout


class SpeechToTextService(ABC):
    """Abstract port for converting audio to text."""

    @abstractmethod
    async def transcribe(
        self,
        audio_bytes: bytes,
        language: str | None = None,
    ) -> dict[str, Any]:
        """
        Transcribe audio bytes to text.

        Args:
            audio_bytes: Raw audio file bytes (any format librosa can read).
            language: Optional ISO 639-1 language hint (e.g. "en", "es").

        Returns:
            A dict with at least {"text": str, "language": str, "confidence": float}.
        """


class FasterWhisperSpeechToTextService(SpeechToTextService):
    """Local Whisper STT using faster-whisper (CTranslate2)."""

    # faster-whisper expects 16 kHz mono float32 audio.
    TARGET_SAMPLE_RATE = 16000

    def __init__(
        self,
        model_size: str = "small",
        device: str = "cpu",
        compute_type: str = "int8",
    ) -> None:
        self.model_size = model_size
        self.device = device
        self.compute_type = compute_type
        self._model: Any | None = None
        self._model_lock = threading.Lock()

    def _get_model(self) -> Any:
        """Return the Whisper model, loading it lazily on first call.

        The load is protected by a lock so that concurrent transcriptions do not
        trigger multiple simultaneous model initializations.
        """
        if self._model is None:
            with self._model_lock:
                if self._model is None:
                    # Import lazily so the rest of the module can be imported even
                    # when faster-whisper is not installed.
                    from faster_whisper import WhisperModel

                    logger.info(
                        "Loading Whisper model '%s' on %s (compute_type=%s)...",
                        self.model_size,
                        self.device,
                        self.compute_type,
                    )
                    self._model = WhisperModel(
                        self.model_size,
                        device=self.device,
                        compute_type=self.compute_type,
                    )
        return self._model

    @classmethod
    def _normalize_audio(
        cls, audio_bytes: bytes, language: str | None = None
    ) -> np.ndarray:
        """Load arbitrary audio bytes and resample to 16 kHz mono float32."""
        lang_code = language or "en"
        logger.info("Normalizing audio: %d bytes received", len(audio_bytes))
        used_ffmpeg = False
        try:
            audio, sample_rate = librosa.load(
                io.BytesIO(audio_bytes),
                sr=cls.TARGET_SAMPLE_RATE,
                mono=True,
            )
        except Exception as exc:
            # librosa/soundfile does not support every browser format (e.g.
            # webm/opus from MediaRecorder). Fall back to ffmpeg which is
            # bundled in the Docker image.
            logger.info(
                "librosa could not load audio (%s); trying ffmpeg fallback", exc
            )
            used_ffmpeg = True
            wav_bytes = _convert_to_wav(audio_bytes, language=lang_code)
            logger.info("ffmpeg produced %d WAV bytes", len(wav_bytes))
            try:
                audio, sample_rate = librosa.load(
                    io.BytesIO(wav_bytes),
                    sr=cls.TARGET_SAMPLE_RATE,
                    mono=True,
                )
            except Exception as exc2:
                raise SpeechProcessingError(
                    f"{translate_speech_decode_error(lang_code)}: {exc2}"
                ) from exc2

        if audio is None or audio.size == 0:
            raise SpeechProcessingError(translate_speech_empty_audio(lang_code))

        duration_ms = int((audio.size / cls.TARGET_SAMPLE_RATE) * 1000)
        logger.info(
            "Audio normalized: ffmpeg=%s, samples=%d, duration=%dms",
            used_ffmpeg,
            audio.size,
            duration_ms,
        )

        # Ensure contiguous float32 array as required by CTranslate2.
        return np.ascontiguousarray(audio, dtype=np.float32)

    def _transcribe_sync(
        self,
        audio_bytes: bytes,
        language: str | None,
    ) -> dict[str, Any]:
        """Synchronous transcription implementation (runs in a thread pool)."""
        audio = self._normalize_audio(audio_bytes, language=language)

        # faster-whisper accepts None for auto-detection.
        whisper_language = language if language else None

        model = self._get_model()
        segments, info = model.transcribe(
            audio,
            language=whisper_language,
            beam_size=5,
            condition_on_previous_text=True,
        )

        # The generator must be consumed to obtain text.
        texts: list[str] = []
        for segment in segments:
            texts.append(segment.text)

        transcript = " ".join(texts).strip()
        detected_language = info.language or language or "en"
        confidence = info.language_probability or 0.0

        logger.info(
            "Transcription result: text=%r, language=%s, confidence=%.3f",
            transcript,
            detected_language,
            confidence,
        )

        return {
            "text": transcript,
            "language": detected_language,
            "confidence": confidence,
        }

    async def transcribe(
        self,
        audio_bytes: bytes,
        language: str | None = None,
    ) -> dict[str, Any]:
        with tracer.start_as_current_span("speech.transcribe") as span:
            span.set_attribute("speech.audio_bytes", len(audio_bytes))
            span.set_attribute("speech.language_hint", language or "auto")
            logger.info("Transcribing audio: language_hint=%s", language)

            start = time.perf_counter()
            try:
                result = await asyncio.to_thread(
                    self._transcribe_sync, audio_bytes, language
                )
            except SpeechProcessingError:
                raise
            except Exception as exc:
                raise SpeechProcessingError(
                    f"{translate_speech_transcription_failed(language or 'en')}: {exc}"
                ) from exc
            finally:
                duration = time.perf_counter() - start
                SPEECH_TRANSCRIPTION_DURATION.labels(
                    language=language or "auto"
                ).observe(duration)
                span.set_attribute("speech.duration_seconds", duration)

            span.set_attribute("speech.detected_language", result["language"])
            span.set_attribute("speech.confidence", result["confidence"])

            return result


class MockSpeechToTextService(SpeechToTextService):
    """Test double that returns a fixed transcription."""

    def __init__(self, transcript: str = "mock transcription") -> None:
        self.transcript = transcript

    async def transcribe(
        self,
        audio_bytes: bytes,
        language: str | None = None,
    ) -> dict[str, Any]:
        return {
            "text": self.transcript,
            "language": language or "en",
            "confidence": 1.0,
        }
