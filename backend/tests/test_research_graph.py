import unittest
from unittest.mock import patch, MagicMock
from app.ai.graph import (
    analyze_query,
    retrieve_documents,
    collect_evidence,
    verify_citations,
    finalize_answer,
    build_research_graph,
    ResearchState
)
from tests.mock_env import run_coro


class TestResearchGraphWorkflow(unittest.TestCase):
    def test_build_research_graph_compiles(self):
        graph = build_research_graph()
        self.assertIsNotNone(graph)

    @patch("app.ai.graph.get_llm")
    def test_analyze_query_documents_route(self, mock_get_llm):
        mock_llm = MagicMock()
        mock_res = MagicMock()
        mock_res.content = "documents"
        mock_llm.ainvoke.return_value = mock_res
        mock_get_llm.return_value = mock_llm

        state = {
            "question": "What is the conclusion of document A?",
            "user_id": "u1",
            "document_ids": ["doc_a"],
            "route": "",
            "document_evidence": "",
            "web_evidence": "",
            "combined_evidence": "",
            "answer": {},
            "status": "start",
            "verification": {}
        }
        res = run_coro(analyze_query(state))
        self.assertEqual(res["route"], "documents")
        self.assertEqual(res["status"], "query_analyzed")

    def test_collect_evidence_aggregates_both_sources(self):
        state = {
            "question": "test",
            "user_id": "u1",
            "document_ids": [],
            "route": "both",
            "document_evidence": "Doc chunk 1",
            "web_evidence": "Web article 1",
            "combined_evidence": "",
            "answer": {},
            "status": "",
            "verification": {}
        }
        res = run_coro(collect_evidence(state))
        self.assertIn("INTERNAL DOCUMENT EVIDENCE", res["combined_evidence"])
        self.assertIn("EXTERNAL WEB EVIDENCE", res["combined_evidence"])
        self.assertEqual(res["status"], "evidence_collected")

    def test_verify_citations_node_attaches_verification_data(self):
        state = {
            "question": "test",
            "user_id": "u1",
            "document_ids": [],
            "route": "both",
            "document_evidence": "Transformers utilize multi-head attention mechanisms.",
            "web_evidence": "",
            "combined_evidence": "Transformers utilize multi-head attention mechanisms.",
            "answer": {
                "executive_summary": "Transformers utilize multi-head attention mechanisms for sequence modeling.",
                "key_findings": ["Attention mechanisms are central to transformers."]
            },
            "status": "",
            "verification": {}
        }
        res = run_coro(verify_citations(state))
        self.assertIn("verification", res)
        self.assertIn("verification_score", res["verification"])
        self.assertEqual(res["status"], "citations_verified")

    def test_finalize_answer_marks_complete(self):
        state = {
            "question": "What is attention?",
            "user_id": "u1",
            "document_ids": [],
            "route": "documents",
            "document_evidence": "",
            "web_evidence": "",
            "combined_evidence": "",
            "answer": {"title": "Attention Analysis"},
            "status": "",
            "verification": {"verification_score": 95.0, "verified": True}
        }
        res = run_coro(finalize_answer(state))
        self.assertEqual(res["status"], "complete")
        self.assertEqual(res["answer"]["verification_score"], 95.0)
        self.assertTrue(res["answer"]["verified"])


if __name__ == "__main__":
    unittest.main()

