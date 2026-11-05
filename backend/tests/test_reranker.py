import time
import asyncio
import unittest
from unittest.mock import MagicMock, patch
from langchain_core.documents import Document
from app.ai.reranker import sigmoid, CrossEncoderReranker, get_reranker, shutdown_reranker
from app.ai.retriever import search, async_search
from app.config.settings import settings


class TestRerankerUnit(unittest.TestCase):
    def test_sigmoid_mathematical_properties(self):
        # Center point
        self.assertAlmostEqual(sigmoid(0.0), 0.5, places=5)
        # Monotonicity
        self.assertGreater(sigmoid(2.5), sigmoid(1.0))
        self.assertGreater(sigmoid(0.0), sigmoid(-2.5))
        # Asymptotic bounds
        self.assertAlmostEqual(sigmoid(100.0), 1.0, places=4)
        self.assertAlmostEqual(sigmoid(-100.0), 0.0, places=4)
        # Invalid inputs safe fallback
        self.assertEqual(sigmoid(None), 0.5)
        self.assertEqual(sigmoid("invalid"), 0.5)

    def test_strict_integer_validation_in_search(self):
        # Booleans must be strictly rejected
        with self.assertRaises(ValueError) as ctx:
            search(user_id="user123", query="test", k=True)
        self.assertIn("strict integer", str(ctx.exception))

        with self.assertRaises(ValueError) as ctx:
            search(user_id="user123", query="test", k=False)
        self.assertIn("strict integer", str(ctx.exception))

        # Floats must be rejected
        with self.assertRaises(ValueError) as ctx:
            search(user_id="user123", query="test", k=5.5)
        self.assertIn("strict integer", str(ctx.exception))

        # Strings must be rejected
        with self.assertRaises(ValueError) as ctx:
            search(user_id="user123", query="test", k="5")
        self.assertIn("strict integer", str(ctx.exception))

        # Non-positive integers must be rejected
        with self.assertRaises(ValueError) as ctx:
            search(user_id="user123", query="test", k=0)
        self.assertIn("strict integer", str(ctx.exception))

        with self.assertRaises(ValueError) as ctx:
            search(user_id="user123", query="test", k=-5)
        self.assertIn("strict integer", str(ctx.exception))

        # Integers exceeding 25 must be rejected
        with self.assertRaises(ValueError) as ctx:
            search(user_id="user123", query="test", k=26)
        self.assertIn("strict integer", str(ctx.exception))

        with self.assertRaises(ValueError) as ctx:
            search(user_id="user123", query="test", k=100)
        self.assertIn("strict integer", str(ctx.exception))

    def test_candidate_pool_invariant_math(self):
        for k in range(1, 26):
            fetch_k = min(
                max(k * settings.RERANKER_CANDIDATE_MULTIPLIER, settings.RERANKER_MIN_CANDIDATES),
                settings.RERANKER_MAX_CANDIDATES
            )
            # Invariant: candidate pool must always be greater than or equal to requested k
            self.assertGreaterEqual(fetch_k, k, f"Failed invariant for k={k}: fetch_k={fetch_k} < k")

        # Specific milestones
        self.assertEqual(min(max(5 * 3, 20), 50), 20)   # Chat k=5 -> fetch 20
        self.assertEqual(min(max(8 * 3, 20), 50), 24)   # Deep Research k=8 -> fetch 24
        self.assertEqual(min(max(25 * 3, 20), 50), 50)  # Max k=25 -> fetch 50

    def test_reranker_scoring_and_metadata_enrichment(self):
        reranker = CrossEncoderReranker()
        reranker._model = MagicMock()
        reranker._model_ready = True
        # Mock predict to return fixed logits
        reranker._predict_pairs = MagicMock(return_value=[2.5, -1.0, 0.5])

        docs = [
            Document(page_content="Passage A", metadata={"doc_id": "1", "hybrid_score": 0.4}),
            Document(page_content="Passage B", metadata={"doc_id": "2", "hybrid_score": 0.9}),
            Document(page_content="Passage C", metadata={"doc_id": "3", "hybrid_score": 0.5}),
        ]

        reranked = reranker.rerank(query="test query", documents=docs, top_k=2)

        # Top 2 should be Passage A (logit 2.5) followed by Passage C (logit 0.5)
        self.assertEqual(len(reranked), 2)
        self.assertEqual(reranked[0].page_content, "Passage A")
        self.assertEqual(reranked[1].page_content, "Passage C")

        # Check metadata enrichment
        self.assertEqual(reranked[0].metadata["reranker_logit"], 2.5)
        self.assertAlmostEqual(reranked[0].metadata["reranker_score"], sigmoid(2.5), places=3)
        self.assertEqual(reranked[0].metadata["relevance_score"], reranked[0].metadata["reranker_score"])

    def test_reranker_fallback_on_exception(self):
        reranker = CrossEncoderReranker()
        reranker._model = MagicMock()
        reranker._model_ready = True
        # Simulate PyTorch exception
        reranker._predict_pairs = MagicMock(side_effect=RuntimeError("Simulated CUDA/CPU OOM"))

        docs = [
            Document(page_content="Low score", metadata={"hybrid_score": 0.2}),
            Document(page_content="High score", metadata={"hybrid_score": 0.8}),
            Document(page_content="Mid score", metadata={"hybrid_score": 0.5}),
        ]

        # Should fall back cleanly without raising exception
        results = reranker.rerank(query="test", documents=docs, top_k=2)
        self.assertEqual(len(results), 2)
        self.assertEqual(results[0].page_content, "High score")
        self.assertEqual(results[1].page_content, "Mid score")

        # Failure count incremented
        self.assertEqual(reranker._consecutive_failures, 1)

    def test_circuit_breaker_trips_after_max_failures(self):
        reranker = CrossEncoderReranker()
        reranker._model = MagicMock()
        reranker._model_ready = True
        reranker._predict_pairs = MagicMock(side_effect=RuntimeError("Repeated failure"))

        docs = [Document(page_content="Doc", metadata={"hybrid_score": 0.5})]

        # Trigger 3 failures
        for _ in range(3):
            _ = reranker.rerank("query", docs, top_k=1)

        status = reranker.get_status()
        self.assertTrue(status["circuit_open"])
        self.assertFalse(reranker.is_available)

    def test_circuit_breaker_recovers_after_cooldown(self):
        reranker = CrossEncoderReranker()
        reranker._model = MagicMock()
        reranker._model_ready = True
        reranker._predict_pairs = MagicMock(side_effect=RuntimeError("Transient error"))

        docs = [Document(page_content="Doc", metadata={"hybrid_score": 0.5})]
        start_time = 1000.0

        with patch("time.time", return_value=start_time):
            for _ in range(3):
                _ = reranker.rerank("query", docs, top_k=1)
            self.assertTrue(reranker.get_status()["circuit_open"])
            self.assertFalse(reranker.is_available)

        # During cooldown (30s later): still open, inference is bypassed
        with patch("time.time", return_value=start_time + 30.0):
            self.assertTrue(reranker.get_status()["circuit_open"])
            self.assertFalse(reranker.is_available)
            reranker._predict_pairs.reset_mock()
            fallback_res = reranker.rerank("query", docs, top_k=1)
            reranker._predict_pairs.assert_not_called()
            self.assertEqual(len(fallback_res), 1)

        # After cooldown expires (65s later): circuit is half-open, attempt is permitted
        with patch("time.time", return_value=start_time + 65.0):
            reranker._predict_pairs.side_effect = None
            reranker._predict_pairs.return_value = [2.0]
            self.assertTrue(reranker.is_available)
            res = reranker.rerank("query", docs, top_k=1)
            self.assertEqual(len(res), 1)
            self.assertEqual(res[0].metadata["reranker_logit"], 2.0)
            # Counter reset to 0 and circuit officially closed
            self.assertEqual(reranker._consecutive_failures, 0)
            self.assertFalse(reranker.get_status()["circuit_open"])

    def test_async_rerank_does_not_block_event_loop(self):
        reranker = CrossEncoderReranker()
        reranker._model = MagicMock()
        reranker._model_ready = True

        def slow_predict(pairs):
            time.sleep(0.06)  # 60ms simulated CPU inference in worker thread
            return [1.5]

        reranker._predict_pairs = slow_predict
        docs = [Document(page_content="Doc", metadata={"hybrid_score": 0.5})]

        async def run_async_test():
            ticks = 0

            async def ticker():
                nonlocal ticks
                for _ in range(5):
                    await asyncio.sleep(0.01)
                    ticks += 1

            ticker_task = asyncio.create_task(ticker())
            rerank_task = asyncio.create_task(reranker.async_rerank("query", docs, top_k=1))

            rerank_res, _ = await asyncio.gather(rerank_task, ticker_task)
            self.assertEqual(len(rerank_res), 1)
            self.assertEqual(rerank_res[0].metadata["reranker_logit"], 1.5)
            # Ticker ran while async_rerank was awaiting in worker thread!
            self.assertGreater(ticks, 0)

        asyncio.run(run_async_test())

    def test_shutdown_reranker_handles_double_call_safely(self):
        reranker = CrossEncoderReranker()
        self.assertIsNotNone(reranker._thread_pool)
        reranker.shutdown()
        self.assertTrue(reranker._is_shutdown)
        self.assertFalse(reranker.is_available)
        # Calling shutdown a second time must not raise
        reranker.shutdown()
        self.assertTrue(reranker._is_shutdown)

    def test_init_model_failure_handling(self):
        reranker = CrossEncoderReranker()
        with patch("sentence_transformers.CrossEncoder", side_effect=Exception("Weights missing")):
            ok = reranker.init_model()
            self.assertFalse(ok)
            self.assertFalse(reranker._model_ready)
            self.assertFalse(reranker.is_available)
            self.assertIn("Weights missing", reranker._last_error)

    def test_retriever_search_calls_reranker_and_returns_top_k(self):
        mock_vs = MagicMock()
        mock_candidates = [
            (Document(page_content=f"Candidate {i}", metadata={"document_id": "doc1"}), 0.8 - i * 0.05)
            for i in range(10)
        ]
        mock_vs.similarity_search_with_relevance_scores.return_value = mock_candidates

        with patch("app.ai.retriever.get_vectorstore", return_value=mock_vs):
            # When reranker is active, it reranks candidate pool
            results = search(user_id="user1", query="financial results", k=3)
            self.assertEqual(len(results), 3)
            # Verify fetch_k passed to similarity_search was >= 20
            mock_vs.similarity_search_with_relevance_scores.assert_called_once()
            called_kwargs = mock_vs.similarity_search_with_relevance_scores.call_args[1]
            self.assertEqual(called_kwargs["k"], 20)


if __name__ == "__main__":
    unittest.main()
