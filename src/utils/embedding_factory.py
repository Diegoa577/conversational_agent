from __future__ import annotations

import logging
from typing import Any

from chromadb.utils.embedding_functions import SentenceTransformerEmbeddingFunction

from src.config import constants
from src.domain.exceptions import RAGServiceError

logger = logging.getLogger(__name__)


def create_embedding_function(
    settings: Any | None = None,
) -> Any:
    """Build the local sentence-transformers embedding function for Chroma.

    Uses sentence-transformers to run Hugging Face models locally without
    requiring any external API key.

    Args:
        settings: Optional application settings. When omitted, factory defaults
            from ``constants`` are used. This preserves backward compatibility
            for callers that do not have settings handy.

    Raises:
        RAGServiceError: If the provider is unsupported or the model cannot be
            loaded (e.g. missing dependency, invalid model name).
    """
    if settings is None:
        provider = constants.EMBEDDING_PROVIDER.lower().strip()
        model_name = constants.SENTENCE_TRANSFORMER_MODEL.strip()
    else:
        provider = settings.embedding_provider.lower().strip()
        model_name = settings.sentence_transformer_model.strip()

    if provider == "sentence-transformers":
        if not model_name:
            raise RAGServiceError(
                "SENTENCE_TRANSFORMER_MODEL cannot be empty when "
                "EMBEDDING_PROVIDER=sentence-transformers."
            )
        try:
            return SentenceTransformerEmbeddingFunction(model_name=model_name)
        except (ImportError, ModuleNotFoundError) as exc:
            raise RAGServiceError(
                "sentence-transformers is required for embedding_provider="
                f"'{provider}'. Install it with: "
                "pip install sentence-transformers"
            ) from exc
        except (OSError, ValueError, RuntimeError) as exc:
            raise RAGServiceError(
                f"Could not load sentence-transformers model '{model_name}': {exc}"
            ) from exc

    raise RAGServiceError(
        f"Unsupported embedding provider '{provider}'. "
        f"Only 'sentence-transformers' (local Hugging Face model) is available."
    )
