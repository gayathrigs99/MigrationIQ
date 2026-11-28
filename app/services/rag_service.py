"""Retrieval over the migration knowledge base, backed by ChromaDB."""

from collections.abc import Sequence
import logging
from pathlib import Path
from time import perf_counter


from chromadb.api.models.Collection import Collection

from constants.constants import COLLECTION_NAME
from schemas.migration import DetectedConstruct, KnowledgeCategory, KnowledgeReference
from services.chunking import KnowledgeChunk, load_knowledge_chunks
from services.embedding_service import EmbeddingService


_GENERAL_QUERY = "Oracle to PostgreSQL migration best practices and common pitfalls"
logger = logging.getLogger(__name__)


class RagService:
    def __init__(
        self,
        embedder: EmbeddingService,
        collection: Collection,
        *,
        results_per_construct: int = 2,
        max_references: int = 8,
    ) -> None:
        self._embedder = embedder
        self._collection = collection
        self._results_per_construct = results_per_construct
        self._max_references = max_references

    # --- ingestion ---------------------------------------------------------

    def ingest_directory(self, directory: Path) -> int:
        logger.info("ChromaDB ingestion: reading Markdown knowledge files from %s", directory)
        chunks = load_knowledge_chunks(directory)
        logger.info("ChromaDB ingestion: parsed %d chunks", len(chunks))
        self.ingest(chunks)
        logger.info("ChromaDB ingestion: collection now contains %d chunks", self.collection_count())
        return len(chunks)

    def collection_count(self) -> int:
        """Return the number of knowledge chunks currently stored."""
        count = self._collection.count()
        logger.debug("ChromaDB collection=%s count=%d", COLLECTION_NAME, count)
        return count

    def search(self, query: str, limit: int = 5) -> list[KnowledgeReference]:
        """Find the most relevant knowledge chunks for a natural language query."""
        if not query.strip():
            return []
        logger.info("ChromaDB search: query length=%d, result limit=%d", len(query), limit)
        started = perf_counter()
        result = self._collection.query(
            query_embeddings=self._embedder.embed([query]),
            n_results=limit,
            include=["documents", "metadatas", "distances"],
        )
        references = [
            KnowledgeReference(
                source=metadata["source"],
                section=metadata["section"],
                content=document,
                score=1.0 - distance,
            )
            for document, metadata, distance in zip(
                result["documents"][0], result["metadatas"][0], result["distances"][0]
            )
        ]
        logger.info(
            "ChromaDB search complete: returned=%d best_cosine_similarity=%s elapsed_ms=%.1f",
            len(references),
            f"{max((reference.score for reference in references), default=0.0):.3f}" if references else "n/a",
            (perf_counter() - started) * 1000,
        )
        return references

    def ingest(self, chunks: Sequence[KnowledgeChunk]) -> None:
        """Idempotent: replaces everything previously stored for the given sources."""
        if not chunks:
            logger.warning("ChromaDB ingestion skipped: no chunks were found")
            return
        logger.info(
            "ChromaDB upsert: %d chunks across %d source files",
            len(chunks),
            len({chunk.source for chunk in chunks}),
        )
        sources = {chunk.source for chunk in chunks}
        for source in sources:
            self._collection.delete(where={"source": source})
        self._collection.upsert(
            ids=[chunk.chunk_id for chunk in chunks],
            documents=[chunk.text for chunk in chunks],
            embeddings=self._embedder.embed([chunk.text for chunk in chunks]),
            metadatas=[
                {"source": chunk.source, "section": chunk.section, "category": chunk.category.value}
                for chunk in chunks
            ],
        )
        logger.info("ChromaDB upsert complete: chunks=%d sources=%d", len(chunks), len(sources))

    # --- retrieval ---------------------------------------------------------

    def retrieve_for_constructs(
        self, constructs: Sequence[DetectedConstruct]
    ) -> list[KnowledgeReference]:
        """One metadata-filtered query per construct, merged and de-duplicated."""
        if not constructs:
            logger.info("ChromaDB retrieval: no constructs detected; using general query")
            return self._search(_GENERAL_QUERY, [], self._max_references)

        candidates = [
            reference
            for construct in constructs
            for reference in self._search(
                _construct_query(construct), [construct.category], self._results_per_construct
            )
        ]
        references = _best_unique(candidates)[: self._max_references]
        logger.info("ChromaDB retrieval: selected %d unique references", len(references))
        return references

    def _search(
        self, query: str, categories: Sequence[KnowledgeCategory], limit: int
    ) -> list[KnowledgeReference]:
        where = {"category": {"$in": [c.value for c in categories]}} if categories else None
        logger.debug("ChromaDB query: category_filter=%s, limit=%d", where, limit)
        result = self._collection.query(
            query_embeddings=self._embedder.embed([query]), n_results=limit, where=where
        )
        return [
            KnowledgeReference(
                source=metadata["source"],
                section=metadata["section"],
                content=document,
                score=1.0 - distance,
            )
            for document, metadata, distance in zip(
                result["documents"][0], result["metadatas"][0], result["distances"][0]
            )
        ]


def _construct_query(construct: DetectedConstruct) -> str:
    return f"Oracle {construct.name}: {construct.description}. PostgreSQL equivalent."


def _best_unique(references: Sequence[KnowledgeReference]) -> list[KnowledgeReference]:
    best: dict[tuple[str, str], KnowledgeReference] = {}
    for reference in references:
        key = (reference.source, reference.section)
        if key not in best or reference.score > best[key].score:
            best[key] = reference
    return sorted(best.values(), key=lambda reference: reference.score, reverse=True)
