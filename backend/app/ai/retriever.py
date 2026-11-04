import re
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
    1. Filters by user collection and optional document_ids.
    2. Retrieves candidate chunks using vector similarity.
    3. Applies hybrid lexical re-ranking (dense semantic similarity + keyword overlap).
    4. Deduplicates overlapping chunks.
    5. Returns the top-k highest scoring chunks with relevance metadata.
    """
    vectorstore = get_vectorstore(user_id)
    where_filter = None
    if document_ids:
        if len(document_ids) == 1:
            where_filter = {"document_id": document_ids[0]}
        else:
            where_filter = {"document_id": {"$in": document_ids}}

    fetch_k = min(k * 3, 20)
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

    scored_docs: list[tuple[Document, float]] = []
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
            doc.metadata["relevance_score"] = hybrid_score
            doc.metadata["dense_score"] = round(dense_score, 4)
            scored_docs.append((doc, hybrid_score))

    # Sort descending by hybrid score
    scored_docs.sort(key=lambda x: x[1], reverse=True)
    return [d[0] for d in scored_docs[:k]]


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
