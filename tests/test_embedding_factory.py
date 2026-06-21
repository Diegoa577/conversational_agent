from unittest.mock import MagicMock, patch

import pytest
from chromadb.utils.embedding_functions import SentenceTransformerEmbeddingFunction

from src.config import constants
from src.domain.exceptions import RAGServiceError
from src.utils.embedding_factory import create_embedding_function


def test_create_sentence_transformer_embedding_function():
    # Verify the factory builds a SentenceTransformerEmbeddingFunction with the
    # configured model name. The heavy model download/load is mocked so this
    # test runs quickly both in Docker and in local development.
    mock_embedding_function = MagicMock(spec=SentenceTransformerEmbeddingFunction)

    with patch(
        "src.utils.embedding_factory.SentenceTransformerEmbeddingFunction",
        return_value=mock_embedding_function,
    ) as mock_factory:
        function = create_embedding_function()

    assert function is mock_embedding_function
    mock_factory.assert_called_once_with(
        model_name=constants.SENTENCE_TRANSFORMER_MODEL,
    )


def test_unknown_embedding_provider_raises():
    original_provider = constants.EMBEDDING_PROVIDER
    constants.EMBEDDING_PROVIDER = "unknown-provider"
    try:
        with pytest.raises(RAGServiceError, match="Unsupported embedding provider"):
            create_embedding_function()
    finally:
        constants.EMBEDDING_PROVIDER = original_provider


def test_embedding_factory_propagates_initialization_error():
    with patch(
        "src.utils.embedding_factory.SentenceTransformerEmbeddingFunction",
        side_effect=RuntimeError("model not found"),
    ), pytest.raises(RAGServiceError, match="Could not load sentence-transformers"):
        create_embedding_function()


def test_embedding_factory_propagates_missing_dependency():
    with patch(
        "src.utils.embedding_factory.SentenceTransformerEmbeddingFunction",
        side_effect=ImportError("No module named 'sentence_transformers'"),
    ), pytest.raises(RAGServiceError, match="sentence-transformers is required"):
        create_embedding_function()


def test_empty_model_name_raises():
    original_model = constants.SENTENCE_TRANSFORMER_MODEL
    constants.SENTENCE_TRANSFORMER_MODEL = "   "
    try:
        with pytest.raises(RAGServiceError, match="cannot be empty"):
            create_embedding_function()
    finally:
        constants.SENTENCE_TRANSFORMER_MODEL = original_model
