# 📋 ResearchIQ — Requirements & Test Traceability Matrix

**Document Version:** 1.0.0  
**Status:** Live QA Evaluation Matrix  
**Rule:** No feature may lack a verifiable test case.

---

## 1. Traceability Summary Matrix

| Module / Feature Area | Total Test Cases | Automated | Manual | Status | Primary Test Harness |
|:---|:---:|:---:|:---:|:---:|:---|
| **1. Authentication & Tenant Identity** | 18 | 18 | 0 | **VERIFIED** | `test_auth_flow.py`, `test_auth_service.py`, `user_journey.spec.js` |
| **2. Document Upload & File Handling** | 16 | 16 | 0 | **VERIFIED** | `test_stage4_pdf_processing.py`, `test_document_pipeline.py` |
| **3. PDF Extraction & OCR Fallback** | 12 | 12 | 0 | **VERIFIED** | `test_stage4_pdf_processing.py`, `pdf_extractor.py` |
| **4. Chunking, Embeddings & Vectors** | 14 | 14 | 0 | **VERIFIED** | `test_chromadb_retrieval_benchmark.py`, `test_retriever_hybrid.py` |
| **5. Hybrid Retrieval & Reranker** | 15 | 15 | 0 | **VERIFIED** | `test_reranker.py`, `test_rag_evaluation.py` |
| **6. LangGraph Multi-Agent Research** | 14 | 14 | 0 | **VERIFIED** | `test_research_graph.py`, `test_task_cancellation.py` |
| **7. Citation Verification & NLI** | 16 | 16 | 0 | **VERIFIED** | `test_citation_verifier.py`, `test_phase6_citation_provenance.py` |
| **8. Chat & Server-Sent Events (SSE)** | 12 | 12 | 0 | **VERIFIED** | `test_document_streaming.py`, `user_journey.spec.js` |
| **9. Document Comparison** | 8 | 8 | 0 | **VERIFIED** | `test_stage7_api_contract.py`, `test_export_service.py` |
| **10. Multi-Format Report Export** | 9 | 9 | 0 | **VERIFIED** | `test_export_service.py` (PDF, DOCX, MD) |
| **11. Security, IDOR & Rate Limiting** | 22 | 22 | 0 | **VERIFIED** | `test_phase7_security_hardening.py`, `test_rate_limiter_security.py` |
| **12. Frontend SPA & PDF Viewer** | 14 | 12 | 2 | **IN PROGRESS** | `user_journey.spec.js`, `citation_provenance.spec.js` |
| **13. Docker & Deployment Hygiene** | 8 | 8 | 0 | **VERIFIED** | `test_phase8_production_readiness.py`, Docker healthchecks |

---

## 2. Granular Feature-to-Test Mapping

### Module 1: Authentication & Tenant Identity
| Feature ID | Feature Description | Endpoint / Component | Test Case ID | Test Location | Status |
|:---:|:---|:---|:---:|:---|:---:|
| **AUTH-01** | User Registration (Valid data) | `POST /api/auth/register` | `TC-AUTH-01` | `test_auth_flow.py::test_signup_normalizes_email` | PASSED |
| **AUTH-02** | User Registration (Duplicate email) | `POST /api/auth/register` | `TC-AUTH-02` | `test_auth_flow.py::test_duplicate_signup` | PASSED |
| **AUTH-03** | User Registration (Weak/invalid password) | `POST /api/auth/register` | `TC-AUTH-03` | `user_journey.spec.js::Journey 2` | PASSED |
| **AUTH-04** | User Login (Valid credentials) | `POST /api/auth/login` | `TC-AUTH-04` | `test_auth_flow.py::test_login_normalizes_email` | PASSED |
| **AUTH-05** | User Login (Invalid credentials) | `POST /api/auth/login` | `TC-AUTH-05` | `user_journey.spec.js::Journey 3` | PASSED |
| **AUTH-06** | Profile Access (`get_current_user`) | `GET /api/auth/me` | `TC-AUTH-06` | `test_dependencies.py::test_get_current_user_valid` | PASSED |
| **AUTH-07** | JWT Expiration & Tampering | `Authorization: Bearer <token>` | `TC-AUTH-07` | `test_phase7_security_hardening.py::test_jwt_tampering` | PASSED |
| **AUTH-08** | Account Deletion & Cascade | `DELETE /api/auth/account` | `TC-AUTH-08` | `test_auth_service.py::test_delete_account_success` | PASSED |

### Module 2: Document Ingestion, PDF Processing & OCR
| Feature ID | Feature Description | Endpoint / Component | Test Case ID | Test Location | Status |
|:---:|:---|:---|:---:|:---|:---:|
| **DOC-01** | Multi-page PDF Upload | `POST /api/documents/upload` | `TC-DOC-01` | `test_stage4_pdf_processing.py::test_upload_valid_pdf` | PASSED |
| **DOC-02** | Non-PDF / Renamed File Rejection | `POST /api/documents/upload` | `TC-DOC-02` | `test_stage4_pdf_processing.py::test_reject_fake_pdf` | PASSED |
| **DOC-03** | Corrupt / Empty PDF Handling | Ingestion Worker | `TC-DOC-03` | `test_document_pipeline.py::test_corrupt_pdf_status` | PASSED |
| **DOC-04** | Scanned PDF OCR Fallback | `pdf_extractor.py` | `TC-DOC-04` | `test_stage4_pdf_processing.py::test_ocr_fallback` | PASSED |
| **DOC-05** | 500-Token / 50-Overlap Chunking | `chunking.py` | `TC-DOC-05` | `test_stage4_pdf_processing.py::test_chunk_boundaries` | PASSED |
| **DOC-06** | Document Retrieval by ID | `GET /api/documents/{id}` | `TC-DOC-06` | `test_stage7_api_contract.py::test_get_document_by_id` | PASSED |
| **DOC-07** | Authenticated PDF File Stream | `GET /api/documents/{id}/file` | `TC-DOC-07` | `test_document_streaming.py::test_pdf_stream_auth` | PASSED |
| **DOC-08** | Document Deletion & Cascade | `DELETE /api/documents/{id}` | `TC-DOC-08` | `test_retriever_cleanup.py::test_delete_doc_removes_vectors` | PASSED |

### Module 3: Vector Embeddings, Hybrid Search & Reranking
| Feature ID | Feature Description | Endpoint / Component | Test Case ID | Test Location | Status |
|:---:|:---|:---|:---:|:---|:---:|
| **RAG-01** | 384-d Offline Embeddings | `all-MiniLM-L6-v2` | `TC-RAG-01` | `test_chromadb_retrieval_benchmark.py::test_embeddings` | PASSED |
| **RAG-02** | ChromaDB Isolated Collections | `user_{user_id}_docs` | `TC-RAG-02` | `test_chromadb_retrieval_benchmark.py::test_collection_isolation` | PASSED |
| **RAG-03** | 70/30 Hybrid Search Fusion | `retrieval.py` | `TC-RAG-03` | `test_retriever_hybrid.py::test_hybrid_scoring` | PASSED |
| **RAG-04** | Cross-Encoder Reranking | `ms-marco-MiniLM-L-6-v2` | `TC-RAG-04` | `test_reranker.py::test_cross_encoder_rerank` | PASSED |
| **RAG-05** | Reranker Circuit Breaker Fallback | `reranker.py` | `TC-RAG-05` | `test_reranker.py::test_circuit_breaker_on_error` | PASSED |
| **RAG-06** | Retrieval MRR & Precision@1 | Retrieval Benchmark | `TC-RAG-06` | `test_rag_evaluation.py::test_retrieval_evaluation` | PASSED |

### Module 4: Citation Veracity & Provenance
| Feature ID | Feature Description | Endpoint / Component | Test Case ID | Test Location | Status |
|:---:|:---|:---|:---:|:---|:---:|
| **CIT-01** | Atomic Claim Decomposition | `claim_extractor.py` | `TC-CIT-01` | `test_citation_verifier.py::test_extract_claims` | PASSED |
| **CIT-02** | NLI Entailment Scoring | `nli_verifier.py` | `TC-CIT-02` | `test_citation_verifier.py::test_nli_entailment` | PASSED |
| **CIT-03** | Anchor Phrase Extraction | `citation_verifier.py` | `TC-CIT-03` | `test_phase6_citation_provenance.py::test_anchor_phrase` | PASSED |
| **CIT-04** | Visual Bounding Box Navigation | `PDFViewerModal.jsx` | `TC-CIT-04` | `citation_provenance.spec.js::Claim-level veracity breakdown` | PASSED |

### Module 5: Agentic Workflow, Research & Report Export
| Feature ID | Feature Description | Endpoint / Component | Test Case ID | Test Location | Status |
|:---:|:---|:---|:---:|:---|:---:|
| **AGT-01** | LangGraph State Transitions | `research_agent.py` | `TC-AGT-01` | `test_research_graph.py::test_state_machine_flow` | PASSED |
| **AGT-02** | Source Routing (Vector vs Web) | `route_source` Node | `TC-AGT-02` | `test_research_graph.py::test_conditional_routing` | PASSED |
| **AGT-03** | Task Cancellation | `POST /api/research/{id}/cancel` | `TC-AGT-03` | `test_task_cancellation.py::test_cancel_task` | PASSED |
| **AGT-04** | Research Dossier PDF Export | `GET /api/research/{id}/export` | `TC-AGT-04` | `test_export_service.py::test_pdf_export_structure` | PASSED |
| **AGT-05** | Research Dossier DOCX Export | `GET /api/research/{id}/export` | `TC-AGT-05` | `test_export_service.py::test_docx_export_structure` | PASSED |
| **AGT-06** | Research Dossier Markdown Export| `GET /api/research/{id}/export` | `TC-AGT-06` | `test_export_service.py::test_markdown_export_structure` | PASSED |

### Module 6: Security, Rate Limiting & Concurrency
| Feature ID | Feature Description | Endpoint / Component | Test Case ID | Test Location | Status |
|:---:|:---|:---|:---:|:---|:---:|
| **SEC-01** | Cross-Tenant Vector Isolation (IDOR)| ChromaDB Search | `TC-SEC-01` | `test_phase7_security_hardening.py::test_cross_tenant_isolation` | PASSED |
| **SEC-02** | Cross-Tenant Document Access | `GET /api/documents/{id}/file` | `TC-SEC-02` | `test_stage4_pdf_processing.py::test_cross_user_isolation` | PASSED |
| **SEC-03** | Sliding-Window Rate Limiting (60/min) | Rate Limiter Middleware | `TC-SEC-03` | `test_rate_limiter_security.py::test_rate_limiting` | PASSED |
| **SEC-04** | Content Security Policy (CSP) | NGINX / FastAPI Headers | `TC-SEC-04` | `test_phase8_production_readiness.py::test_csp_headers` | PASSED |
| **SEC-05** | SQLite WAL Concurrency | Database Layer | `TC-SEC-05` | `test_sqlite_schema.py::test_concurrent_writes_wal` | PASSED |
