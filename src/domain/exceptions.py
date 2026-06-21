from __future__ import annotations

from typing import Any


class DomainError(Exception):
    """Base class for domain errors."""


class ValidationError(DomainError):
    """Raised when domain validation fails.

    Args:
        message: Human-readable error description (kept in English for logs).
        code: Optional translation key used by API handlers to return a
            localized message to the client.
        params: Optional mapping of placeholder values for translation.
    """

    def __init__(
        self,
        message: str,
        code: str | None = None,
        params: dict[str, Any] | None = None,
    ) -> None:
        super().__init__(message)
        self.message = message
        self.code = code
        self.params = params or {}


class ConversationNotFoundError(DomainError):
    """Raised when a requested conversation does not exist."""


class SpeechProcessingError(DomainError):
    """Raised when audio transcription or synthesis fails."""


class ConflictError(DomainError):
    """Raised when an optimistic locking conflict is detected."""


class RAGServiceError(DomainError):
    """Raised when the RAG/vector-store subsystem fails."""
