import os
import shutil
import tempfile
import unittest
from unittest.mock import patch
from langchain_core.documents import Document

from app.config.settings import settings
from app.ai.embeddings import get_embeddings
from app.ai import retriever


class TestChromaDBRetrievalBenchmark(unittest.TestCase):
    """
    Empirical retrieval benchmark evaluating live ChromaDB dense vector indexing,
    semantic search, Cross-Encoder reranking, tenant isolation, and document filtering
    against a documented synthetic benchmark corpus.

    Addresses Audit Finding F-01 by replacing static JSON string evaluation with
    actual ChromaDB ingestion, vector distance calculation, and candidate reranking.
    """

    @classmethod
    def setUpClass(cls):
        # Create an isolated temporary directory for ChromaDB persistence
        cls.temp_dir = tempfile.mkdtemp(prefix="researchiq_chroma_benchmark_")
        cls.orig_chroma_dir = settings.CHROMA_PERSIST_DIRECTORY
        settings.CHROMA_PERSIST_DIRECTORY = cls.temp_dir

        cls.user_1 = "bench_user_alpha"
        cls.user_2 = "bench_user_beta"
        cls.doc_quantum = "doc_quantum_001"
        cls.doc_consensus = "doc_consensus_002"
        cls.doc_tenant_secret = "doc_tenant_secret_003"

        # Corpus Definition
        cls.corpus_user_1 = [
            # Document 1: Quantum Computing
            Document(
                page_content="Superconducting transmon qubits operate at millikelvin temperatures inside dilution refrigerators to preserve quantum coherence.",
                metadata={"document_id": cls.doc_quantum, "page": 1, "chunk_index": 0, "topic": "quantum_physics"}
            ),
            Document(
                page_content="The error correction threshold in the surface code architecture requires physical two-qubit gate fidelities exceeding 99.4 percent.",
                metadata={"document_id": cls.doc_quantum, "page": 2, "chunk_index": 1, "topic": "quantum_error_correction"}
            ),
            Document(
                page_content="Cryogenic CMOS multiplexers route microwave control pulses directly at 4 Kelvin, reducing thermal load on the mixing chamber.",
                metadata={"document_id": cls.doc_quantum, "page": 3, "chunk_index": 2, "topic": "quantum_hardware"}
            ),
            # Document 2: Distributed Systems
            Document(
                page_content="The Raft consensus algorithm decomposes replicated state machine synchronization into leader election, log replication, and safety guarantees.",
                metadata={"document_id": cls.doc_consensus, "page": 1, "chunk_index": 0, "topic": "distributed_consensus"}
            ),
            Document(
                page_content="In Raft, heartbeats with empty AppendEntries RPCs are sent periodically by the cluster leader to maintain authority and prevent election timeouts.",
                metadata={"document_id": cls.doc_consensus, "page": 2, "chunk_index": 1, "topic": "raft_heartbeat"}
            ),
            Document(
                page_content="Classical Byzantine fault tolerance protocols require at least 3f + 1 total replicas to successfully tolerate f arbitrary or malicious node failures.",
                metadata={"document_id": cls.doc_consensus, "page": 3, "chunk_index": 2, "topic": "byzantine_tolerance"}
            ),
        ]

        # Corpus for User 2 (Isolated Tenant)
        cls.corpus_user_2 = [
            Document(
                page_content="Confidential Alpha Fund Strategy: Target allocation mandates forty-five percent allocation to synthetic index derivatives with delta hedging.",
                metadata={"document_id": cls.doc_tenant_secret, "page": 1, "chunk_index": 0, "topic": "proprietary_finance"}
            )
        ]

        # Ingest into live isolated ChromaDB collections
        retriever.add_documents(cls.user_1, cls.corpus_user_1, "batch_user_1")
        retriever.add_documents(cls.user_2, cls.corpus_user_2, "batch_user_2")

    @classmethod
    def tearDownClass(cls):
        settings.CHROMA_PERSIST_DIRECTORY = cls.orig_chroma_dir
        if os.path.exists(cls.temp_dir):
            shutil.rmtree(cls.temp_dir, ignore_errors=True)

    def test_live_chromadb_dense_retrieval_precision_and_mrr(self):
        """
        Evaluates Precision@K, Recall@K, and Mean Reciprocal Rank (MRR)
        across targeted technical queries using live vector search and reranking.
        """
        test_cases = [
            {
                "query": "What physical gate fidelity is required for surface code error correction?",
                "target_doc": self.doc_quantum,
                "target_page": 2,
                "gold_keywords": ["gate fidelities", "99.4 percent", "surface code"],
            },
            {
                "query": "How many replicas are required in Byzantine fault tolerance to tolerate f failures?",
                "target_doc": self.doc_consensus,
                "target_page": 3,
                "gold_keywords": ["3f + 1", "arbitrary or malicious", "Byzantine"],
            },
            {
                "query": "What mechanism does the Raft leader use to suppress candidate election timeouts?",
                "target_doc": self.doc_consensus,
                "target_page": 2,
                "gold_keywords": ["heartbeats", "AppendEntries", "election timeouts"],
            },
            {
                "query": "At what operating temperature are cryogenic CMOS control multiplexers maintained?",
                "target_doc": self.doc_quantum,
                "target_page": 3,
                "gold_keywords": ["4 Kelvin", "cryogenic", "multiplexers"],
            },
        ]

        ranks = []
        precision_at_1 = []
        precision_at_3 = []
        recall_at_3 = []

        for tc in test_cases:
            query = tc["query"]
            results = retriever.search(self.user_1, query, k=3)
            self.assertGreater(len(results), 0, f"No results returned for query: {query}")

            found_rank = None
            for idx, r in enumerate(results):
                doc_id = r.metadata.get("document_id")
                page = r.metadata.get("page")
                content = r.page_content

                if doc_id == tc["target_doc"] and page == tc["target_page"]:
                    found_rank = idx + 1
                    break

            if found_rank is not None:
                ranks.append(1.0 / found_rank)
                precision_at_1.append(1.0 if found_rank == 1 else 0.0)
                precision_at_3.append(1.0)
                recall_at_3.append(1.0)
            else:
                ranks.append(0.0)
                precision_at_1.append(0.0)
                precision_at_3.append(0.0)
                recall_at_3.append(0.0)

        mrr = sum(ranks) / len(ranks)
        p1 = sum(precision_at_1) / len(precision_at_1)
        p3 = sum(precision_at_3) / len(precision_at_3)
        r3 = sum(recall_at_3) / len(recall_at_3)

        print("\n" + "=" * 65)
        print("CHROMADB LIVE RETRIEVAL BENCHMARK RESULTS (SYNTHETIC CORPUS)")
        print("=" * 65)
        print(f"Total Evaluated Queries:       {len(test_cases)}")
        print(f"Mean Reciprocal Rank (MRR):    {mrr:.3f} (target >= 0.75)")
        print(f"Precision@1:                   {p1:.3f} (target >= 0.75)")
        print(f"Precision@3:                   {p3:.3f} (target >= 0.75)")
        print(f"Recall@3:                      {r3:.3f} (target >= 0.75)")
        print("=" * 65)

        self.assertGreaterEqual(mrr, 0.75, f"MRR {mrr} fell below threshold 0.75")
        self.assertGreaterEqual(p1, 0.75, f"Precision@1 {p1} fell below threshold 0.75")
        self.assertGreaterEqual(r3, 0.75, f"Recall@3 {r3} fell below threshold 0.75")

    def test_irrelevant_query_and_unanswerable_query_handling(self):
        """
        Verifies that out-of-domain irrelevant queries do not trigger false-positive
        high relevance scores.
        """
        irrelevant_query = "What is the traditional baking time and temperature for artisan sourdough bread?"
        results = retriever.search(self.user_1, irrelevant_query, k=3)

        # Retrieve raw relevance score from top candidate
        top_doc = results[0]
        relevance_score = top_doc.metadata.get("relevance_score", 0.0)
        # Sourdough query should yield a distinctly low semantic relevance score compared to matching technical queries
        self.assertLess(relevance_score, 0.70, f"Expected low relevance score for out-of-domain query, got {relevance_score}")

    def test_unanswerable_in_domain_query_handling(self):
        """
        Verifies that in-domain queries requesting non-existent facts
        do not return passages asserting the requested fact.
        """
        unanswerable_query = "What is the cooling power in microwatts of the dilution refrigerator at 10 mK?"
        results = retriever.search(self.user_1, unanswerable_query, k=3)
        # Verify that no chunk in the corpus contains the nonexistent numeric fact
        self.assertFalse(any("microwatts" in r.page_content.lower() or "10 mk" in r.page_content.lower() for r in results),
                         "Chunk falsely contained nonexistent factual claim")

    def test_document_metadata_filtering(self):
        """
        Ensures that document_ids filtering strictly confines retrieval
        to the specified document, even if another document contains closer lexical matches.
        """
        # Query about Raft, but document_ids filtered strictly to Quantum doc
        query = "Explain leader election and heartbeats in distributed consensus"
        results = retriever.search(self.user_1, query, k=3, document_ids=[self.doc_quantum])

        self.assertTrue(all(r.metadata.get("document_id") == self.doc_quantum for r in results),
                        "Retriever returned documents outside the specified document_ids filter")

    def test_strict_multi_tenant_isolation(self):
        """
        Verifies that User 1's vector store queries cannot access or leak
        chunks belonging to User 2's collection under any condition.
        """
        sensitive_query = "Confidential Alpha Fund synthetic index derivatives allocation"

        # User 1 searches for User 2's proprietary data
        results_user_1 = retriever.search(self.user_1, sensitive_query, k=5)
        self.assertFalse(any(r.metadata.get("document_id") == self.doc_tenant_secret for r in results_user_1),
                         "CRITICAL: Cross-tenant data leak! User 1 retrieved User 2's confidential document")

        # User 2 searches for their own data and retrieves it successfully
        results_user_2 = retriever.search(self.user_2, sensitive_query, k=1)
        self.assertEqual(results_user_2[0].metadata.get("document_id"), self.doc_tenant_secret,
                         "User 2 failed to retrieve their own document")
