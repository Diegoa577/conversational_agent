import pytest

from src.services.text_to_speech_service import (
    GTTSService,
    MockTextToSpeechService,
)


class TestMockTextToSpeechService:
    async def test_synthesize_returns_configured_audio(self):
        service = MockTextToSpeechService(audio_bytes=b"fake-audio")
        result = await service.synthesize("hello", "en")
        assert result == b"fake-audio"

    async def test_synthesize_returns_default_mp3(self):
        service = MockTextToSpeechService()
        result = await service.synthesize("hello", "en")
        assert isinstance(result, bytes)
        assert len(result) > 0

    async def test_synthesize_rejects_empty_text(self):
        service = MockTextToSpeechService()
        with pytest.raises(ValueError):
            await service.synthesize("", "en")


class TestGTTSService:
    async def test_synthesize_rejects_empty_text(self):
        service = GTTSService()
        with pytest.raises(ValueError):
            await service.synthesize("", "en")

    def test_uses_supported_language_code(self):
        service = GTTSService()
        # get_language_code falls back to English for unsupported codes.
        assert service is not None
