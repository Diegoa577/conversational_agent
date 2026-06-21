import io
import shutil
import subprocess
from unittest.mock import MagicMock, patch

import numpy as np
import pytest
import soundfile as sf

from src.domain.exceptions import SpeechProcessingError
from src.services.speech_to_text_service import (
    FasterWhisperSpeechToTextService,
    MockSpeechToTextService,
)


@pytest.fixture
def dummy_audio_bytes() -> bytes:
    """Generate a tiny silent WAV file in memory."""
    buffer = io.BytesIO()
    audio = np.zeros(16000, dtype=np.float32)
    sf.write(buffer, audio, 16000, format="WAV", subtype="PCM_16")
    return buffer.getvalue()


@pytest.fixture
def webm_audio_bytes() -> bytes:
    """Generate a tiny WebM/Opus blob like the one from MediaRecorder."""
    if shutil.which("ffmpeg") is None:
        pytest.skip("ffmpeg not available")
    result = subprocess.run(
        [
            "ffmpeg",
            "-f", "lavfi",
            "-i", "sine=frequency=1000:duration=1",
            "-c:a", "libopus",
            "-b:a", "24k",
            "-f", "webm",
            "pipe:1",
        ],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        check=True,
    )
    return result.stdout


class TestMockSpeechToTextService:
    async def test_transcribe_returns_configured_text(self):
        service = MockSpeechToTextService("hello world")
        result = await service.transcribe(b"audio")
        assert result["text"] == "hello world"
        assert result["language"] == "en"
        assert result["confidence"] == 1.0

    async def test_transcribe_uses_provided_language(self):
        service = MockSpeechToTextService("hola")
        result = await service.transcribe(b"audio", language="es")
        assert result["language"] == "es"


class TestFasterWhisperSpeechToTextService:
    def test_normalize_audio_loads_wav(self, dummy_audio_bytes: bytes):
        audio = FasterWhisperSpeechToTextService._normalize_audio(dummy_audio_bytes)
        assert audio.dtype == np.float32
        assert audio.ndim == 1
        assert len(audio) == 16000

    def test_normalize_audio_rejects_empty(self):
        with pytest.raises(SpeechProcessingError):
            FasterWhisperSpeechToTextService._normalize_audio(b"")

    def test_normalize_audio_rejects_invalid(self):
        with pytest.raises(SpeechProcessingError):
            FasterWhisperSpeechToTextService._normalize_audio(b"not audio")

    def test_normalize_audio_falls_back_to_ffmpeg_for_webm(self, webm_audio_bytes: bytes):
        audio = FasterWhisperSpeechToTextService._normalize_audio(webm_audio_bytes)
        assert audio.dtype == np.float32
        assert audio.ndim == 1
        assert len(audio) == 16000

    def test_constructor_does_not_load_model(self):
        with patch(
            "faster_whisper.WhisperModel"
        ) as mock_whisper_model:
            service = FasterWhisperSpeechToTextService(
                model_size="small",
                device="cpu",
                compute_type="int8",
            )
            assert service._model is None
            mock_whisper_model.assert_not_called()

    def test_model_loaded_lazily_on_first_use(self):
        mock_model = MagicMock()
        mock_model.transcribe.return_value = ([MagicMock(text="hello")], MagicMock(
            language="en", language_probability=0.9
        ))

        with patch(
            "faster_whisper.WhisperModel",
            return_value=mock_model,
        ) as mock_whisper_model:
            service = FasterWhisperSpeechToTextService(
                model_size="small",
                device="cpu",
                compute_type="int8",
            )
            model = service._get_model()
            assert model is mock_model
            mock_whisper_model.assert_called_once_with(
                "small",
                device="cpu",
                compute_type="int8",
            )

    def test_model_reused_across_calls(self):
        mock_model = MagicMock()
        mock_model.transcribe.return_value = ([MagicMock(text="hello")], MagicMock(
            language="en", language_probability=0.9
        ))

        with patch(
            "faster_whisper.WhisperModel",
            return_value=mock_model,
        ) as mock_whisper_model:
            service = FasterWhisperSpeechToTextService(
                model_size="small",
                device="cpu",
                compute_type="int8",
            )
            service._get_model()
            service._get_model()
            mock_whisper_model.assert_called_once()
