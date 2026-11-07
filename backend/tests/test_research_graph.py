import json
import unittest
import asyncio
from unittest.mock import patch, MagicMock, AsyncMock
from langchain_core.documents import Document as LCDocument

from app.ai.graph import (
    analyze_query,
    retrieve_documents,
    web_research,
    collect_evidence,
    generate_answer,
    verify_citations,
    finalize_answer,
    build_research_graph,
    run_research,
    ResearchState,
)


class TestResearchGraphWorkflow(unittest.TestCase):
    def test_build_research_graph_compiles(self):
        graph = build_research_graph()
        self.assertIsNotNone(graph)

    @patch("app.ai.graph.get_llm")
    def test_analyze_query_documents_route_backward_compatible(self, mock_get_llm):
        mock_llm = MagicMock()
        mock_res = MagicMock()
        mock_res.content = "documents"
        mock_llm.ainvoke = AsyncMock(return_value=mock_res)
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
        res = asyncio.run(analyze_query(state))
        self.assertEqual(res["route"], "documents")
        self.assertEqual(res["status"], "query_analyzed")

    @patch("app.ai.graph.get_llm")
    def test_analyze_query_structured_json_with_decomposition(self, mock_get_llm):
        mock_llm = MagicMock()
        mock_res = MagicMock()
        mock_res.content = json.dumps({
            "intent": "Comparative analysis of Attention vs LSTM",
            "route": "both",
            "is_complex": True,
            "sub_questions": [
                "What is the computational complexity of self-attention?",
                "What is the memory footprint of LSTM recurrent states?",
                "How do gradient flow mechanics compare between architectures?"
            ]
        })
        mock_llm.ainvoke = AsyncMock(return_value=mock_res)
        mock_get_llm.return_value = mock_llm

        state = {
            "question": "Compare Transformer attention latency vs Recurrent memory footprint",
            "user_id": "u1",
            "document_ids": ["doc_1"],
            "route": "",
            "status": "start"
        }
        res = asyncio.run(analyze_query(state))
        self.assertEqual(res["route"], "both")
        self.assertTrue(res["is_complex"])
        self.assertEqual(len(res["sub_questions"]), 3)
        self.assertIn("computational complexity", res["sub_questions"][0])
        self.assertEqual(res["status"], "query_analyzed")

    @patch("app.ai.graph.get_llm")
    def test_analyze_query_simple_question_no_sub_questions(self, mock_get_llm):
        mock_llm = MagicMock()
        mock_res = MagicMock()
        mock_res.content = json.dumps({
            "intent": "Extract publication date",
            "route": "documents",
            "is_complex": False,
            "sub_questions": []
        })
        mock_llm.ainvoke = AsyncMock(return_value=mock_res)
        mock_get_llm.return_value = mock_llm

        state = {
            "question": "What is the publication date?",
            "user_id": "u1",
            "document_ids": ["doc_1"],
            "route": "",
            "status": "start"
        }
        res = asyncio.run(analyze_query(state))
        self.assertEqual(res["route"], "documents")
        self.assertFalse(res["is_complex"])
        self.assertEqual(res["status"], "query_analyzed")

    @patch("app.ai.graph.async_search")
    def test_retrieve_documents_multi_query_and_deduplication(self, mock_async_search):
        # Return duplicated chunk across sub-questions
        shared_chunk = LCDocument(
            page_content="Self-attention mechanisms allow global token interaction.",
            metadata={"document_id": "doc_1", "page": 2, "chunk_index": 0, "reranker_score": 0.92}
        )
        unique_chunk = LCDocument(
            page_content="Recurrent models process tokens sequentially with hidden state updates.",
            metadata={"document_id": "doc_1", "page": 4, "chunk_index": 1, "reranker_score": 0.88}
        )

        mock_async_search.side_effect = [
            [shared_chunk],
            [shared_chunk, unique_chunk],
            [unique_chunk]
        ]

        state = {
            "question": "Compare Transformers vs RNNs",
            "user_id": "user_qa",
            "document_ids": ["doc_1"],
            "sub_questions": [
                "Self-attention mechanism",
                "Recurrent sequential state updates"
            ]
        }

        res = asyncio.run(retrieve_documents(state))
        self.assertEqual(res["status"], "documents_retrieved")
        # Deduplication check: 2 unique chunks instead of 4
        self.assertEqual(len(res["document_chunks"]), 2)
        self.assertIn("Self-attention", res["document_evidence"])
        self.assertIn("Recurrent models", res["document_evidence"])
        self.assertEqual(res["document_chunks"][0]["page"], 2)

    @patch("app.ai.graph.async_web_search")
    def test_web_research_node_collects_and_deduplicates(self, mock_web_search):
        item1 = {
            "title": "Attention Is All You Need",
            "url": "https://arxiv.org/abs/1706.03762",
            "snippet": "We propose the Transformer, a model architecture relying entirely on attention.",
            "source_type": "web"
        }
        item2 = {
            "title": "LSTM Networks Survey",
            "url": "https://example.com/lstm",
            "snippet": "Long Short-Term Memory networks overcome gradient vanishing.",
            "source_type": "web"
        }

        mock_web_search.side_effect = [
            [item1],
            [item1, item2]
        ]

        state = {
            "question": "What is the Transformer architecture?",
            "user_id": "u1",
            "sub_questions": ["Transformer attention paper"]
        }

        res = asyncio.run(web_research(state))
        self.assertEqual(res["status"], "web_researched")
        self.assertEqual(len(res["web_results"]), 2)
        self.assertIn("arxiv.org", res["web_evidence"])
        self.assertIn("example.com", res["web_evidence"])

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
        res = asyncio.run(collect_evidence(state))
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
        res = asyncio.run(verify_citations(state))
        self.assertIn("verification", res)
        self.assertIn("verification_score", res["verification"])
        self.assertEqual(res["status"], "citations_verified")

    def test_finalize_answer_marks_complete_and_categorizes_sources(self):
        state = {
            "question": "What is attention?",
            "user_id": "u1",
            "document_ids": ["doc_1"],
            "route": "both",
            "sub_questions": ["Sub-Q 1", "Sub-Q 2"],
            "document_chunks": [
                {"document": "Paper.pdf", "document_id": "doc_1", "page": 3, "relevance_score": 0.95}
            ],
            "web_results": [
                {"title": "OpenAI Blog", "url": "https://openai.com/research", "snippet": "Deep learning models."}
            ],
            "document_evidence": "",
            "web_evidence": "",
            "combined_evidence": "",
            "answer": {"title": "Attention Analysis"},
            "status": "",
            "verification": {"verification_score": 95.0, "verified": True}
        }
        res = asyncio.run(finalize_answer(state))
        self.assertEqual(res["status"], "complete")
        self.assertEqual(res["answer"]["verification_score"], 95.0)
        self.assertTrue(res["answer"]["verified"])
        self.assertEqual(res["answer"]["sub_questions"], ["Sub-Q 1", "Sub-Q 2"])

        # Check categorized sources
        sources = res["answer"]["sources"]
        self.assertEqual(len(sources), 2)
        doc_src = next(s for s in sources if s["type"] == "document")
        web_src = next(s for s in sources if s["type"] == "web")
        self.assertEqual(doc_src["page"], 3)
        self.assertEqual(web_src["url"], "https://openai.com/research")

    @patch("app.ai.graph.get_llm")
    @patch("app.ai.graph.async_search")
    @patch("app.ai.graph.async_web_search")
    def test_full_graph_execution_with_sse_callbacks(self, mock_web, mock_search, mock_llm):
        # 1. LLM returns structured query analysis then research synthesis
        mock_llm_inst = MagicMock()
        analysis_res = MagicMock(content=json.dumps({
            "intent": "Analyze self-attention",
            "route": "both",
            "is_complex": True,
            "sub_questions": ["Complexity of self-attention", "Memory footprint"]
        }))
        synthesis_res = MagicMock(content=json.dumps({
            "title": "Self-Attention Report",
            "executive_summary": "Self-attention provides dynamic weighting of sequence tokens.",
            "key_findings": ["Quadratic complexity with sequence length."],
            "detailed_analysis": "Multi-head attention projects queries and keys.",
            "cross_source_synthesis": "Matches theoretical proofs.",
            "limitations": "High memory consumption on long contexts.",
            "recommendations": "Use linear attention approximations.",
            "sources": []
        }))
        mock_llm_inst.ainvoke = AsyncMock(side_effect=[analysis_res, synthesis_res])
        mock_llm.return_value = mock_llm_inst

        # 2. Mock internal search
        mock_search.return_value = [
            LCDocument(
                page_content="Self-attention computational complexity is O(N^2 * D).",
                metadata={"document_id": "doc_1", "page": 4, "chunk_index": 2, "reranker_score": 0.95}
            )
        ]

        # 3. Mock external web search
        mock_web.return_value = [
            {
                "title": "Attention Review",
                "url": "https://example.com/attention",
                "snippet": "Transformer attention complexity analysis.",
                "source_type": "web"
            }
        ]

        events_received = []

        def callback(node_name, node_output):
            events_received.append((node_name, node_output.get("status")))

        final_ans = asyncio.run(run_research(
            question="What is the complexity of Transformer self-attention?",
            user_id="user_test",
            document_ids=["doc_1"],
            on_step_callback=callback
        ))

        self.assertIn("Self-Attention Report", final_ans["title"])
        self.assertIn("sub_questions", final_ans)
        self.assertEqual(len(final_ans["sub_questions"]), 2)
        self.assertEqual(len(final_ans["sources"]), 2)

        # Verify all nodes executed in the graph
        visited_nodes = [node for node, _ in events_received]
        self.assertIn("analyze_query", visited_nodes)
        self.assertIn("retrieve_documents", visited_nodes)
        self.assertIn("web_research", visited_nodes)
        self.assertIn("collect_evidence", visited_nodes)
        self.assertIn("generate_answer", visited_nodes)
        self.assertIn("verify_citations", visited_nodes)
        self.assertIn("finalize_answer", visited_nodes)


if __name__ == "__main__":
    unittest.main()
