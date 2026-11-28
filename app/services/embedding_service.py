"""Sentence-transformer embeddings with lazy model loading."""

from collections.abc import Sequence
import logging
from time import perf_counter

from sentence_transformers import SentenceTransformer

logger = logging.getLogger(__name__)


class EmbeddingService:
    def __init__(self, model_name) -> None:
        self._model_name = model_name
        self._model: SentenceTransformer | None = None

    def embed(self, texts: Sequence[str]) -> list[list[float]]:
        if not texts:
            logger.debug("Embedding skipped: no texts supplied")
            return []
        started = perf_counter()
        logger.debug("Embedding %d text(s) with model=%s", len(texts), self._model_name)
        vectors = self._get_model().encode(list(texts), normalize_embeddings=True)
        logger.debug(
            "Embedding complete: texts=%d vector_dimension=%d elapsed_ms=%.1f",
            len(texts),
            vectors.shape[-1] if len(vectors) else 0,
            (perf_counter() - started) * 1000,
        )
        return vectors.tolist()

    def _get_model(self) -> SentenceTransformer:
        if self._model is None:
            logger.info(
                "Loading embedding model=%s (first use may take a while)",
                self._model_name,
            )
            self._model = SentenceTransformer(self._model_name)
            logger.info("Embedding model loaded")
        return self._model
