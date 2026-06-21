from pathlib import Path
from uuid import uuid4

import chromadb
import pytest

from src.config.settings import Settings
from src.services.rag_service import RagService


class FakeEmbeddingFunction:
    """Simple keyword-based fake embedding function for tests.

    Groups synonyms across languages so that, for example, 'refund' and
    'reembolso' produce the same vector component.
    """

    KEYWORD_GROUPS = [
        ["refund", "reembolso", "remboursement"],
        ["delivery", "envío", "livraison"],
        ["defective", "defectuoso", "défectueux"],
        ["account", "cuenta", "compte"],
    ]

    def __call__(self, input: list[str]) -> list[list[float]]:
        return [self._embed(text) for text in input]

    def _embed(self, text: str) -> list[float]:
        text_lower = text.lower()
        return [
            1.0 if any(keyword in text_lower for keyword in group) else 0.0
            for group in self.KEYWORD_GROUPS
        ]


@pytest.fixture
def settings(tmp_path: Path):
    return Settings(
        _env_file=None,
        openai_api_key=None,
        data_dir=tmp_path,
        chroma_host="localhost",
        chroma_port=8001,
    )


@pytest.fixture
def embedding_function():
    return FakeEmbeddingFunction()


@pytest.fixture
def collection_name():
    return f"test_kb_{uuid4().hex}"


@pytest.fixture
def in_memory_client(settings, embedding_function, collection_name):
    client = chromadb.EphemeralClient()
    collection = client.create_collection(
        name=collection_name,
        embedding_function=embedding_function,
    )
    collection.add(
        documents=[
            "Refunds are processed within 5-10 business days.",
            "Standard delivery takes 3-5 business days.",
            "Tu reembolso se procesa en 5 a 10 días hábiles.",
        ],
        ids=["doc_1_chunk_0", "doc_2_chunk_0", "doc_3_chunk_0"],
        metadatas=[
            {
                "document_id": "doc_1",
                "title": "Refund Policy",
                "chunk_index": "0",
                "language": "en",
            },
            {
                "document_id": "doc_2",
                "title": "Delivery Policy",
                "chunk_index": "0",
                "language": "en",
            },
            {
                "document_id": "doc_3",
                "title": "Política de Reembolsos",
                "chunk_index": "0",
                "language": "es",
            },
        ],
    )
    return client


def _make_service(settings, client, embedding_function, collection_name):
    return RagService(
        settings=settings,
        client=client,
        embedding_function=embedding_function,
        collection_name=collection_name,
    )


class TestRagService:
    def test_search_returns_relevant_context_with_source(
        self, settings, in_memory_client, embedding_function, collection_name
    ):
        service = _make_service(
            settings, in_memory_client, embedding_function, collection_name
        )
        result = service.search("How long does delivery take?", top_k=1)
        assert "delivery" in result.lower()
        assert "Source: Delivery Policy" in result

    def test_search_returns_empty_when_collection_missing(
        self, settings, embedding_function, collection_name
    ):
        client = chromadb.EphemeralClient()
        service = _make_service(settings, client, embedding_function, collection_name)
        result = service.search("refund", top_k=1)
        assert result == ""

    def test_search_returns_empty_on_query_failure(
        self, settings, in_memory_client, embedding_function, collection_name
    ):
        service = _make_service(
            settings, in_memory_client, embedding_function, collection_name
        )
        # Query with empty string should not crash
        result = service.search("", top_k=1)
        assert isinstance(result, str)
        assert result == ""

    def test_search_filters_by_language(
        self, settings, in_memory_client, embedding_function, collection_name
    ):
        service = _make_service(
            settings, in_memory_client, embedding_function, collection_name
        )
        result = service.search("reembolso", top_k=2, language="es")
        assert "reembolso" in result.lower()
        assert "Refund Policy" not in result

    def test_search_fallback_to_default_language(
        self, settings, in_memory_client, embedding_function, collection_name
    ):
        service = _make_service(
            settings, in_memory_client, embedding_function, collection_name
        )
        # German has no documents, so it should fall back to English.
        result = service.search("refund", top_k=1, language="de")
        assert "Refund Policy" in result

    def test_search_with_metadata_returns_scores(
        self, settings, in_memory_client, embedding_function, collection_name
    ):
        service = _make_service(
            settings, in_memory_client, embedding_function, collection_name
        )
        chunks = service.search_with_metadata("refund", top_k=1, language="en")
        assert len(chunks) == 1
        assert chunks[0]["title"] == "Refund Policy"
        assert "distance" in chunks[0]

    def test_search_respects_score_threshold(
        self, settings, in_memory_client, embedding_function, collection_name, monkeypatch
    ):
        # Lower the threshold so unrelated queries are filtered out.
        settings.rag_score_threshold = 0.1
        service = _make_service(
            settings, in_memory_client, embedding_function, collection_name
        )
        # "account" is not represented in any document, so results should be filtered.
        result = service.search("account login", top_k=2, language="en")
        assert result == ""
