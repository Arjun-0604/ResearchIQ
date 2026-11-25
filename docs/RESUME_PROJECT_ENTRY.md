# 📄 ResearchIQ — Resume Project Entry & ATS Guide

This guide provides recruiter-ready, ATS-optimized project descriptions, impact bullet points, and technology keywords for **ResearchIQ — AI Research Document Agent**, tailored for **AI Engineer Intern**, **Generative AI Intern**, and **Junior AI Engineer** applications.

---

## 📌 Quick Reference Data Card

| Field | Resume Content |
|:---|:---|
| **Project Title** | **ResearchIQ — AI Research Document Agent** |
| **One-Line Tagline** | Enterprise-grade agentic document intelligence platform featuring hybrid RAG, cross-encoder reranking, claim-level citation verification, and interactive PDF deep-linking. |
| **GitHub Repository** | `https://github.com/Arjun-0604/ResearchIQ` |
| **Target Roles** | AI Engineer Intern · Generative AI Intern · Machine Learning Engineer · Full-Stack AI Engineer |
| **Core Tech Stack** | Python 3.12, FastAPI, React 18, TypeScript, LangGraph, LangChain, ChromaDB, Hugging Face Transformers, Cross-Encoder, Docker, NGINX |
| **Key Quantitative Metrics** | 168 Total Tests (166 Passed, 2 Skipped), 12 Playwright E2E Specs (Mocked API), MRR 1.000, Precision@1 1.000 (Synthetic Benchmark), 384-d Dense Embeddings |

---

## 💼 Format 1: Comprehensive ATS-Optimized Entry (Standard 2-Page Resume)

Use this format when applying through enterprise ATS portals (Workday, Greenhouse, Lever, Taleo) or for AI/ML-focused positions.

### **ResearchIQ — AI Research Document Intelligence Platform**
*Full-Stack AI Engineering Project* | [GitHub Repository](https://github.com/Arjun-0604/ResearchIQ)
*Technologies:* Python, FastAPI, React 18, LangGraph, LangChain, ChromaDB, Hugging Face Transformers, Cross-Encoder, SQLite, Docker, Playwright

- **Engineered a High-Performance Hybrid RAG Pipeline:** Architected a multi-stage retrieval architecture combining 384-dimensional dense semantic vectors (`all-MiniLM-L6-v2`) and lexical n-gram token overlap (70/30 weighting), reranked via a neural Cross-Encoder (`ms-marco-MiniLM-L-6-v2`) with circuit-breaker fallback, achieving **MRR 1.000** and **Precision@1 1.000** on a controlled synthetic technical retrieval benchmark (4 queries, 6 chunks).
- **Architected Autonomous Multi-Agent Research Graphs:** Implemented a stateful, cyclic workflow in LangGraph orchestrating dynamic query decomposition, conditional routing between internal vector indices and external web APIs (Tavily), parallel synthesis, and real-time Server-Sent Events (SSE) token streaming.
- **Developed Fact-Grounded Citation & Visual Provenance Engine:** Built an automated citation verification system decomposing LLM responses into atomic claims, scoring factual alignment via bi-encoder semantic cosine similarity, lexical token overlap, and numerical consistency heuristics (distinct from Cross-Encoder retrieval reranking); engineered direct in-app PDF page navigation and text highlighting in the Autonomous Research workspace using `pdfjs-dist` text-layer anchoring.
- **Hardened Production Containerization & Security:** Deployed a multi-container Docker Compose infrastructure with unprivileged non-root users (`appuser`), NGINX reverse proxy, offline model bind-mounting, sliding-window rate limiting, bcrypt JWT authentication (72-byte safe hashing), and strict multi-tenant collection isolation in ChromaDB.
- **Enforced Rigorous Quality Assurance:** Authored 168 automated backend tests across unit, integration, and security suites (166 passed, 2 skipped requiring host OCR stack and live OpenRouter credentials respectively) and 12 Playwright browser journeys (validating UI workflows via mocked API route interception), ensuring regression-free functionality.

---

## ⚡ Format 2: High-Impact Concise Entry (Single-Page Resume)

Use this version when space is constrained on a 1-page software engineering resume.

### **ResearchIQ — AI Research Document Agent** | *Python, FastAPI, React, LangGraph, ChromaDB, Docker*
- **Multi-Stage Hybrid RAG:** Architected semantic retrieval combining 384-d dense embeddings (`all-MiniLM-L6-v2`) and lexical keyword matching reranked by a neural Cross-Encoder, achieving **MRR 1.000** and **Precision@1 1.000** on a controlled synthetic retrieval benchmark (4 queries, 6 chunks).
- **Claim Verification & Visual Provenance:** Engineered an automated claim-level citation verifier combining bi-encoder cosine similarity, lexical overlap, and numerical consistency heuristics to validate factual grounding, with text-layer PDF highlighting in the Autonomous Research workspace.
- **Production Containerization & QA:** Built a hardened Docker Compose stack (FastAPI + NGINX React SPA) with non-root security, multi-tenant ChromaDB isolation, and offline model execution; validated with **168 backend tests (166 passed, 2 skipped)** and **12 Playwright browser journeys (mocked API)**.

---

## 🎯 Format 3: Bullet Bank (Mix & Match by Role Focus)

Select the most relevant bullets depending on the job posting focus:

### A. If Applying for an AI/LLM / Generative AI Intern Role:
- Designed and benchmarked a hybrid retrieval pipeline integrating dense bi-encoder embeddings (384-d) with lexical n-gram scoring, followed by cross-attention neural reranking (`ms-marco-MiniLM-L-6-v2`), outperforming standalone dense search with **MRR 1.000** (achieved on a controlled synthetic benchmark of 4 queries and 6 chunks).
- Built a stateful multi-agent research graph in LangGraph featuring cyclic query decomposition, conditional internal/external routing, and parallel multi-source evidence synthesis.
- Implemented automated claim-level citation verification combining bi-encoder cosine similarity, lexical token overlap, and numerical consistency heuristics to eliminate ungrounded hallucinations.

### B. If Applying for a Backend / Systems AI Role:
- Built an asynchronous high-throughput REST API using FastAPI and Python 3.12, handling PDF ingestion, background text extraction (pypdf/Tesseract OCR), and Server-Sent Events (SSE) streaming.
- Implemented robust multi-tenant data architecture in ChromaDB and SQLite (WAL mode), guaranteeing strict user workspace partitioning and eliminating cross-tenant data leakage (`HTTP 403`).
- Containerized full-stack deployment with Docker Compose, enforcing unprivileged user execution (`appuser`, UID 10001), healthcheck policies, and offline transformer model bind-mounting.

### C. If Applying for a Full-Stack / Product AI Role:
- Developed a dual-pane React 18 single-page application integrating `pdfjs-dist` in the Autonomous Research workspace for document rendering, text-layer highlight overlays, and citation deep-linking (interactive chat displays static citation badges).
- Designed responsive interfaces with Tailwind CSS and Lucide icons, including real-time document upload progress, citation veracity scorecards, and research dossier export (PDF/DOCX/MD).
- Authored 12 browser user journeys in Playwright covering authentication, PDF streaming, workspace navigation, and error boundaries (using mocked API route interception to validate browser workflows).

---

## 🏷️ Technical Skills & ATS Keyword List

Include these keywords in the **Skills** section of your resume to maximize ATS match rates:

```text
Languages: Python 3.12, TypeScript, JavaScript (ES6+), SQL, HTML5/CSS3
AI / LLM & NLP: Retrieval-Augmented Generation (RAG), LangChain, LangGraph, Vector Embeddings, ChromaDB, Sentence Transformers (all-MiniLM-L6-v2), Cross-Encoder Reranking, Claim-Level Citation Verification, Prompt Engineering, Semantic Search, Hallucination Mitigation
Backend & Systems: FastAPI, Asynchronous Programming (asyncio), RESTful APIs, Server-Sent Events (SSE), SQLite (WAL mode), Pydantic v2, PyPDF, Tesseract OCR, ReportLab, python-docx
Frontend: React 18, Vite, Tailwind CSS, pdfjs-dist, Canvas Rendering, Lucide React, Axios, Single Page Applications (SPA)
DevOps & Cloud: Docker, Docker Compose, NGINX Reverse Proxy, Multi-Stage Builds, Linux/Alpine, Git/GitHub, CI/CD Concepts
Testing & Quality: Pytest, Playwright E2E, Unit Testing, Integration Testing, RAG Benchmarking (MRR, Precision@K), Test-Driven Development (TDD)
Security: JWT Authentication, Bcrypt Password Hashing (72-Byte Boundary), Tenant Isolation, Role-Based Access Control (RBAC), Rate Limiting, OWASP Best Practices
```

---

## 📊 Summary of Verified Proof Points (Keep Ready for Interviews)

When recruiters or interviewers ask for evidence, reference these exact verified numbers:
- **168 Total Automated Tests:** 166 passed, 2 skipped (requiring host OCR stack and live OpenRouter credentials respectively; 0 failures).
- **12 Playwright Browser Tests:** 12 passed (validating UI workflows via mocked API route interception, not live backend integration).
- **RAG Evaluation Score:** MRR (Mean Reciprocal Rank) = `1.000`, Precision@1 = `1.000` (achieved on a controlled synthetic technical retrieval benchmark consisting of 4 queries and 6 chunks).
- **Vector Dimension:** 384 dimensions (`all-MiniLM-L6-v2`).
- **Chunk Size / Overlap:** 1,000 characters / 200 characters overlap (via RecursiveCharacterTextSplitter) with page and character provenance metadata.
- **Container Health:** Dual Docker containers (`backend` + `frontend`) running with active continuous healthchecks.

