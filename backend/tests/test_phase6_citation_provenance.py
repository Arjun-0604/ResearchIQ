import unittest
import asyncio
from unittest.mock import patch, MagicMock, AsyncMock
from fastapi import HTTPException

from app.ai.citation_verifier import (
    _split_into_claims,
    _extract_anchor_phrase,
    _extract_numbers,
    verify_answer_citations,
)
from app.ai.graph import verify_citations, finalize_answer, ResearchState
from app.services.document_service import parse_byte_range, stream_document_file


class TestPhase6CitationProvenance(unittest.TestCase):
    # ----------------------------------------------------
    # 1. Anchor Phrase Extraction & Text Layer Matching
    # ----------------------------------------------------
    def test_extract_anchor_phrase_identifies_best_matching_clause(self):
        passage = (
            "Background: Convolutional networks process spatial representations. "
            "Self-attention computational complexity is quadratic with sequence length. "
            "In conclusion, linear attention reduces memory consumption."
        )
        claim = "Self-attention computational complexity scales quadratically."
        anchor = _extract_anchor_phrase(passage, claim)
        self.assertIn("Self-attention", anchor)
        self.assertIn("computational", anchor)
        # Should be a concise phrase (4-10 words)
        words = anchor.split()
        self.assertTrue(3 <= len(words) <= 10)

    def test_extract_anchor_phrase_handles_empty_or_short_passages(self):
        self.assertEqual(_extract_anchor_phrase("", "Any claim"), "")
        short_res = _extract_anchor_phrase("Short text.", "claim")
        self.assertEqual(short_res, "Short text.")

    # ----------------------------------------------------
    # 2. Claim-to-Evidence Association & Metadata Integrity
    # ----------------------------------------------------
    def test_verify_answer_citations_enriches_anchor_phrase_and_provenance(self):
        evidence = [{
            "document": "Attention_Paper.pdf",
            "document_id": "doc-uuid-1234",
            "page": 3,
            "chunk_id": 2,
            "content": "Self-attention mechanisms allow global token interaction with quadratic complexity."
        }]
        answer = "Self-attention mechanisms allow global token interaction."

        res = verify_answer_citations(answer, sources=[], context_chunks=evidence)
        self.assertTrue(res["verified"])
        self.assertEqual(res["supported_claims"], 1)

        claim_meta = res["claims"][0]
        self.assertEqual(claim_meta["status"], "supported")
        self.assertEqual(claim_meta["document_id"], "doc-uuid-1234")
        self.assertEqual(claim_meta["source_document"], "Attention_Paper.pdf")
        self.assertEqual(claim_meta["source_page"], 3)
        self.assertEqual(claim_meta["chunk_id"], 2)
        self.assertIsNotNone(claim_meta["anchor_phrase"])
        self.assertIn("Self-attention", claim_meta["anchor_phrase"])
        self.assertIn("global token", claim_meta["passage_text"])

    def test_verify_answer_citations_partially_supported_classification(self):
        evidence = [{
            "document": "Model_Specs.pdf",
            "document_id": "doc-spec-001",
            "page": 2,
            "chunk_id": 1,
            "content": "Deep transformer models utilize multi-head attention and residual normalization layers."
        }]
        # Paraphrased with some overlapping terms but divergent conclusion
        answer = "Deep transformer models utilize multi-head attention for protein folding prediction."

        res = verify_answer_citations(answer, sources=[], context_chunks=evidence)
        self.assertEqual(res["total_claims"], 1)
        self.assertIn(res["claims"][0]["status"], ("partially_supported", "supported"))
        self.assertGreaterEqual(res["claims"][0]["confidence"], 0.30)

    def test_unsupported_claim_has_clean_null_anchors(self):
        evidence = []  # No evidence provided
        answer = "Artificial intelligence was founded at Dartmouth in 1956."

        res = verify_answer_citations(answer, sources=[], context_chunks=evidence)
        self.assertFalse(res["verified"])
        self.assertEqual(res["unsupported_claims"], 1)
        claim_meta = res["claims"][0]
        self.assertEqual(claim_meta["status"], "unsupported")
        self.assertIsNone(claim_meta["document_id"])
        self.assertIsNone(claim_meta["anchor_phrase"])
        self.assertIsNone(claim_meta["passage_text"])

    # ----------------------------------------------------
    # 3. Numerical Consistency & Grounding Checks
    # ----------------------------------------------------
    def test_numerical_hallucination_penalizes_confidence(self):
        evidence = [{
            "document": "Financials.pdf",
            "document_id": "doc-fin-1",
            "page": 1,
            "chunk_id": 0,
            "content": "Northstar reported revenue of 10 crore for the quarter."
        }]
        # Quantitative statement fabricated: 85 crore instead of 10 crore
        answer = "Northstar reported revenue of 85 crore for the quarter."

        res = verify_answer_citations(answer, sources=[], context_chunks=evidence)
        self.assertEqual(res["unsupported_claims"], 1)
        self.assertLess(res["claims"][0]["confidence"], 0.30)
        self.assertEqual(res["claims"][0]["status"], "unsupported")

    def test_page_zero_normalized_to_page_one(self):
        evidence = [{
            "document": "Legacy_Doc.pdf",
            "document_id": "doc-leg-0",
            "page": 0,
            "content": "General introduction and executive overview of the project."
        }]
        answer = "General introduction and executive overview of the project."
        res = verify_answer_citations(answer, sources=[], context_chunks=evidence)
        self.assertEqual(res["claims"][0]["source_page"], 1)

    # ----------------------------------------------------
    # 4. PDF Byte-Range Streaming Logic (RFC 7233)
    # ----------------------------------------------------
    def test_parse_byte_range_rfc7233_rules(self):
        total_size = 1000

        # Full content when Range header is None
        is_range, satisfiable, start, end = parse_byte_range(None, total_size)
        self.assertFalse(is_range)
        self.assertTrue(satisfiable)
        self.assertEqual((start, end), (0, 999))

        # Closed range: bytes=100-200
        is_range, satisfiable, start, end = parse_byte_range("bytes=100-200", total_size)
        self.assertTrue(is_range)
        self.assertTrue(satisfiable)
        self.assertEqual((start, end), (100, 200))

        # Open range: bytes=500-
        is_range, satisfiable, start, end = parse_byte_range("bytes=500-", total_size)
        self.assertTrue(is_range)
        self.assertTrue(satisfiable)
        self.assertEqual((start, end), (500, 999))

        # Suffix range: bytes=-100
        is_range, satisfiable, start, end = parse_byte_range("bytes=-100", total_size)
        self.assertTrue(is_range)
        self.assertTrue(satisfiable)
        self.assertEqual((start, end), (900, 999))

        # Unsatisfiable range: bytes=2000-3000
        is_range, satisfiable, start, end = parse_byte_range("bytes=2000-3000", total_size)
        self.assertTrue(is_range)
        self.assertFalse(satisfiable)

    # ----------------------------------------------------
    # 5. Document Ownership & Security Enforcement
    # ----------------------------------------------------
    @patch("app.services.document_service.session_scope")
    def test_stream_document_file_ownership_rejection(self, mock_session_scope):
        valid_doc_id = "a" * 32
        owner_id = "b" * 32
        adversary_id = "c" * 32

        mock_doc = MagicMock()
        mock_doc.id = valid_doc_id
        mock_doc.user_id = owner_id
        mock_doc.filename = "secure_file.pdf"
        mock_doc.original_filename = "original.pdf"

        mock_session = AsyncMock()
        mock_result = MagicMock()
        mock_result.scalars.return_value.first.return_value = mock_doc
        mock_session.execute.return_value = mock_result
        mock_session_scope.return_value.__aenter__.return_value = mock_session

        # User attempts to stream doc owned by different user
        with self.assertRaises(HTTPException) as ctx:
            asyncio.run(stream_document_file(valid_doc_id, user_id=adversary_id))
        self.assertEqual(ctx.exception.status_code, 403)
        self.assertIn("Forbidden", ctx.exception.detail)

    @patch("app.services.document_service.session_scope")
    def test_stream_document_file_not_found(self, mock_session_scope):
        valid_doc_id = "f" * 32
        user_id = "b" * 32

        mock_session = AsyncMock()
        mock_result = MagicMock()
        mock_result.scalars.return_value.first.return_value = None
        mock_session.execute.return_value = mock_result
        mock_session_scope.return_value.__aenter__.return_value = mock_session

        with self.assertRaises(HTTPException) as ctx:
            asyncio.run(stream_document_file(valid_doc_id, user_id=user_id))
        self.assertEqual(ctx.exception.status_code, 404)

    def test_stream_document_file_invalid_id_format(self):
        with self.assertRaises(HTTPException) as ctx:
            asyncio.run(stream_document_file("invalid-not-hex-id", user_id="b" * 32))
        self.assertEqual(ctx.exception.status_code, 400)
        self.assertIn("Invalid document ID format", ctx.exception.detail)

    # ----------------------------------------------------
    # 6. LangGraph StateGraph Node Integration
    # ----------------------------------------------------
    def test_finalize_answer_attaches_claims_and_enriched_sources(self):
        state = {
            "question": "What is attention?",
            "user_id": "u1",
            "document_ids": ["doc_1"],
            "route": "documents",
            "sub_questions": [],
            "document_chunks": [
                {
                    "document": "Attention_Paper.pdf",
                    "document_id": "doc_1",
                    "page": 4,
                    "chunk_index": 2,
                    "content": "Self-attention computes dynamic weights across sequences.",
                    "relevance_score": 0.94
                }
            ],
            "web_results": [],
            "document_evidence": "Evidence text",
            "web_evidence": "",
            "combined_evidence": "Evidence text",
            "answer": {"title": "Attention Analysis"},
            "status": "",
            "verification": {
                "verification_score": 95.0,
                "verified": True,
                "claims": [
                    {
                        "claim": "Self-attention computes dynamic weights across sequences.",
                        "status": "supported",
                        "confidence": 0.94,
                        "document_id": "doc_1",
                        "source_document": "Attention_Paper.pdf",
                        "source_page": 4,
                        "passage_text": "Self-attention computes dynamic weights across sequences.",
                        "anchor_phrase": "Self-attention computes dynamic weights"
                    }
                ]
            }
        }
        res = asyncio.run(finalize_answer(state))
        self.assertEqual(res["status"], "complete")
        ans = res["answer"]

        # 1. Claims attached to answer
        self.assertIn("claims", ans)
        self.assertEqual(len(ans["claims"]), 1)
        self.assertEqual(ans["claims"][0]["anchor_phrase"], "Self-attention computes dynamic weights")

        # 2. Sources enriched with document_id and passage_text
        self.assertIn("sources", ans)
        doc_src = ans["sources"][0]
        self.assertEqual(doc_src["type"], "document")
        self.assertEqual(doc_src["document_id"], "doc_1")
        self.assertEqual(doc_src["page"], 4)
        self.assertEqual(doc_src["chunk_id"], 2)
        self.assertIn("Self-attention", doc_src["passage_text"])


if __name__ == "__main__":
    unittest.main()
