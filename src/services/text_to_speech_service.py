from __future__ import annotations

import asyncio
import io
import logging
import time
import urllib.request
import wave
from abc import ABC, abstractmethod
from pathlib import Path
from typing import Any

from src.utils.i18n import get_language_code, translate_empty_synthesis_text
from src.utils.metrics import SPEECH_SYNTHESIS_DURATION
from src.utils.tracing import get_tracer

logger = logging.getLogger(__name__)
tracer = get_tracer(__name__)


class TextToSpeechService(ABC):
    """Abstract port for converting text to audio bytes."""

    async def synthesize(self, text: str, language: str) -> bytes:
        """
        Synthesize text into audio bytes.

        Args:
            text: The text to speak.
            language: ISO 639-1 language code (e.g. "en", "es").

        Returns:
            Audio file bytes (MP3 by default).
        """
        with tracer.start_as_current_span("speech.synthesize") as span:
            span.set_attribute("speech.language", language)
            start = time.perf_counter()
            try:
                return await self._do_synthesize(text, language)
            finally:
                duration = time.perf_counter() - start
                SPEECH_SYNTHESIS_DURATION.labels(language=language).observe(duration)
                span.set_attribute("speech.duration_seconds", duration)

    @abstractmethod
    async def _do_synthesize(self, text: str, language: str) -> bytes:
        """Adapter-specific synthesis implementation."""


class GTTSService(TextToSpeechService):
    """
    TTS using Google Translate's unofficial TTS endpoint via gTTS.

    Free, no API key required, supports many languages including Spanish and
    English, and returns MP3 audio directly. Requires an internet connection.
    """

    def __init__(self) -> None:
        pass

    async def _do_synthesize(self, text: str, language: str) -> bytes:
        if not text or not text.strip():
            raise ValueError(translate_empty_synthesis_text(language))

        # Import lazily so the module can be imported without gTTS installed.
        from gtts import gTTS

        code = get_language_code(language)
        logger.info(
            "gTTS synthesizing: language=%s normalized=%s text_length=%d",
            language,
            code,
            len(text),
        )
        tts = gTTS(text=text, lang=code)
        buffer = io.BytesIO()
        await asyncio.to_thread(tts.write_to_fp, buffer)
        return buffer.getvalue()


class PiperTextToSpeechService(TextToSpeechService):
    """
    Local neural TTS using Piper.

    Fully offline, but Piper and its native dependency piper-phonemize are
    easiest to install on Linux/Docker. The import is deferred so the rest of
    the module loads even when Piper is not available.
    """

    _HF_BASE = "https://huggingface.co/rhasspy/piper-voices/resolve/main"

    def __init__(
        self,
        models_dir: Path,
        voice_en: str = "en_US-lessac-medium",
        voice_es: str = "es_ES-davefx-medium",
        output_format: str = "mp3",
    ) -> None:
        self.models_dir = models_dir
        self.models_dir.mkdir(parents=True, exist_ok=True)
        self.voices = {
            "en": voice_en,
            "es": voice_es,
        }
        self.output_format = output_format
        self._voice_cache: dict[str, Any] = {}

    @staticmethod
    def _voice_language_code(voice_name: str) -> str:
        """Infer language folder from voice name, e.g. en_US-lessac -> en/en_US/lessac/medium."""
        parts = voice_name.split("-")
        if len(parts) < 3:
            return "en/en_US/lessac/medium"

        locale = parts[0]
        speaker = parts[1]
        quality = parts[2]
        lang = locale.split("_")[0]
        return f"{lang}/{locale}/{speaker}/{quality}"

    def _ensure_voice(self, voice_name: str) -> Path:
        """Download Piper voice model and config if missing; return model path."""
        model_path = self.models_dir / f"{voice_name}.onnx"
        config_path = self.models_dir / f"{voice_name}.onnx.json"

        if not model_path.exists():
            self._download_file(voice_name, f"{voice_name}.onnx", model_path)
        if not config_path.exists():
            self._download_file(voice_name, f"{voice_name}.onnx.json", config_path)

        return model_path

    def _download_file(self, voice_name: str, filename: str, destination: Path) -> None:
        relative_dir = self._voice_language_code(voice_name)
        url = f"{self._HF_BASE}/{relative_dir}/{filename}"
        logger.info("Downloading Piper voice file from %s", url)
        try:
            urllib.request.urlretrieve(url, destination)
        except Exception as exc:
            raise RuntimeError(
                f"Failed to download Piper voice file '{filename}' from {url}: {exc}"
            ) from exc

    def _load_voice(self, voice_name: str) -> Any:
        """Load a Piper voice, caching instances per voice."""
        if voice_name in self._voice_cache:
            return self._voice_cache[voice_name]

        # Import lazily so the module can be imported without piper installed.
        from piper import PiperVoice

        model_path = self._ensure_voice(voice_name)
        voice = PiperVoice.load(str(model_path))
        self._voice_cache[voice_name] = voice
        return voice

    @staticmethod
    def _transcode_to_mp3(wav_bytes: bytes) -> bytes:
        """Convert a WAV byte blob to MP3 for browser compatibility."""
        # Import lazily so pydub/ffmpeg are only required when Piper is used.
        from pydub import AudioSegment

        audio = AudioSegment.from_wav(io.BytesIO(wav_bytes))
        output = io.BytesIO()
        audio.export(output, format="mp3")
        return output.getvalue()

    async def _do_synthesize(self, text: str, language: str) -> bytes:
        if not text or not text.strip():
            raise ValueError(translate_empty_synthesis_text(language))

        code = get_language_code(language)
        voice_name = self.voices.get(code, self.voices["en"])
        logger.info(
            "Piper synthesizing: language=%s normalized=%s voice=%s",
            language,
            code,
            voice_name,
        )
        voice = await asyncio.to_thread(self._load_voice, voice_name)

        wav_buffer = io.BytesIO()
        with wave.open(wav_buffer, "wb") as wav_file:
            await asyncio.to_thread(voice.synthesize, text, wav_file)

        wav_bytes = wav_buffer.getvalue()

        if self.output_format.lower() == "mp3":
            return await asyncio.to_thread(self._transcode_to_mp3, wav_bytes)
        return wav_bytes


class MockTextToSpeechService(TextToSpeechService):
    """Test double that returns a small silent MP3."""

    def __init__(self, audio_bytes: bytes | None = None) -> None:
        self._audio_bytes = audio_bytes

    async def _do_synthesize(self, text: str, language: str) -> bytes:
        if not text or not text.strip():
            raise ValueError(translate_empty_synthesis_text(language))
        if self._audio_bytes is not None:
            return self._audio_bytes
        return b"\xff\xfb\x90\x00" * 125
