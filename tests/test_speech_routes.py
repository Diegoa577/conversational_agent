import io
import os

import numpy as np
import pytest
import soundfile as sf
from fastapi.testclient import TestClient
from pydantic import SecretStr

# Disable local speech model loading for route tests.
os.environ.setdefault("ENABLE_SPEECH", "false")

from src.api.dependencies import (
    get_conversation_service,
    get_settings,
    get_voice_conversation_service,
)
from src.config.settings import Settings
from src.database.json_storage import JsonStorage
from src.main import app
from src.repositories.conversation_repository import JsonConversationRepository
from src.repositories.extracted_data_repository import JsonExtractedDataRepository
from src.services.conversation_service import ConversationService
from src.services.voice_conversation_service import VoiceConversationService


@pytest.fixture
def client(tmp_path, monkeypatch) -> TestClient:
    """Return a test client with speech services disabled and isolated storage."""
    conversation_storage = JsonStorage(storage_dir=tmp_path / "conversations")
    extracted_data_storage = JsonStorage(storage_dir=tmp_path / "extracted")
    conversation_repo = JsonConversationRepository(storage=conversation_storage)
    extracted_data_repo = JsonExtractedDataRepository(storage=extracted_data_storage)
    conversation_service = ConversationService(
        conversation_repository=conversation_repo,
        extracted_data_repository=extracted_data_repo,
        llm_service=None,
        rag_service=None,
    )
    voice_service = VoiceConversationService(
        conversation_service=conversation_service,
        stt_service=None,
        tts_service=None,
    )

    # Ensure the speech routes see disabled services regardless of the local .env file.
    monkeypatch.setattr(
        "src.api.dependencies.get_speech_to_text_service", lambda: None
    )
    monkeypatch.setattr(
        "src.api.dependencies.get_text_to_speech_service", lambda: None
    )
    monkeypatch.setattr(
        "src.api.dependencies.get_voice_conversation_service", lambda: voice_service
    )

    original_overrides = app.dependency_overrides.copy()
    app.dependency_overrides[get_conversation_service] = lambda: conversation_service

    yield TestClient(app)

    app.dependency_overrides = original_overrides


@pytest.fixture
def dummy_audio_bytes() -> bytes:
    """Generate a tiny silent WAV file in memory."""
    buffer = io.BytesIO()
    audio = np.zeros(16000, dtype=np.float32)
    sf.write(buffer, audio, 16000, format="WAV", subtype="PCM_16")
    return buffer.getvalue()


class TestTranscribeEndpoint:
    def test_transcribe_disabled_returns_503(self, client):
        response = client.post(
            "/speech/transcribe",
            files={"audio": ("test.wav", io.BytesIO(b"fake"), "audio/wav")},
        )
        assert response.status_code == 503


class TestSynthesizeEndpoint:
    def test_synthesize_disabled_returns_503(self, client):
        response = client.post(
            "/speech/synthesize",
            json={"text": "hello"},
        )
        assert response.status_code == 503


class TestAudioMessagesEndpoint:
    def test_audio_message_disabled_returns_503(
        self, client, dummy_audio_bytes
    ):
        create_response = client.post("/conversations")
        assert create_response.status_code == 201
        conversation_id = create_response.json()["id"]

        response = client.post(
            f"/conversations/{conversation_id}/audio-messages",
            data={"provider": "openai", "model": "gpt-4o-mini"},
            files={"audio": ("test.wav", io.BytesIO(dummy_audio_bytes), "audio/wav")},
        )
        assert response.status_code == 503


class TestTranscribeHappyPath:
    def test_transcribe_returns_text(self, tmp_path, monkeypatch):
        from src.services.speech_to_text_service import MockSpeechToTextService

        monkeypatch.setattr(
            "src.api.dependencies.get_speech_to_text_service",
            lambda: MockSpeechToTextService("hello from audio"),
        )

        response = TestClient(app).post(
            "/speech/transcribe",
            files={"audio": ("test.wav", io.BytesIO(b"fake"), "audio/wav")},
        )
        assert response.status_code == 200
        data = response.json()
        assert data["text"] == "hello from audio"


class TestSynthesizeHappyPath:
    def test_synthesize_returns_mp3(self, tmp_path, monkeypatch):
        from src.services.text_to_speech_service import MockTextToSpeechService

        monkeypatch.setattr(
            "src.api.dependencies.get_text_to_speech_service",
            lambda: MockTextToSpeechService(audio_bytes=b"fake-mp3-bytes"),
        )

        response = TestClient(app).post(
            "/speech/synthesize",
            json={"text": "hello"},
        )
        assert response.status_code == 200
        assert response.headers["content-type"] == "audio/mpeg"
        assert response.content == b"fake-mp3-bytes"


class TestSynthesizeLanguageDetection:
    def test_detects_language_from_text(self, monkeypatch):
        captured: dict[str, object] = {}

        class CapturingTTS:
            async def synthesize(self, text: str, language: str) -> bytes:
                captured["text"] = text
                captured["language"] = language
                return b"fake-mp3-bytes"

        monkeypatch.setattr(
            "src.api.dependencies.get_text_to_speech_service",
            CapturingTTS,
        )

        response = TestClient(app).post(
            "/speech/synthesize",
            json={"text": "Hola, esto es una prueba en español", "language": "en"},
        )
        assert response.status_code == 200
        assert captured.get("language") == "es"


class TestAudioMessagesHappyPath:
    def test_audio_message_returns_reply_and_audio(self, monkeypatch):
        from src.services.voice_conversation_service import VoiceConversationService

        async def fake_send(*args, **kwargs):
            conversation_id = kwargs.get("conversation_id")
            return {
                "conversation_id": str(conversation_id),
                "reply": "Audio reply",
                "extracted_issue": None,
                "missing_fields": ["order_number", "category", "description", "urgency"],
                "summary": None,
                "is_complete": False,
                "sentiment": "neutral",
                "language": "en",
                "requires_escalation": False,
                "provider": kwargs.get("provider", "openai"),
                "model": kwargs.get("model", "gpt-4o-mini"),
                "transcription": "I need help",
                "reply_audio": "cmVwbHktYXVkaW8=",
            }

        fake_service = VoiceConversationService(
            conversation_service=None,  # type: ignore[arg-type]
            stt_service=object(),
            tts_service=None,
        )
        fake_service.send_audio_message = fake_send

        # FastAPI resolves Depends(...) using the original function object, so
        # we must use dependency_overrides rather than monkeypatching modules.
        original_overrides = app.dependency_overrides.copy()
        fake_settings = Settings(openai_api_key=SecretStr("sk-fake"))
        app.dependency_overrides[get_voice_conversation_service] = lambda: fake_service
        app.dependency_overrides[get_settings] = lambda: fake_settings

        try:
            client = TestClient(app)
            create_response = client.post("/conversations")
            assert create_response.status_code == 201
            conversation_id = create_response.json()["id"]

            buffer = io.BytesIO()
            import numpy as np
            import soundfile as sf

            audio = np.zeros(16000, dtype=np.float32)
            sf.write(buffer, audio, 16000, format="WAV", subtype="PCM_16")

            response = client.post(
                f"/conversations/{conversation_id}/audio-messages",
                data={"provider": "openai", "model": "gpt-4o-mini"},
                files={"audio": ("test.wav", io.BytesIO(buffer.getvalue()), "audio/wav")},
            )
            assert response.status_code == 200
            data = response.json()
            assert data["transcription"] == "I need help"
            assert data["reply"] == "Audio reply"
            assert data["reply_audio"] == "cmVwbHktYXVkaW8="
        finally:
            app.dependency_overrides = original_overrides
