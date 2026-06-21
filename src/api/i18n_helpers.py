from __future__ import annotations

from fastapi import Request

from src.utils.i18n import FALLBACK_LANGUAGE, SUPPORTED_LANGUAGES, get_language_code


def get_request_language(request: Request, default: str | None = None) -> str:
    """Return the best supported language for the current request.

    Resolution order:
    1. Explicit ``default`` when provided and supported.
    2. ``Accept-Language`` header (first supported code).
    3. ``FALLBACK_LANGUAGE``.
    """
    if default:
        code = get_language_code(default)
        if code in SUPPORTED_LANGUAGES:
            return code

    accept_language = request.headers.get("accept-language")
    if accept_language:
        for part in accept_language.split(","):
            # parts may look like "es-ES;q=0.9" or "en".
            code = part.split(";")[0].strip().lower()
            code = code.split("-")[0]
            if code in SUPPORTED_LANGUAGES:
                return code

    return default if default and get_language_code(default) in SUPPORTED_LANGUAGES else FALLBACK_LANGUAGE
