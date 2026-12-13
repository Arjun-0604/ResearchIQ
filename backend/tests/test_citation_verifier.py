import unittest
from app.ai.citation_verifier import _split_into_claims, verify_answer_citations


class TestCitationVerifier(unittest.TestCase):
    def test_split_into_claims_filters_markdown_and_short_fragments(self):
        text = """
        # Executive Summary
        Artificial intelligence models have demonstrated notable improvements in retrieval augmented generation.
        Here is a breakdown:
        * The transformer architecture was introduced in 2017.
        * What is the impact?
        * In benchmarks, the accuracy reached 89.4% on standard benchmarks.
        """
        claims = _split_into_claims(text)
        self.assertGreater(len(claims), 0)
        # Should filter out questions
        for c in claims:
            self.assertFalse(c.endswith("?"))
            self.assertGreater(len(c), 20)

    def test_empty_answer_returns_full_verification(self):
        result = verify_answer_citations("", sources=[])
        self.assertTrue(result["verified"])
        self.assertEqual(result["total_claims"], 0)
        self.assertEqual(result["verification_score"], 100.0)

    def test_unsupported_when_no_evidence(self):
        answer = "Quantum computing relies on qubits to achieve exponential speedups over classical computing systems."
        result = verify_answer_citations(answer, sources=[])
        self.assertFalse(result["verified"])
        self.assertEqual(result["verification_score"], 0.0)
        self.assertEqual(result["unsupported_claims"], 1)

    def test_supported_claim_with_exact_lexical_match(self):
        evidence = [{
            "document": "test_paper.pdf",
            "page": 1,
            "content": "Deep learning models have demonstrated notable improvements in retrieval augmented generation across technical benchmarks."
        }]
        answer = "Deep learning models have demonstrated notable improvements in retrieval augmented generation."
        result = verify_answer_citations(answer, sources=[], context_chunks=evidence)
        self.assertTrue(result["verification_score"] >= 70.0)
        self.assertEqual(result["supported_claims"], 1)
        self.assertEqual(result["unsupported_claims"], 0)

    def test_split_into_claims_deduplicates_repeated_sentences_and_removes_headers(self):
        text = """
        Executive Summary:
        In FY 2025, revenue was 12.5 crore showing strong quarterly growth.
        Detailed Findings:
        In FY 2025, revenue was 12.5 crore showing strong quarterly growth.
        Revenue increased by 2.5 crore from 10 crore in FY 2024.
        """
        claims = _split_into_claims(text)
        # Should filter out section headers and deduplicate identical sentences
        self.assertEqual(len(claims), 2)
        self.assertIn("In FY 2025, revenue was 12.5 crore showing strong quarterly growth.", claims)
        self.assertIn("Revenue increased by 2.5 crore from 10 crore in FY 2024.", claims)

    def test_citation_page_zero_normalized_to_page_one(self):
        evidence = [{
            "document": "annual_report.pdf",
            "page": 0,  # Legacy or PyPDF 0-indexed page
            "content": "Total operating revenue for FY 2025 reached 12.5 crore compared to 10 crore in FY 2024."
        }]
        answer = "Total operating revenue for FY 2025 reached 12.5 crore."
        result = verify_answer_citations(answer, sources=[], context_chunks=evidence)
        self.assertTrue(result["verified"])
        self.assertGreaterEqual(result["supported_claims"], 1)
        # Page 0 should be normalized to 1
        self.assertEqual(result["claims"][0]["source_page"], 1)

    def test_financial_facts_verification_with_citations(self):
        evidence = [{
            "document": "AI_Document_Test_Sample.pdf",
            "page": 1,
            "content": "Financial Overview: FY 2025 revenue was ₹12.5 crore compared to ₹10 crore in FY 2024, representing an increase of ₹2.5 crore or 25% annual growth."
        }]
        answer = """
        Executive Summary:
        The company achieved a 25% revenue increase in FY 2025 [Doc: AI_Document_Test_Sample.pdf, Page: 1].
        
        Detailed Findings:
        - FY 2025 revenue reached ₹12.5 crore compared to ₹10 crore in FY 2024 [Doc: AI_Document_Test_Sample.pdf, Page: 1].
        - The absolute revenue increase was ₹2.5 crore [Doc: AI_Document_Test_Sample.pdf, Page: 1].
        """
        result = verify_answer_citations(answer, sources=[], context_chunks=evidence)
        self.assertTrue(result["verified"])
        self.assertGreaterEqual(result["verification_score"], 70.0)
        self.assertEqual(result["unsupported_claims"], 0)

    def test_numerical_hallucination_detected_as_unsupported(self):
        evidence = [{
            "document": "annual_report.pdf",
            "page": 1,
            "content": "For FY 2025, Northstar recorded revenue of 12.5 crore, compared with 10.0 crore in FY 2024."
        }]
        # Fictitious figures 99.8 crore and 50,000 employees not in evidence
        answer = "Northstar recorded revenue of 99.8 crore with 50,000 employees."
        result = verify_answer_citations(answer, sources=[], context_chunks=evidence)
        self.assertFalse(result["verified"])
        self.assertEqual(result["claims"][0]["status"], "unsupported")
        self.assertLessEqual(result["claims"][0]["confidence"], 0.40)

    def test_citation_verification_enriches_document_and_chunk_metadata(self):
        doc_id = "6724a1b2c3d4e5f678901234"
        chunk_idx = 4
        passage = "Transformer models utilize self-attention mechanisms to compute contextual representations across sequences."
        evidence = [{
            "document": "attention_is_all_you_need.pdf",
            "page": 3,
            "chunk_id": chunk_idx,
            "document_id": doc_id,
            "content": passage
        }]
        answer = "Transformer models utilize self-attention mechanisms to compute contextual representations."
        result = verify_answer_citations(answer, sources=[], context_chunks=evidence)
        self.assertTrue(result["verified"])
        self.assertEqual(len(result["claims"]), 1)
        claim = result["claims"][0]
        self.assertEqual(claim["status"], "supported")
        self.assertEqual(claim["document_id"], doc_id)
        self.assertEqual(claim["chunk_id"], chunk_idx)
        self.assertEqual(claim["passage_text"], passage)
        self.assertEqual(claim["source_page"], 3)
        self.assertEqual(claim["source_document"], "attention_is_all_you_need.pdf")

    def test_unsupported_claim_has_null_enriched_citation_metadata(self):
        answer = "This assertion has no evidence whatsoever in the document knowledge base."
        result = verify_answer_citations(answer, sources=[])
        self.assertFalse(result["verified"])
        self.assertEqual(len(result["claims"]), 1)
        claim = result["claims"][0]
        self.assertEqual(claim["status"], "unsupported")
        self.assertIsNone(claim["document_id"])
        self.assertIsNone(claim["chunk_id"])
        self.assertIsNone(claim["passage_text"])


class TestVerificationScoreScaleConsistency(unittest.IsolatedAsyncioTestCase):
    async def test_relevance_gate_refusal_uses_0_to_100_scale(self):
        from unittest.mock import AsyncMock, patch
        from app.ai.rag_chain import ask_question

        with patch("app.ai.rag_chain.async_search", new=AsyncMock(return_value=[])):
            res = await ask_question(user_id="user_1", question="Unanswerable question")

        verification = res["verification"]
        self.assertTrue(verification["verified"])
        self.assertTrue(verification["refusal"])
        self.assertEqual(verification["verification_score"], 100.0)


if __name__ == "__main__":
    unittest.main()

