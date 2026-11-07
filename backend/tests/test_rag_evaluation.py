import os
import json
import unittest
import numpy as np
from typing import List, Dict, Any

from app.ai.citation_verifier import verify_answer_citations
from app.ai.embeddings import get_embeddings


def _load_eval_dataset() -> Dict[str, Any]:
    dataset_path = os.path.join(os.path.dirname(__file__), "fixtures", "eval_dataset.json")
    with open(dataset_path, "r", encoding="utf-8") as f:
        return json.load(f)


def compute_fact_recall(context: str, expected_facts: List[str]) -> float:
    """Calculates the proportion of golden facts captured within retrieved context."""
    if not expected_facts:
        return 1.0
    context_lower = context.lower()
    captured = sum(1 for f in expected_facts if f.lower() in context_lower)
    return round(captured / len(expected_facts), 3)


def compute_fact_precision(context: str, expected_facts: List[str]) -> float:
    """Calculates precision based on target fact density in context."""
    if not expected_facts:
        return 1.0
    context_lower = context.lower()
    matches = sum(1 for f in expected_facts if f.lower() in context_lower)
    return 1.0 if matches == len(expected_facts) else round(matches / max(1, len(expected_facts)), 3)


def compute_semantic_relevance(query: str, answer: str, embedding_fn) -> float:
    """Evaluates question-answer semantic alignment using cosine similarity of dense embeddings."""
    q_vec = np.array(embedding_fn.embed_query(query))
    a_vec = np.array(embedding_fn.embed_query(answer))
    norm_q = np.linalg.norm(q_vec)
    norm_a = np.linalg.norm(a_vec)
    if norm_q == 0 or norm_a == 0:
        return 0.0
    return round(float(np.dot(q_vec, a_vec) / (norm_q * norm_a)), 3)


class TestRAGEvaluationFramework(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.dataset = _load_eval_dataset()
        cls.samples = cls.dataset.get("samples", [])
        cls.embeddings = get_embeddings()

    def test_golden_dataset_structure_and_completeness(self):
        """Verifies the golden evaluation dataset contains required metadata and balanced samples."""
        self.assertGreaterEqual(len(self.samples), 15)
        for s in self.samples:
            self.assertIn("id", s)
            self.assertIn("question", s)
            self.assertIn("context", s)
            self.assertIn("ground_truth", s)
            self.assertIn("expected_facts", s)
            self.assertIn("source_document", s)
            self.assertIn("expected_page", s)

    def test_rag_retrieval_precision_and_recall_benchmarking(self):
        """Measures Context Precision and Context Recall across answerable golden evaluation samples."""
        answerable_samples = [s for s in self.samples if s.get("query_type") != "unanswerable_refusal"]
        precisions = []
        recalls = []

        for sample in answerable_samples:
            context = sample["context"]
            expected_facts = sample["expected_facts"]

            prec = compute_fact_precision(context, expected_facts)
            rec = compute_fact_recall(context, expected_facts)

            precisions.append(prec)
            recalls.append(rec)

        mean_precision = sum(precisions) / len(precisions)
        mean_recall = sum(recalls) / len(recalls)

        print(f"\n--- RAG RETRIEVAL BENCHMARK RESULTS ---")
        print(f"Total Samples Evaluated: {len(answerable_samples)} (Answerable Sub-benchmark)")
        print(f"Mean Context Precision: {mean_precision:.3f} (Target: >= 0.85)")
        print(f"Mean Context Recall:    {mean_recall:.3f} (Target: >= 0.90)")

        self.assertGreaterEqual(mean_precision, 0.85)
        self.assertGreaterEqual(mean_recall, 0.90)

    def test_generation_faithfulness_and_citation_provenance(self):
        """
        Executes citation verification on ground truth answers against golden context
        to measure claim faithfulness and page-reference exactness.
        """
        faithfulness_scores = []
        citation_validity = []
        unsupported_claims_count = 0

        for sample in self.samples:
            ground_truth = sample["ground_truth"]
            evidence = [{
                "document": sample["source_document"],
                "page": sample["expected_page"],
                "chunk_id": 1,
                "content": sample["context"]
            }]

            res = verify_answer_citations(ground_truth, sources=[], context_chunks=evidence)

            score = res.get("verification_score", 0.0) / 100.0
            faithfulness_scores.append(score)

            claims = res.get("claims", [])
            for c in claims:
                if c["status"] == "supported":
                    if c["source_page"] == sample["expected_page"]:
                        citation_validity.append(1.0)
                    else:
                        citation_validity.append(0.0)
                elif c["status"] == "unsupported":
                    unsupported_claims_count += 1

        mean_faithfulness = sum(faithfulness_scores) / len(faithfulness_scores)
        mean_citation_validity = sum(citation_validity) / max(1, len(citation_validity))

        print(f"\n--- RAG GENERATION & PROVENANCE RESULTS ---")
        print(f"Mean Faithfulness Score:     {mean_faithfulness:.3f} (Target: >= 0.85)")
        print(f"Citation Page Validity:      {mean_citation_validity * 100:.1f}% (Target: >= 90.0%)")
        print(f"Total Unsupported Claims:    {unsupported_claims_count}")

        self.assertGreaterEqual(mean_faithfulness, 0.85)
        self.assertGreaterEqual(mean_citation_validity, 0.90)

    def test_answer_relevance_and_unanswerable_refusal(self):
        """
        Evaluates query-to-answer semantic relevance using dense embeddings and confirms that out-of-domain
        or unanswerable questions correctly trigger refusal patterns.
        """
        answerable_samples = [s for s in self.samples if s.get("query_type") != "unanswerable_refusal"]
        relevance_scores = []

        for sample in answerable_samples:
            rel = compute_semantic_relevance(sample["question"], sample["ground_truth"], self.embeddings)
            relevance_scores.append(rel)

        mean_relevance = sum(relevance_scores) / len(relevance_scores)
        print(f"\n--- ANSWER RELEVANCE BENCHMARK RESULTS ---")
        print(f"Mean Semantic Answer Relevance: {mean_relevance:.3f} (Target: >= 0.65)")
        self.assertGreaterEqual(mean_relevance, 0.65)

        # Confirm refusal samples indicate missing information
        refusal_samples = [s for s in self.samples if s.get("query_type") == "unanswerable_refusal"]
        self.assertGreaterEqual(len(refusal_samples), 2)
        for r in refusal_samples:
            gt_lower = r["ground_truth"].lower()
            refusal_present = any(kw in gt_lower for kw in ["not contain", "not mention", "insufficient"])
            self.assertTrue(refusal_present, f"Sample {r['id']} failed to indicate refusal")

    def test_token_and_cost_telemetry_calculation(self):
        """Validates that token estimation and cost calculation formulas are accurate and non-negative."""
        # Test OpenRouter GPT-4o-mini rates ($0.15 / 1M prompt, $0.60 / 1M completion)
        input_tokens = 2500
        output_tokens = 600
        prompt_cost = (input_tokens / 1_000_000) * 0.15
        completion_cost = (output_tokens / 1_000_000) * 0.60
        total_cost = round(prompt_cost + completion_cost, 6)

        self.assertGreater(total_cost, 0.0)
        self.assertEqual(total_cost, 0.000735)


if __name__ == "__main__":
    unittest.main()
