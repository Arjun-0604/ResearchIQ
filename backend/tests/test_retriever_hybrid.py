import math
import unittest
from unittest.mock import patch, MagicMock
from langchain_core.documents import Document
from app.ai.retriever import _compute_lexical_overlap, _euclidean_to_cosine_relevance, search


class TestRetrieverHybrid(unittest.TestCase):
    def test_euclidean_to_cosine_relevance_calibration(self):
        """Verify mathematical correctness of Euclidean-to-cosine relevance conversion."""
        # Distance 0: identical vectors -> score 1.0
        self.assertAlmostEqual(_euclidean_to_cosine_relevance(0.0), 1.0, places=4)

        # Distance sqrt(2): orthogonal vectors (cos = 0) -> score 0.5
        self.assertAlmostEqual(_euclidean_to_cosine_relevance(math.sqrt(2)), 0.5, places=4)

        # Distance 2.0: opposite vectors (cos = -1) -> score 0.0
        self.assertAlmostEqual(_euclidean_to_cosine_relevance(2.0), 0.0, places=4)

        # Distance > 2.0: clamped to 0.0
        self.assertEqual(_euclidean_to_cosine_relevance(2.5), 0.0)

        # Distance < 0.0: clamped to 1.0
        self.assertEqual(_euclidean_to_cosine_relevance(-0.5), 1.0)

        # Monotonicity: smaller distance yields strictly higher relevance
        self.assertGreater(
            _euclidean_to_cosine_relevance(0.5),
            _euclidean_to_cosine_relevance(1.0)
        )
        self.assertGreater(
            _euclidean_to_cosine_relevance(1.0),
            _euclidean_to_cosine_relevance(1.5)
        )

    def test_compute_lexical_overlap_exact_and_partial(self):
        query = "machine learning models"
        text1 = "This paper surveys machine learning models for natural language processing."
        text2 = "This document discusses culinary recipes and baking techniques."

        score1 = _compute_lexical_overlap(query, text1)
        score2 = _compute_lexical_overlap(query, text2)

        self.assertEqual(score1, 1.0)
        self.assertEqual(score2, 0.0)

    @patch("app.ai.retriever.get_vectorstore")
    def test_search_applies_hybrid_ranking_and_deduplication(self, mock_get_vs):
        mock_vs = MagicMock()
        doc1 = MagicMock()
        doc1.page_content = "Machine learning models achieved high accuracy."
        doc1.metadata = {"document_id": "doc_1", "page": 1}

        doc2 = MagicMock()
        doc2.page_content = "Machine learning models achieved high accuracy."
        doc2.metadata = {"document_id": "doc_1", "page": 1}

        doc3 = MagicMock()
        doc3.page_content = "Unrelated culinary text about baking pies."
        doc3.metadata = {"document_id": "doc_2", "page": 2}

        mock_vs.similarity_search_with_relevance_scores.return_value = [
            (doc1, 0.85),
            (doc2, 0.85),
            (doc3, 0.80),
        ]
        mock_get_vs.return_value = mock_vs

        results = search(user_id="user_1", query="machine learning models", k=5)

        # Deduplication should ensure doc2 duplicate is removed
        self.assertEqual(len(results), 2)
        # doc1 should have high relevance score
        self.assertIn("relevance_score", results[0].metadata)
        self.assertGreater(results[0].metadata["relevance_score"], results[1].metadata["relevance_score"])


if __name__ == "__main__":
    unittest.main()
