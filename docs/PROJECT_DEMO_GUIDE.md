# 🎬 ResearchIQ — Project Demonstration & Walkthrough Guide

This guide is designed for live technical demonstrations, portfolio video recordings, and interview screen-share presentations for **ResearchIQ — AI Research Document Agent**.

---

## 📌 Executive Overview

| Metric / Dimension | Specification |
|:---|:---|
| **Target Roles** | AI Engineer Intern, Generative AI Intern, Junior AI Engineer |
| **Demo Duration** | 2.5 to 3 minutes (Standard) / 5 minutes (Extended Technical Deep-Dive) |
| **Core Architecture** | React 18 SPA + FastAPI Asynchronous Backend + ChromaDB Vector Store + LangGraph State Machine |
| **Key Innovations** | Hybrid Dense/Lexical Retrieval, Cross-Encoder Reranking, Claim-Level Citation Verification, In-App PDF Highlighting (Autonomous Research) |
| **Quality Baseline** | 168 Tests (166 Passed, 2 Skipped), 12 Playwright E2E Journeys (Mocked API), MRR 1.000, Precision@1 1.000 (Synthetic Benchmark) |

---

## 🎯 1. Problem Statement & Motivation

> **What to Say to the Interviewer:**
> *"Large Language Models are transforming document analysis, but in production, they suffer from three critical points of failure:*
> 1. ***Hallucinations without provenance:*** *Standard RAG pipelines synthesize plausible text without verifying whether the underlying claims are strictly supported by the retrieved context.*
> 2. ***Single-pass retrieval bottlenecks:*** *Dense vector search alone often misses exact keywords, numerical figures, and specific entity IDs, while pure lexical search misses conceptual semantic synonyms.*
> 3. ***Disjointed user experience:*** *Users are forced to manually open external PDF viewers to search for citations, breaking research workflow and trust.*
>
> *I engineered **ResearchIQ** to solve these exact enterprise failure modes. It is a full-stack, containerized document intelligence system combining hybrid retrieval, Cross-Encoder reranking, automated claim-level citation verification (combining bi-encoder semantic cosine similarity, lexical token overlap, and numerical consistency heuristics), and direct in-browser PDF text highlighting in the research workspace."*

---

## ⏱️ 2. Step-by-Step Live Demonstration Script (2–3 Minutes)

### Phase 1: Onboarding & Architecture (0:00 – 0:40)
- **Visual Action:** Start on the landing page (`http://localhost/`), scroll smoothly across the features grid, and navigate to the Login page (`http://localhost/login`).
- **Talk Track:**
  > *"ResearchIQ is built on a containerized microservice architecture. The frontend is a React 18 Single Page Application served through an NGINX reverse proxy, interfacing with an asynchronous FastAPI backend running on Python 3.12. All services run as unprivileged users (`appuser`) inside Docker Compose.*
  >
  > *Every user session is authenticated via JWT tokens with bcrypt password hashing (72-byte safe hashing). In the database and vector store, tenant isolation is enforced: user documents, ChromaDB vector collections, and chat histories are strictly segregated by `user_id`, preventing any cross-tenant data leakage."*

---

### Phase 2: Ingestion & Offline Embedding Generation (0:40 – 1:15)
- **Visual Action:** Open the Dashboard, show the document library, and highlight the ingestion status badge (`Ready`).
- **Talk Track:**
  > *"When a user uploads a multi-page PDF, the backend triggers an asynchronous ingestion pipeline:*
  > 1. *It extracts text using `pypdf`, falling back to `PyTesseract` OCR if the document contains scanned raster pages.*
  > 2. *The text is segmented using RecursiveCharacterTextSplitter into 1,000-character chunks with 200-character overlap, preserving page numbers, character offsets, and section hierarchies.*
  > 3. *For vector representation, rather than relying on brittle cloud APIs that can fail or incur cost, I containerized Hugging Face's `sentence-transformers/all-MiniLM-L6-v2` in pure offline mode (`HF_HUB_OFFLINE=1`). Embeddings are generated locally into 384-dimensional dense vectors and indexed into ChromaDB with persistent volume storage."*

---

### Phase 3: Hybrid Retrieval & Cross-Encoder Reranking (1:15 – 1:55)
- **Visual Action:** Navigate to the Research Chat interface (`http://localhost/chat`). Input a domain-specific question (e.g., *"What was the operating margin expansion and what drove it?"*).
- **Talk Track:**
  > *"When a query is received, ResearchIQ does not execute a naive vector lookup. Instead, it runs a two-stage hybrid retrieval algorithm:*
  > - **First Stage (Candidate Retrieval):** *It computes cosine similarity over dense vector embeddings (weighted at 70%) combined with an n-gram lexical keyword score (weighted at 30%). This balances semantic intent with exact keyword precision.*
  > - **Second Stage (Neural Reranking):** *The top 10 candidates are fed into a Cross-Encoder (`ms-marco-MiniLM-L-6-v2`). Unlike bi-encoders that encode query and document independently, the Cross-Encoder performs joint cross-attention across all token pairs, producing an accurate relevance distribution.*
  >
  > *In our quantitative RAG benchmark, this hybrid pipeline achieved a Mean Reciprocal Rank (MRR) of 1.000 and Precision@1 of 1.000 (achieved on a controlled synthetic technical retrieval benchmark consisting of 4 queries and 6 chunks)."*

---

### Phase 4: Citation Veracity Engine & Interactive PDF Highlighting (1:55 – 2:35)
- **Visual Action:** In the Autonomous Research workspace, highlight the citation veracity badge (`🛡️ Citation Veracity: 100% (Verified)`). Click the citation pill to open the dual-pane in-app PDF viewer. Demonstrate how the canvas navigates directly to the cited page and highlights the matching sentence derived from the PDF.js text layer (note: interactive chat displays static citation badges).
- **Talk Track:**
  > *"Here is the most critical feature of ResearchIQ: **Factual Veracity and Provenance**.*
  >
  > *When an answer is synthesized, claim-level citation verification combines bi-encoder semantic cosine similarity, lexical token overlap, and numerical consistency heuristics to assess whether generated claims are supported by retrieved evidence. This is distinct from our Cross-Encoder reranking model, which operates during candidate retrieval.*
  >
  > *In the Autonomous Research workspace, verified claims link to an interactive embedded `pdfjs-dist` viewer. The frontend derives highlight positions from PDF.js text-layer information and anchor phrases, navigating directly to the cited page and highlighting the text in-place. (Note: Interactive Chat currently displays static citation badges and does not open the PDF viewer)."*

---

### Phase 5: Autonomous Multi-Agent Graph & Reporting (2:35 – 3:00)
- **Visual Action:** Navigate to the Research Dossier view (`http://localhost/research`) or show exported ReportLab PDF / docx dossier files.
- **Talk Track:**
  > *"For complex, multi-faceted inquiries, ResearchIQ provides a multi-agent research graph built on LangGraph:*
  > - *A **Query Decomposer** breaks complex questions into sub-hypotheses.*
  > - *A **Conditional Router** dynamically decides whether to search internal indexed documents or query live web sources via Tavily.*
  > - *An **Evidence Synthesizer** merges cross-document findings and streams progress in real time via Server-Sent Events (SSE).*
  > - *Finally, an automated reporting engine compiles publication-grade dossiers into PDF, Word, or Markdown format complete with executive summaries, source tables, and audit logs.*
  >
  > *The entire codebase is verified with 168 automated tests (166 passed, 2 skipped requiring host OCR and live OpenRouter credentials respectively), 12 Playwright browser journeys (validating browser workflows via mocked API route interception), and runs inside a hardened Docker Compose environment."*

---

## 🛡️ 3. Handling Known Limitations Like a Senior Engineer

During your interview or demo, address the operational boundaries proactively before the interviewer asks:

### Talking Point: OpenRouter API Quota & Zero-Cost Mandate
> **Interviewer Question:** *"Can you show me a live LLM streaming response right now?"*
>
> **Your Engineering Response:**
> *"The backend connects to external LLM providers via LangChain's `ChatOpenAI` abstraction, configured for OpenRouter's free-tier `meta-llama/llama-3.3-70b-instruct`. During baseline live qualification, the free upstream provider returned `HTTP 429` (credit quota exhausted).*
>
> *In production and portfolio development, I strictly adhere to zero-unauthorized-cost guidelines. Rather than masking the issue with unvetted paid accounts or brittle hacks, I verified the entire pipeline deterministically:*
> 1. *The vector embeddings, document chunking, and ChromaDB indexing run 100% offline using locally mounted Hugging Face models.*
> 2. *The hybrid retrieval, reranker, and citation verification engines are covered by 168 automated unit and integration tests (166 passed, 2 skipped requiring host OCR stack and live OpenRouter credentials respectively).*
> 3. *Because the backend adheres to the OpenAI API specification, any local inference server (like Ollama running `llama3.2` on port 11434) can be plugged in by changing a single `.env` variable (`LLM_BASE_URL`), without altering a single line of backend code."*

---

## 💡 4. High-Impact Closing Statement for Interviewers

> *"To summarize: ResearchIQ isn't just another generic wrapper around an LLM chat endpoint. It is a full-stack, enterprise-grade document intelligence system designed from the ground up for reliability, tenant safety, factual veracity, and production maintainability.*
>
> *I designed it to demonstrate the exact competencies required of an AI Engineer: deep understanding of embeddings and vector mechanics, hybrid search heuristics, cross-encoder cross-attention, stateful multi-agent orchestration with LangGraph, secure asynchronous API engineering with FastAPI, and hardened Docker containerization."*

---

## 🛠️ 5. Pre-Demo Preparation Checklist

Before presenting:
1. [ ] Confirm Docker containers are running:
   ```bash
   docker ps --format "table {{.Names}}\t{{.Status}}\t{{.Ports}}"
   ```
   Both containers must display `Up (healthy)`.
2. [ ] Open `http://localhost/` in Google Chrome or Edge. Ensure zoom level is 100%.
3. [ ] Prepare a clean sample PDF document (e.g., an annual report or technical specification).
4. [ ] Verify that test user credentials are ready or register a fresh workspace user.
5. [ ] Keep terminal ready with `pytest` execution command to demonstrate the 166-passing test suite (168 collected) if requested by the interviewer.

