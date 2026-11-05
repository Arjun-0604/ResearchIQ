import re
import asyncio
import logging
import warnings
from typing import Optional
from langchain_chroma import Chroma
from langchain_core.documents import Document
from app.config.settings import settings
from app.ai.embeddings import get_embeddings

warnings.filterwarnings("ignore", message=".*Relevance scores must be between 0 and 1.*")

logger = logging.getLogger(__name__)


def _euclidean_to_cosine_relevance(distance: float) -> float:
    """
    Mathematically exact conversion of Euclidean distance d in [0, 2]
    between unit-normalized embeddings to cosine relevance in [0, 1]:
      cos(theta) = 1.0 - (d^2) / 2.0
      normalized_relevance = (cos(theta) + 1.0) / 2.0 = 1.0 - (d^2) / 4.0
    Clamped to [0.0, 1.0] for numerical stability.
    """
    try:
        d = max(0.0, float(distance))
        if d >= 2.0:
            return 0.0
        return max(0.0, min(1.0, 1.0 - (d * d) / 4.0))
    except (TypeError, ValueError):
        return 0.0


def get_vectorstore(user_id: str) -> Chroma:
    """
    Returns a persistent Chroma vectorstore instance isolated for the given user
    with mathematically calibrated Euclidean-to-cosine relevance conversion.
    """
    return Chroma(
        collection_name=f"user_{user_id}",
        persist_directory=settings.CHROMA_PERSIST_DIRECTORY,
        embedding_function=get_embeddings(),
        relevance_score_fn=_euclidean_to_cosine_relevance,
    )


def add_documents(user_id: str, chunks: list[Document], document_id: str):
    """
    Adds document chunks to the user's isolated Chroma vectorstore collection.
    """
    vectorstore = get_vectorstore(user_id)
    vectorstore.add_documents(chunks)


def _compute_lexical_overlap(query: str, text: str) -> float:
    """
    Computes normalized keyword/token overlap between user query and chunk text.
    """
    if not query or not text:
        return 0.0
    if not isinstance(text, str):
        text = str(text)
    if not isinstance(query, str):
        query = str(query)
    query_tokens = set(re.findall(r"\w+", query.lower()))
    if not query_tokens:
        return 0.0
    text_tokens = set(re.findall(r"\w+", text.lower()))
    return len(query_tokens & text_tokens) / len(query_tokens)


def search(
    user_id: str,
    query: str,
    k: int = 5,
    document_ids: Optional[list[str]] = None,
    score_threshold: float = 0.0
) -> list[Document]:
    """
    Advanced semantic retrieval pipeline:
    1. Validates strict integer bounds (1 <= k <= 25).
    2. Filters by user collection and optional document_ids.
    3. Retrieves candidate pool using candidate formula: fetch_k = min(max(k * multiplier, min_pool), max_pool).
    4. Deduplicates overlapping chunks and computes dense + lexical signals.
    5. Applies Cross-Encoder reranking over the full candidate pool when available.
    6. Falls back gracefully to calibrated hybrid bi-encoder ranking if reranker is unavailable.
    7. Returns top-k highest scoring chunks with enriched relevance metadata.
    """
    if isinstance(k, bool) or not isinstance(k, int) or k < 1 or k > 25:
        raise ValueError(f"Retrieval parameter 'k' must be a strict integer between 1 and 25 (received {k!r})")

    vectorstore = get_vectorstore(user_id)
    where_filter = None
    if document_ids:
        if len(document_ids) == 1:
            where_filter = {"document_id": document_ids[0]}
        else:
            where_filter = {"document_id": {"$in": document_ids}}

    fetch_k = min(
        max(k * settings.RERANKER_CANDIDATE_MULTIPLIER, settings.RERANKER_MIN_CANDIDATES),
        settings.RERANKER_MAX_CANDIDATES
    )
    try:
        # Retrieve candidates with relevance scores
        results_with_scores = vectorstore.similarity_search_with_relevance_scores(
            query,
            k=fetch_k,
            filter=where_filter
        )
    except Exception as e:
        logger.warning(f"similarity_search_with_relevance_scores failed, falling back to standard search: {e}")
        docs = vectorstore.similarity_search(query, k=k, filter=where_filter)
        return docs[:k]

    candidate_docs: list[Document] = []
    seen_contents = set()

    for doc, dense_score in results_with_scores:
        # Normalization guard
        dense_score = max(0.0, min(1.0, float(dense_score)))

        # Deduplicate identical or near-identical text
        content_hash = doc.page_content.strip()[:100]
        if content_hash in seen_contents:
            continue
        seen_contents.add(content_hash)

        # Hybrid lexical score
        lexical_score = _compute_lexical_overlap(query, doc.page_content)
        # Weighted hybrid score: 70% dense semantic + 30% lexical keyword
        hybrid_score = round(0.70 * dense_score + 0.30 * lexical_score, 4)

        if hybrid_score >= score_threshold:
            doc.metadata["dense_score"] = round(dense_score, 4)
            doc.metadata["lexical_score"] = round(lexical_score, 4)
            doc.metadata["hybrid_score"] = hybrid_score
            doc.metadata["relevance_score"] = hybrid_score
            candidate_docs.append(doc)

    if not candidate_docs:
        return []

    # Two-stage retrieval: Apply Cross-Encoder reranking over candidate pool
    from app.ai.reranker import get_reranker
    reranker = get_reranker()
    if reranker.is_available:
        return reranker.rerank(query, candidate_docs, top_k=k)

    # Safe Fallback: Sort descending by hybrid score if reranker is disabled or failing
    candidate_docs.sort(key=lambda d: d.metadata.get("hybrid_score", 0.0), reverse=True)
    return candidate_docs[:k]


async def async_search(
    user_id: str,
    query: str,
    k: int = 5,
    document_ids: Optional[list[str]] = None,
    score_threshold: float = 0.0
) -> list[Document]:
    """
    Asynchronous semantic retrieval pipeline:
    1. Validates strict integer bounds (1 <= k <= 25).
    2. Offloads vectorstore search to worker thread, preventing event loop blocking.
    3. Retrieves candidate pool: fetch_k = min(max(k * multiplier, min_pool), max_pool).
    4. Deduplicates overlapping chunks and computes dense + lexical signals.
    5. Non-blockingly awaits Cross-Encoder reranking via async_rerank() over candidate pool.
    6. Falls back gracefully to calibrated hybrid bi-encoder ranking if reranker is unavailable.
    7. Returns top-k highest scoring chunks with enriched relevance metadata.
    """
    if isinstance(k, bool) or not isinstance(k, int) or k < 1 or k > 25:
        raise ValueError(f"Retrieval parameter 'k' must be a strict integer between 1 and 25 (received {k!r})")

    vectorstore = get_vectorstore(user_id)
    where_filter = None
    if document_ids:
        if len(document_ids) == 1:
            where_filter = {"document_id": document_ids[0]}
        else:
            where_filter = {"document_id": {"$in": document_ids}}

    fetch_k = min(
        max(k * settings.RERANKER_CANDIDATE_MULTIPLIER, settings.RERANKER_MIN_CANDIDATES),
        settings.RERANKER_MAX_CANDIDATES
    )
    try:
        results_with_scores = await asyncio.to_thread(
            vectorstore.similarity_search_with_relevance_scores,
            query,
            k=fetch_k,
            filter=where_filter
        )
    except Exception as e:
        logger.warning(f"similarity_search_with_relevance_scores failed, falling back to standard search: {e}")
        docs = await asyncio.to_thread(vectorstore.similarity_search, query, k=k, filter=where_filter)
        return docs[:k]

    candidate_docs: list[Document] = []
    seen_contents = set()

    for doc, dense_score in results_with_scores:
        dense_score = max(0.0, min(1.0, float(dense_score)))
        content_hash = doc.page_content.strip()[:100]
        if content_hash in seen_contents:
            continue
        seen_contents.add(content_hash)

        lexical_score = _compute_lexical_overlap(query, doc.page_content)
        hybrid_score = round(0.70 * dense_score + 0.30 * lexical_score, 4)

        if hybrid_score >= score_threshold:
            doc.metadata["dense_score"] = round(dense_score, 4)
            doc.metadata["lexical_score"] = round(lexical_score, 4)
            doc.metadata["hybrid_score"] = hybrid_score
            doc.metadata["relevance_score"] = hybrid_score
            candidate_docs.append(doc)

    if not candidate_docs:
        return []

    # Two-stage retrieval: Apply non-blocking asynchronous Cross-Encoder reranking
    from app.ai.reranker import get_reranker
    reranker = get_reranker()
    if reranker.is_available:
        return await reranker.async_rerank(query, candidate_docs, top_k=k)

    # Safe Fallback: Sort descending by hybrid score if reranker is disabled or failing
    candidate_docs.sort(key=lambda d: d.metadata.get("hybrid_score", 0.0), reverse=True)
    return candidate_docs[:k]


def delete_document_vectors(user_id: str, document_id: str):
    """
    Deletes all vector embeddings associated with a specific document ID in the user's collection.
    """
    try:
        vectorstore = get_vectorstore(user_id)
        if hasattr(vectorstore, "_collection") and vectorstore._collection is not None:
            vectorstore._collection.delete(where={"document_id": document_id})
    except Exception as e:
        logger.warning(f"Failed to delete vectors for document {document_id}: {e}")


def delete_user_collection(user_id: str):
    """
    Deletes the ChromaDB collection and all indexed vectors for the given user.
    """
    try:
        vectorstore = get_vectorstore(user_id)
        if hasattr(vectorstore, "delete_collection"):
            vectorstore.delete_collection()
        elif hasattr(vectorstore, "_client") and vectorstore._client is not None:
            vectorstore._client.delete_collection(f"user_{user_id}")
    except Exception as e:
        logger.warning(f"Failed to delete collection for user {user_id}: {e}")
