from pathlib import Path

from fastapi import HTTPException, Request, UploadFile, status

from src.api.i18n_helpers import get_request_language
from src.utils.i18n import translate_audio_upload_error

_ALLOWED_AUDIO_CONTENT_TYPES = {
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
}

_ALLOWED_AUDIO_EXTENSIONS = {
    ".wav",
    ".mp3",
    ".webm",
    ".ogg",
    ".m4a",
    ".mp4",
    ".aac",
    ".flac",
}

# Maximum audio upload size (10 MB) to prevent OOM from malicious payloads.
_MAX_AUDIO_BYTES = 10 * 1024 * 1024


def _validate_audio_content_type(content_type: str | None, language: str) -> str:
    """Return the normalized audio content type or raise 422."""
    if not content_type:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=translate_audio_upload_error("missing_content_type", language),
        )

    main_content_type = content_type.split(";")[0].strip().lower()
    if main_content_type not in _ALLOWED_AUDIO_CONTENT_TYPES:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=translate_audio_upload_error(
                "unsupported_content_type",
                language,
                content_type=content_type,
                allowed_types=", ".join(sorted(_ALLOWED_AUDIO_CONTENT_TYPES)),
            ),
        )
    return main_content_type


def _validate_audio_extension(filename: str | None, language: str) -> None:
    """Reject filenames with disallowed or missing extensions."""
    if not filename:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=translate_audio_upload_error("missing_filename", language),
        )

    ext = Path(filename).suffix.lower()
    if ext not in _ALLOWED_AUDIO_EXTENSIONS:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=translate_audio_upload_error(
                "unsupported_extension",
                language,
                extension=ext,
                allowed_extensions=", ".join(sorted(_ALLOWED_AUDIO_EXTENSIONS)),
            ),
        )


async def validate_audio_upload(
    audio: UploadFile,
    request: Request | None = None,
    max_bytes: int = _MAX_AUDIO_BYTES,
) -> bytes:
    """Read and validate an uploaded audio file.

    Raises:
        HTTPException: 413 if the file is too large, 422 if the content type,
            filename extension or file contents are invalid.
    """
    language = get_request_language(request) if request is not None else "en"

    _validate_audio_content_type(audio.content_type, language)
    _validate_audio_extension(audio.filename, language)

    audio_bytes = await audio.read(max_bytes + 1)
    if len(audio_bytes) > max_bytes:
        raise HTTPException(
            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
            detail=translate_audio_upload_error(
                "file_too_large",
                language,
                max_size_mb=max_bytes // (1024 * 1024),
            ),
        )

    if not audio_bytes:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=translate_audio_upload_error("empty_file", language),
        )

    return audio_bytes
