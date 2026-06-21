"""
Ingest the JSON knowledge base into Chroma for semantic RAG.

Documents are split into overlapping chunks before ingestion. Each chunk keeps
metadata linking it back to the parent document and its language.

The script is idempotent: it computes a hash of the knowledge-base file and only
re-ingests when the content changes. Use --force to override.

Run with:
    python scripts/ingest_knowledge_base.py

Embeddings are generated locally with a Hugging Face sentence-transformers model
(the default is "paraphrase-multilingual-mpnet-base-v2"). No API key is required.
"""

import argparse
import hashlib
import json
import logging
import sys
from pathlib import Path
from typing import Any

import chromadb

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.config.settings import Settings, get_settings
from src.utils.chunking import TextChunker
from src.utils.embedding_factory import create_embedding_function

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
)
logger = logging.getLogger(__name__)


def _compute_file_hash(path: Path) -> str:
    """Return the SHA-256 hash of the file contents."""
    sha256 = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(8192), b""):
            sha256.update(chunk)
    return sha256.hexdigest()


def _read_stored_hash(hash_path: Path) -> str | None:
    if not hash_path.exists():
        return None
    try:
        return hash_path.read_text(encoding="utf-8").strip()
    except OSError:
        return None


def _write_stored_hash(hash_path: Path, file_hash: str) -> None:
    hash_path.parent.mkdir(parents=True, exist_ok=True)
    hash_path.write_text(file_hash, encoding="utf-8")


def _load_knowledge_base(path: Path) -> list[dict[str, Any]]:
    with path.open("r", encoding="utf-8") as f:
        entries = json.load(f)

    if not isinstance(entries, list):
        raise ValueError("Knowledge base must be a JSON array of entries.")
    return entries


def ingest(settings: Settings | None = None, force: bool = False) -> None:
    """Ingest the knowledge base into Chroma if it changed."""
    settings = settings or get_settings()

    if not settings.knowledge_base_path.exists():
        raise FileNotFoundError(
            f"Knowledge base not found at {settings.knowledge_base_path}"
        )

    entries = _load_knowledge_base(settings.knowledge_base_path)

    if not entries:
        raise ValueError("Knowledge base is empty.")

    current_hash = _compute_file_hash(settings.knowledge_base_path)
    hash_path = settings.data_dir / ".kb_hash"
    stored_hash = _read_stored_hash(hash_path)

    if not force and stored_hash == current_hash:
        logger.info(
            "Knowledge base hash unchanged (%s...). Skipping ingestion.",
            current_hash[:12],
        )
        return

    logger.info(
        "Knowledge base changed or --force used. Starting ingestion (hash: %s...).",
        current_hash[:12],
    )

    try:
        client = chromadb.HttpClient(
            host=settings.chroma_host,
            port=settings.chroma_port,
        )
    except Exception as exc:
        raise ConnectionError(
            f"Could not connect to Chroma at {settings.chroma_host}:{settings.chroma_port}: {exc}"
        ) from exc

    embedding_function = create_embedding_function(settings)
    if embedding_function is None:
        raise RuntimeError(
            f"Could not create embedding function for provider '{settings.embedding_provider}'. "
            "Check the EMBEDDING_PROVIDER setting."
        )

    try:
        collection = client.get_or_create_collection(
            name=settings.chroma_collection_name,
            embedding_function=embedding_function,
            metadata={"hnsw:space": "cosine"},
        )
    except Exception as exc:
        raise RuntimeError(f"Could not get or create Chroma collection: {exc}") from exc

    chunker = TextChunker(
        chunk_size=settings.rag_chunk_size,
        chunk_overlap=settings.rag_chunk_overlap,
    )

    documents: list[str] = []
    ids: list[str] = []
    metadatas: list[dict[str, str]] = []
    seen_ids: set[str] = set()

    for index, entry in enumerate(entries):
        document_id = entry.get("id") or f"entry_{index}"
        title = entry.get("title", document_id)
        content = entry.get("content", "").strip()
        keywords = ", ".join(entry.get("keywords", []))
        language = entry.get("language", "en").strip().lower() or "en"

        if not content:
            logger.warning("Skipping entry '%s': empty content.", document_id)
            continue

        chunks = chunker.split(content)
        if not chunks:
            logger.warning("Skipping entry '%s': no chunks generated.", document_id)
            continue

        for chunk_index, chunk in enumerate(chunks):
            chunk_id = f"{document_id}_chunk_{chunk_index}"
            if chunk_id in seen_ids:
                logger.warning("Duplicate chunk id '%s'; skipping.", chunk_id)
                continue
            seen_ids.add(chunk_id)

            documents.append(chunk)
            ids.append(chunk_id)
            metadatas.append({
                "document_id": document_id,
                "title": title,
                "chunk_index": str(chunk_index),
                "keywords": keywords,
                "language": language,
            })

    if not documents:
        raise ValueError("No valid documents to ingest.")

    try:
        # Remove existing entries before upserting to avoid stale chunks when
        # documents shrink or ids change.
        existing_ids = collection.get(ids=ids).get("ids", [])
        if existing_ids:
            collection.delete(ids=existing_ids)
            logger.info("Removed %d existing chunks before re-ingestion.", len(existing_ids))

        collection.upsert(
            documents=documents,
            ids=ids,
            metadatas=metadatas,
        )
    except Exception as exc:
        raise RuntimeError(f"Failed to upsert chunks into Chroma: {exc}") from exc

    _write_stored_hash(hash_path, current_hash)

    logger.info(
        "Ingested %d documents as %d chunks into collection '%s'.",
        len(entries),
        len(documents),
        settings.chroma_collection_name,
    )

    language_counts: dict[str, int] = {}
    for meta in metadatas:
        language_counts[meta["language"]] = language_counts.get(meta["language"], 0) + 1
    logger.info("Chunks by language: %s", language_counts)


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Ingest the knowledge base into Chroma for RAG.",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="Re-ingest even if the knowledge base hash has not changed.",
    )
    parser.add_argument(
        "--verbose",
        action="store_true",
        help="Enable debug logging.",
    )
    args = parser.parse_args()

    if args.verbose:
        logging.getLogger().setLevel(logging.DEBUG)

    try:
        ingest(force=args.force)
    except Exception as exc:
        logger.error("Ingestion failed: %s", exc)
        sys.exit(1)


if __name__ == "__main__":
    main()
