import math
import time
import asyncio
import logging
from typing import Optional
from concurrent.futures import ThreadPoolExecutor
from langchain_core.documents import Document
from app.config.settings import settings

logger = logging.getLogger(__name__)


def sigmoid(z: float) -> float:
    """
    Numerically stable sigmoid function mapping raw real-valued logits to [0.0, 1.0].
    Clamps z to [-15.0, 15.0] to prevent arithmetic overflow.
    """
    try:
        z_clamped = max(-15.0, min(15.0, float(z)))
        return 1.0 / (1.0 + math.exp(-z_clamped))
    except (TypeError, ValueError, OverflowError):
        return 0.5


class CrossEncoderReranker:
    """
    Production-grade Cross-Encoder reranking engine for two-stage semantic retrieval:
    1. Evaluates candidate document chunks against the user query using full cross-attention.
    2. Runs inference in a bounded ThreadPoolExecutor (max_workers=2) to safeguard host CPU.
    3. Supports both synchronous `rerank()` and non-blocking `async_rerank()` via asyncio.wrap_future().
    4. Transforms unbounded logits via sigmoid for UI interpretability while preserving strict monotonic ordering.
    5. Features a state-based circuit breaker with graceful fallback to bi-encoder hybrid ranking.
    6. Supports clean executor shutdown during application lifespan teardown.
    """

    def __init__(self):
        self._model = None
        self._model_ready = False
        self._thread_pool: Optional[ThreadPoolExecutor] = ThreadPoolExecutor(
            max_workers=2, thread_name_prefix="reranker-worker"
        )
        self._consecutive_failures = 0
        self._max_consecutive_failures = 3
        self._circuit_open_until = 0.0
        self._cooldown_seconds = 60.0
        self._last_error = None
        self._is_shutdown = False

    @property
    def is_available(self) -> bool:
        if not settings.RERANKER_ENABLED:
            return False
        if self._is_shutdown or self._thread_pool is None:
            return False
        if time.time() < self._circuit_open_until:
            return False
        return self._model_ready and self._model is not None

    def init_model(self) -> bool:
        """
        Loads the cross-encoder model into RAM and executes a single warm-up inference pair.
        Safe to call during application startup or lazily on first retrieval request.
        """
        if not settings.RERANKER_ENABLED:
            logger.info("Cross-Encoder reranking is disabled via settings.")
            return False

        if self._model_ready and self._model is not None:
            return True

        try:
            logger.info(f"Loading Cross-Encoder model '{settings.RERANKER_MODEL}'...")
            from sentence_transformers import CrossEncoder
            self._model = CrossEncoder(settings.RERANKER_MODEL, max_length=512)
            # Execute dummy warm-up pair to trigger kernel initialization
            _ = self._model.predict([("warmup query", "warmup passage")], show_progress_bar=False)
            self._model_ready = True
            self._consecutive_failures = 0
            self._last_error = None
            logger.info(f"Cross-Encoder model '{settings.RERANKER_MODEL}' successfully initialized and warmed up.")
            return True
        except Exception as exc:
            self._model_ready = False
            self._model = None
            self._last_error = str(exc)
            logger.warning(
                f"Failed to initialize Cross-Encoder model '{settings.RERANKER_MODEL}'. "
                f"Retrieval will gracefully fall back to Euclidean-calibrated hybrid bi-encoder ranking. Error: {exc}"
            )
            return False

    def rerank(
        self,
        query: str,
        documents: list[Document],
        top_k: int = 5
    ) -> list[Document]:
        """
        Synchronous reranking interface for candidate documents.
        Maintains backward compatibility for synchronous callers and tests.
        """
        if not documents:
            return []

        if not self.is_available:
            return self._fallback_sort(documents, top_k)

        try:
            pairs = [(query, doc.page_content) for doc in documents]
            future = self._thread_pool.submit(self._predict_pairs, pairs)
            logits = future.result()
            return self._apply_scores_and_sort(documents, logits, top_k)

        except Exception as exc:
            return self._handle_failure(exc, documents, top_k)

    async def async_rerank(
        self,
        query: str,
        documents: list[Document],
        top_k: int = 5
    ) -> list[Document]:
        """
        Asynchronous, non-blocking reranking interface for candidate documents.
        Offloads inference to the bounded thread pool and awaits via asyncio.wrap_future(),
        ensuring the FastAPI asyncio event loop remains fully responsive for concurrent traffic.
        """
        if not documents:
            return []

        if not self.is_available:
            return self._fallback_sort(documents, top_k)

        try:
            pairs = [(query, doc.page_content) for doc in documents]
            future = self._thread_pool.submit(self._predict_pairs, pairs)
            # Wrap concurrent.futures.Future into asyncio.Future so await yields to the event loop
            logits = await asyncio.wrap_future(future)
            return self._apply_scores_and_sort(documents, logits, top_k)

        except Exception as exc:
            return self._handle_failure(exc, documents, top_k)

    def _predict_pairs(self, pairs: list[tuple[str, str]]) -> list[float]:
        return self._model.predict(pairs, show_progress_bar=False)

    def _apply_scores_and_sort(
        self,
        documents: list[Document],
        logits: list[float],
        top_k: int
    ) -> list[Document]:
        scored_docs: list[tuple[Document, float, float]] = []
        for doc, logit in zip(documents, logits):
            raw_logit = float(logit)
            norm_score = round(sigmoid(raw_logit), 4)

            # Enrich metadata while preserving existing bi-encoder signals
            doc.metadata["reranker_logit"] = round(raw_logit, 4)
            doc.metadata["reranker_score"] = norm_score
            doc.metadata["relevance_score"] = norm_score

            scored_docs.append((doc, norm_score, raw_logit))

        # Sort descending by raw logit / sigmoid score (strictly monotonic)
        scored_docs.sort(key=lambda item: item[2], reverse=True)

        # Reset failure counter on successful execution
        self._consecutive_failures = 0
        return [item[0] for item in scored_docs[:top_k]]

    def _handle_failure(
        self,
        exc: Exception,
        documents: list[Document],
        top_k: int
    ) -> list[Document]:
        self._consecutive_failures += 1
        self._last_error = str(exc)
        logger.warning(
            f"Cross-Encoder inference failed (failure {self._consecutive_failures}/{self._max_consecutive_failures}): {exc}. "
            f"Falling back to hybrid bi-encoder ranking."
        )
        if self._consecutive_failures >= self._max_consecutive_failures:
            self._circuit_open_until = time.time() + self._cooldown_seconds
            logger.error(f"Cross-Encoder circuit breaker tripped! Reranker disabled for {self._cooldown_seconds}s.")

        return self._fallback_sort(documents, top_k)

    @staticmethod
    def _fallback_sort(documents: list[Document], top_k: int) -> list[Document]:
        """
        Fallback ranker: sorts documents by pre-computed hybrid or relevance scores.
        """
        def _get_score(doc: Document) -> float:
            return float(doc.metadata.get("hybrid_score", doc.metadata.get("relevance_score", 0.0)))

        sorted_docs = sorted(documents, key=_get_score, reverse=True)
        return sorted_docs[:top_k]

    def shutdown(self, wait: bool = True):
        """
        Cleanly terminates worker threads during application shutdown.
        Guards against double-shutdown and handles uninitialized state gracefully.
        """
        if self._is_shutdown:
            return

        self._is_shutdown = True
        self._model_ready = False
        if self._thread_pool is not None:
            try:
                self._thread_pool.shutdown(wait=wait)
            except Exception as exc:
                logger.warning(f"Error shutting down reranker thread pool: {exc}")
            finally:
                self._thread_pool = None

    def get_status(self) -> dict:
        """
        Observability diagnostics for health checks and benchmarking.
        """
        circuit_open = time.time() < self._circuit_open_until
        return {
            "model_name": settings.RERANKER_MODEL,
            "enabled": settings.RERANKER_ENABLED,
            "ready": self._model_ready,
            "circuit_open": circuit_open,
            "consecutive_failures": self._consecutive_failures,
            "last_error": self._last_error,
            "is_shutdown": self._is_shutdown,
        }


# Global singleton instance
_reranker_instance: Optional[CrossEncoderReranker] = None


def get_reranker() -> CrossEncoderReranker:
    global _reranker_instance
    if _reranker_instance is None:
        _reranker_instance = CrossEncoderReranker()
    return _reranker_instance


def init_reranker() -> bool:
    """Convenience helper for application lifespan startup."""
    return get_reranker().init_model()


def shutdown_reranker(wait: bool = True):
    """Convenience helper for application lifespan shutdown."""
    global _reranker_instance
    if _reranker_instance is not None:
        _reranker_instance.shutdown(wait=wait)
