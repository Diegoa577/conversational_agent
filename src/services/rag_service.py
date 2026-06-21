import logging
from typing import Any

import chromadb

from src.config import constants
from src.config.settings import Settings
from src.domain.exceptions import RAGServiceError
from src.utils.embedding_factory import create_embedding_function
from src.utils.i18n import SUPPORTED_LANGUAGES, get_language_code
from src.utils.metrics import RAG_RETRIEVAL_TOTAL
from src.utils.tracing import get_tracer

logger = logging.getLogger(__name__)
tracer = get_tracer(__name__)


class RagService:
    """Semantic retrieval service using Chroma vector database."""

    def __init__(
        self,
        settings: Settings,
        client: chromadb.ClientAPI | None = None,
        embedding_function: Any | None = None,
        collection_name: str | None = None,
    ) -> None:
        self.settings = settings
        self._client = client
        self._embedding_function = embedding_function
        self._collection_name = (
            collection_name or settings.chroma_collection_name or constants.CHROMA_COLLECTION_NAME
        )
        self._collection: chromadb.Collection | None = None

    def _get_client(self) -> chromadb.ClientAPI:
        if self._client is None:
            try:
                self._client = chromadb.HttpClient(
                    host=self.settings.chroma_host,
                    port=self.settings.chroma_port,
                )
            except Exception as exc:
                raise RAGServiceError(
                    f"Could not connect to Chroma at "
                    f"{self.settings.chroma_host}:{self.settings.chroma_port}: {exc}"
                ) from exc
        return self._client

    def _get_embedding_function(self) -> Any:
        if self._embedding_function is None:
            self._embedding_function = create_embedding_function(self.settings)
        if self._embedding_function is None:
            raise RAGServiceError(
                "Embedding function is not available. "
                "Check EMBEDDING_PROVIDER and SENTENCE_TRANSFORMER_MODEL."
            )
        return self._embedding_function

    def _get_collection(self) -> chromadb.Collection:
        if self._collection is not None:
            return self._collection

        client = self._get_client()
        embedding_function = self._get_embedding_function()

        try:
            self._collection = client.get_collection(
                name=self._collection_name,
                embedding_function=embedding_function,
            )
        except Exception as exc:
            raise RAGServiceError(
                f"Could not get Chroma collection "
                f"'{self._collection_name}': {exc}"
            ) from exc

        return self._collection

    @staticmethod
    def _build_language_filter(language: str | None) -> dict[str, Any] | None:
        """Build a Chroma where-clause for the requested language."""
        code = get_language_code(language)
        if code in SUPPORTED_LANGUAGES:
            return {"language": code}
        return None

    def _query(
        self,
        query: str,
        top_k: int,
        where: dict[str, Any] | None = None,
    ) -> Any:
        collection = self._get_collection()

        try:
            return collection.query(
                query_texts=[query],
                n_results=top_k,
                where=where,
                include=["documents", "metadatas", "distances"],  # type: ignore[list-item]
            )
        except Exception as exc:
            raise RAGServiceError(f"Chroma query failed: {exc}") from exc

    def _format_results(
        self,
        results: Any,
        score_threshold: float,
    ) -> list[dict[str, Any]]:
        """Format raw Chroma results into structured chunks above the score threshold."""
        documents: list[Any] = results.get("documents", [[]])[0]
        metadatas: list[Any] = results.get("metadatas", [[]])[0]
        distances: list[Any] = results.get("distances", [[]])[0]

        formatted: list[dict[str, Any]] = []
        for document, metadata, distance in zip(documents, metadatas, distances):
            score = 1.0 - float(distance)
            if score < score_threshold:
                continue
            formatted.append(
                {
                    "content": str(document),
                    "title": str(metadata.get("title", "Unknown")),
                    "document_id": str(metadata.get("document_id", "")),
                    "chunk_index": str(metadata.get("chunk_index", "")),
                    "language": str(metadata.get("language", "")),
                    "distance": float(distance),
                    "score": score,
                }
            )
        return formatted

    def search_with_metadata(
        self,
        query: str,
        top_k: int = 2,
        language: str | None = None,
    ) -> list[dict[str, Any]]:
        """Retrieve relevant chunks with metadata, filtering by language and score.

        When no results are found in the customer's language, the search falls back
        to the configured fallback language (English by default).

        Raises:
            RAGServiceError: If Chroma is unreachable or the query fails.
        """
        with tracer.start_as_current_span("rag.search") as span:
            if not query or not query.strip():
                span.set_attribute("rag.result_count", 0)
                return []

            score_threshold = self.settings.rag_score_threshold
            primary_language = get_language_code(language)
            fallback_language = get_language_code(self.settings.rag_fallback_language)

            span.set_attribute("rag.primary_language", primary_language)
            span.set_attribute("rag.fallback_language", fallback_language)

            where = self._build_language_filter(primary_language)
            results = self._query(query, top_k, where)
            formatted = self._format_results(results, score_threshold)

            if formatted:
                RAG_RETRIEVAL_TOTAL.labels(
                    language=primary_language, result="hit"
                ).inc()
                span.set_attribute("rag.result_count", len(formatted))
                span.set_attribute("rag.fallback_used", False)
                return formatted

            RAG_RETRIEVAL_TOTAL.labels(
                language=primary_language, result="miss"
            ).inc()

            if primary_language != fallback_language:
                logger.debug(
                    "No RAG results for language '%s'; falling back to '%s'.",
                    primary_language,
                    fallback_language,
                )
                where = self._build_language_filter(fallback_language)
                results = self._query(query, top_k, where)
                formatted = self._format_results(results, score_threshold)

                if formatted:
                    RAG_RETRIEVAL_TOTAL.labels(
                        language=fallback_language, result="fallback"
                    ).inc()
                    span.set_attribute("rag.result_count", len(formatted))
                    span.set_attribute("rag.fallback_used", True)
                    return formatted

                RAG_RETRIEVAL_TOTAL.labels(
                    language=fallback_language, result="miss"
                ).inc()

            span.set_attribute("rag.result_count", 0)
            span.set_attribute("rag.fallback_used", False)
            return []

    def search(self, query: str, top_k: int = 2, language: str | None = None) -> str:
        """
        Retrieve relevant context as a single formatted string.

        Filters by language when possible and applies the configured similarity
        threshold. Falls back to the default language if needed.

        If Chroma is unavailable, the error is logged and an empty string is
        returned so the conversation can continue without RAG context.
        """
        try:
            chunks = self.search_with_metadata(query, top_k, language)
        except RAGServiceError:
            RAG_RETRIEVAL_TOTAL.labels(
                language=get_language_code(language), result="error"
            ).inc()
            logger.exception("RAG search failed; continuing without context.")
            return ""

        if not chunks:
            return ""

        formatted_chunks: list[str] = []
        for chunk in chunks:
            formatted_chunks.append(f"Source: {chunk['title']}\n{chunk['content']}")

        return "\n\n".join(formatted_chunks)
