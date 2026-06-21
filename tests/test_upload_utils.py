"""Tests for audio upload validation helpers."""

from __future__ import annotations

import pytest
from fastapi import HTTPException, status

from src.api.upload_utils import validate_audio_upload


class FakeUploadFile:
    """Minimal UploadFile double backed by bytes."""

    def __init__(
        self,
        content: bytes,
        content_type: str | None = "audio/webm",
        filename: str = "recording.webm",
    ) -> None:
        self._content = content
        self.content_type = content_type
        self.filename = filename

    async def read(self, n: int = -1) -> bytes:  # noqa: ARG002
        return self._content


def _make_upload(
    content: bytes,
    content_type: str | None = "audio/webm",
    filename: str = "recording.webm",
) -> FakeUploadFile:
    return FakeUploadFile(
        content=content,
        content_type=content_type,
        filename=filename,
    )


async def test_accepts_webm_with_codecs_parameter() -> None:
    upload = _make_upload(b"fake audio", content_type="audio/webm;codecs=opus")
    result = await validate_audio_upload(upload)
    assert result == b"fake audio"


async def test_accepts_common_audio_types() -> None:
    for content_type in {
        "audio/wav",
        "audio/x-wav",
        "audio/mpeg",
        "audio/mp3",
        "audio/webm",
        "audio/ogg",
        "audio/x-m4a",
        "audio/mp4",
        "audio/aac",
        "audio/flac",
    }:
        upload = _make_upload(b"fake audio", content_type=content_type)
        result = await validate_audio_upload(upload)
        assert result == b"fake audio"


async def test_rejects_unknown_content_type() -> None:
    upload = _make_upload(b"fake audio", content_type="image/png")
    with pytest.raises(HTTPException) as exc_info:
        await validate_audio_upload(upload)
    assert exc_info.value.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY
    assert "Unsupported audio content type" in exc_info.value.detail


async def test_rejects_empty_file() -> None:
    upload = _make_upload(b"", content_type="audio/webm")
    with pytest.raises(HTTPException) as exc_info:
        await validate_audio_upload(upload)
    assert exc_info.value.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY
    assert "Audio file is empty" in exc_info.value.detail


async def test_rejects_oversized_file() -> None:
    upload = _make_upload(b"x" * (10 * 1024 * 1024 + 1), content_type="audio/webm")
    with pytest.raises(HTTPException) as exc_info:
        await validate_audio_upload(upload)
    assert exc_info.value.status_code == status.HTTP_413_REQUEST_ENTITY_TOO_LARGE
    assert "exceeds maximum size" in exc_info.value.detail


async def test_rejects_missing_content_type() -> None:
    upload = _make_upload(b"fake audio", content_type=None)
    with pytest.raises(HTTPException) as exc_info:
        await validate_audio_upload(upload)
    assert exc_info.value.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY
    assert "content type is missing" in exc_info.value.detail.lower()


async def test_rejects_unknown_extension() -> None:
    upload = _make_upload(b"fake audio", filename="recording.txt")
    with pytest.raises(HTTPException) as exc_info:
        await validate_audio_upload(upload)
    assert exc_info.value.status_code == status.HTTP_422_UNPROCESSABLE_ENTITY
    assert "Unsupported audio file extension" in exc_info.value.detail
