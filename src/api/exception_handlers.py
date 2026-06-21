from __future__ import annotations

from typing import Any, Callable

from fastapi import Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from src.api.i18n_helpers import get_request_language
from src.domain.exceptions import (
    ConflictError,
    ConversationNotFoundError,
    RAGServiceError,
    SpeechProcessingError,
    ValidationError,
)
from src.services.llm_factory import MissingLLMCredentialError, UnknownLLMProviderError
from src.utils.i18n import (
    translate_domain_validation_error,
    translate_error_message,
)


def _error_response(
    status_code: int,
    error_type: str,
    message: str,
) -> JSONResponse:
    return JSONResponse(
        status_code=status_code,
        content={
            "error": {
                "type": error_type,
                "message": message,
            }
        },
    )


def _translate_validation_message(
    request: Request,
    exc: ValidationError,
) -> str:
    language = get_request_language(request)
    return translate_domain_validation_error(
        message=str(exc),
        code=exc.code,
        params=exc.params,
        language=language,
    )


async def validation_error_handler(
    request: Request, exc: ValidationError
) -> JSONResponse:
    return _error_response(
        status.HTTP_422_UNPROCESSABLE_ENTITY,
        "validation_error",
        _translate_validation_message(request, exc),
    )


async def request_validation_error_handler(
    request: Request, exc: RequestValidationError
) -> JSONResponse:
    """Translate Pydantic validation errors to the request language."""
    language = get_request_language(request)
    errors = exc.errors()
    translated_errors: list[dict[str, Any]] = []
    for error in errors:
        msg = error.get("msg", "")
        translated_errors.append(
            {
                "loc": error.get("loc"),
                "msg": translate_error_message(msg, language),
                "type": error.get("type"),
            }
        )

    return JSONResponse(
        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
        content={
            "error": {
                "type": "request_validation_error",
                "message": translated_errors[0]["msg"] if translated_errors else "Validation failed.",
                "details": translated_errors,
            }
        },
    )


async def conversation_not_found_handler(
    request: Request, exc: ConversationNotFoundError
) -> JSONResponse:
    return _error_response(
        status.HTTP_404_NOT_FOUND,
        "conversation_not_found",
        str(exc),
    )


async def conflict_error_handler(
    request: Request, exc: ConflictError
) -> JSONResponse:
    return _error_response(
        status.HTTP_409_CONFLICT,
        "conflict",
        str(exc),
    )


async def speech_processing_error_handler(
    request: Request, exc: SpeechProcessingError
) -> JSONResponse:
    language = get_request_language(request)
    return _error_response(
        status.HTTP_422_UNPROCESSABLE_ENTITY,
        "speech_processing_error",
        translate_error_message(str(exc), language),
    )


async def rag_service_error_handler(
    request: Request, exc: RAGServiceError
) -> JSONResponse:
    return _error_response(
        status.HTTP_503_SERVICE_UNAVAILABLE,
        "rag_service_error",
        str(exc),
    )


async def missing_llm_credential_handler(
    request: Request, exc: MissingLLMCredentialError
) -> JSONResponse:
    return _error_response(
        status.HTTP_401_UNAUTHORIZED,
        "missing_llm_credential",
        str(exc),
    )


async def unknown_llm_provider_handler(
    request: Request, exc: UnknownLLMProviderError
) -> JSONResponse:
    return _error_response(
        status.HTTP_422_UNPROCESSABLE_ENTITY,
        "unknown_llm_provider",
        str(exc),
    )


EXCEPTION_HANDLERS: dict[type, Callable[..., Any]] = {
    ValidationError: validation_error_handler,
    RequestValidationError: request_validation_error_handler,
    ConversationNotFoundError: conversation_not_found_handler,
    ConflictError: conflict_error_handler,
    SpeechProcessingError: speech_processing_error_handler,
    RAGServiceError: rag_service_error_handler,
    MissingLLMCredentialError: missing_llm_credential_handler,
    UnknownLLMProviderError: unknown_llm_provider_handler,
}
