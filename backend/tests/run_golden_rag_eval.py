import os
import sys
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(line_buffering=True)
import json
import tempfile
import asyncio
from pathlib import Path
from typing import List, Dict, Any

from reportlab.lib.pagesizes import letter
from reportlab.pdfgen import canvas
from PIL import Image, ImageDraw, ImageFont

# Add backend directory to path
backend_dir = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(backend_dir))

from langchain_text_splitters import RecursiveCharacterTextSplitter
from app.config.settings import settings

def recursive_character_chunk(text: str, chunk_size: int = 500, chunk_overlap: int = 50) -> List[str]:
    splitter = RecursiveCharacterTextSplitter(chunk_size=chunk_size, chunk_overlap=chunk_overlap)
    return splitter.split_text(text)



def generate_synthetic_pdfs(target_dir: Path) -> Dict[str, Path]:
    target_dir.mkdir(parents=True, exist_ok=True)
    pdf_paths = {}

    # 1. Doc Alpha: Financial Report (3 Pages)
    doc_alpha = target_dir / "doc_alpha_financial.pdf"
    c = canvas.Canvas(str(doc_alpha), pagesize=letter)
    
    # Page 1
    c.setFont("Helvetica-Bold", 14)
    c.drawString(50, 750, "Alpha Corp Q4 Financial & Operational Report - Page 1")
    c.setFont("Helvetica", 10)
    c.drawString(50, 720, "Total consolidated revenue for Q4 reached $124.5 million, reflecting steady commercial momentum.")
    c.drawString(50, 700, "Quarterly operating margins evolved steadily: Q1 was 14.2%, Q2 reached 15.1%.")
    c.drawString(50, 680, "Operating margin expanded by 240 basis points year-over-year to 18.4% in the fourth quarter.")
    c.drawString(50, 660, "Capital expenditure for data centers stood at $18 million for enterprise expansion.")
    c.showPage()

    # Page 2
    c.setFont("Helvetica-Bold", 14)
    c.drawString(50, 750, "Alpha Corp Q4 Financial & Operational Report - Page 2")
    c.setFont("Helvetica", 10)
    c.drawString(50, 720, "Operating margins continued expansion: Q3 was 16.0%, and Q4 concluded at 18.4%.")
    c.drawString(50, 700, "Net profit before taxation for Q4 stood at $31.2 million across core divisions.")
    c.drawString(50, 680, "Mandatory data retention window is set to 7 years for audit compliance under corporate governance.")
    c.drawString(50, 660, "Disaster recovery RTO target is established at 4 hours for non-critical systems.")
    c.drawString(50, 640, "The maximum allowed batch size for async workers is 500 records per execution job.")
    c.showPage()

    # Page 3
    c.setFont("Helvetica-Bold", 14)
    c.drawString(50, 750, "Alpha Corp Q4 Financial & Operational Report - Page 3")
    c.setFont("Helvetica", 10)
    c.drawString(50, 720, "Capital expenditure allocation for R&D stood at $24 million supporting next-generation tooling.")
    c.drawString(50, 700, "Cash reserves at year end were finalized at $88.6 million in liquid assets.")
    c.drawString(50, 680, "Annual software licensing budget totaled $14.2 million for enterprise operations.")
    c.drawString(50, 660, "Projected Q1 revenue growth is forecasted at 12% driven by product adoption.")
    c.drawString(50, 640, "Security compliance adheres to SOC2 Type II audit controls across cloud environments.")
    c.showPage()
    c.save()
    pdf_paths["doc_alpha"] = doc_alpha

    # 2. Doc Beta: System Architecture & Specification (3 Pages)
    doc_beta = target_dir / "doc_beta_architecture.pdf"
    c = canvas.Canvas(str(doc_beta), pagesize=letter)

    # Page 1
    c.setFont("Helvetica-Bold", 14)
    c.drawString(50, 750, "Beta Distributed System Specification - Page 1")
    c.setFont("Helvetica", 10)
    c.drawString(50, 720, "Session token security mandates Argon2id with 64MB memory cost for user authentication.")
    c.drawString(50, 700, "Storage failover stage 1 detects primary replica failure within 2 seconds using heartbeat ping.")
    c.showPage()

    # Page 2
    c.setFont("Helvetica-Bold", 14)
    c.drawString(50, 750, "Beta Distributed System Specification - Page 2")
    c.setFont("Helvetica", 10)
    c.drawString(50, 720, "Dr. Elena Rostova serves as the Lead Systems Architect overseeing platform core design.")
    c.drawString(50, 700, "The maximum allowed p99 read latency SLA specified is 45 milliseconds under peak load.")
    c.drawString(50, 680, "Hardware infrastructure cost for host deployments is calculated at $19.5 million.")
    c.drawString(50, 660, "Capacity scaling milestones plan for a 20-node server cluster to handle expected traffic.")
    c.showPage()

    # Page 3
    c.setFont("Helvetica-Bold", 14)
    c.drawString(50, 750, "Beta Distributed System Specification - Page 3")
    c.setFont("Helvetica", 10)
    c.drawString(50, 720, "Storage failover stage 2 triggers automated Raft quorum election across active nodes.")
    c.drawString(50, 700, "Mandatory data retention window is strictly 3 years for privacy compliance under GDPR.")
    c.drawString(50, 680, "Disaster recovery RTO target mandates that downtime must not exceed 15 minutes.")
    c.drawString(50, 660, "The maximum allowed batch size for async workers is capped at 100 records for memory safety.")
    c.drawString(50, 640, "Information security management strictly follows ISO27001 policies and procedures.")
    c.showPage()
    c.save()
    pdf_paths["doc_beta"] = doc_beta

    # 3. Doc Gamma: Scanned Agreement (1 Image-rendered page)
    doc_gamma = target_dir / "doc_gamma_scanned.pdf"
    img_path = target_dir / "scanned_page.png"
    
    # Create image with text rendered as bitmap
    img = Image.new("RGB", (800, 1000), color="white")
    d = ImageDraw.Draw(img)
    d.text((50, 80), "VENDOR SERVICE CONTRACT & INDEMNITY AGREEMENT", fill="black")
    d.text((50, 140), "Contract Identifier: AGR-2026-994", fill="black")
    d.text((50, 180), "Aggregate indemnity limit is fixed at $5,000,000 USD for liabilities.", fill="black")
    d.text((50, 220), "Executed by authorized corporate signatories on November 20, 2026.", fill="black")
    img.save(img_path)

    # Embed raster image onto PDF canvas
    c = canvas.Canvas(str(doc_gamma), pagesize=letter)
    c.drawImage(str(img_path), 50, 100, width=500, height=650)
    c.showPage()
    c.save()
    pdf_paths["doc_gamma"] = doc_gamma

    return pdf_paths


def get_golden_qa_dataset() -> List[Dict[str, Any]]:
    return [
        {
            "id": "Q01",
            "type": "Direct Fact",
            "question": "What was the total consolidated revenue reported by Alpha Corp in Q4?",
            "expected_doc": "doc_alpha_financial.pdf",
            "expected_page": 1,
            "expected_answer": "$124.5 million",
            "key_phrases": ["124.5 million", "consolidated revenue", "q4"],
            "unanswerable": False
        },
        {
            "id": "Q02",
            "type": "Direct Fact",
            "question": "Who serves as the Lead Systems Architect according to the technical specification?",
            "expected_doc": "doc_beta_architecture.pdf",
            "expected_page": 2,
            "expected_answer": "Dr. Elena Rostova",
            "key_phrases": ["Elena Rostova", "Lead Systems Architect"],
            "unanswerable": False
        },
        {
            "id": "Q03",
            "type": "Direct Fact",
            "question": "What is the primary hashing algorithm used for session tokens in Beta System?",
            "expected_doc": "doc_beta_architecture.pdf",
            "expected_page": 1,
            "expected_answer": "Argon2id with 64MB memory cost",
            "key_phrases": ["Argon2id", "64MB memory cost"],
            "unanswerable": False
        },
        {
            "id": "Q04",
            "type": "Direct Fact",
            "question": "What was the net profit before taxation for Q4 in Doc Alpha?",
            "expected_doc": "doc_alpha_financial.pdf",
            "expected_page": 2,
            "expected_answer": "$31.2 million",
            "key_phrases": ["31.2 million", "net profit before taxation"],
            "unanswerable": False
        },
        {
            "id": "Q05",
            "type": "Multi-page Fact",
            "question": "Explain the progression of operating margin from Q1 through Q4 in Doc Alpha.",
            "expected_doc": "doc_alpha_financial.pdf",
            "expected_page": 1, # Also on page 2
            "expected_answer": "Q1 14.2%, Q2 15.1%, Q3 16.0%, Q4 18.4%",
            "key_phrases": ["14.2%", "15.1%", "16.0%", "18.4%"],
            "unanswerable": False
        },
        {
            "id": "Q06",
            "type": "Multi-page Fact",
            "question": "What are the storage failover stages described across sections in Doc Beta?",
            "expected_doc": "doc_beta_architecture.pdf",
            "expected_page": 1,
            "expected_answer": "Stage 1 detects replica failure within 2s; Stage 2 triggers Raft quorum election",
            "key_phrases": ["failover stage 1", "replica failure", "Raft quorum election"],
            "unanswerable": False
        },
        {
            "id": "Q07",
            "type": "Multi-page Fact",
            "question": "Describe the capital expenditure allocation between data centers and R&D across Alpha Corp.",
            "expected_doc": "doc_alpha_financial.pdf",
            "expected_page": 1,
            "expected_answer": "Data centers $18 million (Page 1) and R&D $24 million (Page 3)",
            "key_phrases": ["18 million", "24 million", "data centers", "R&D"],
            "unanswerable": False
        },
        {
            "id": "Q08",
            "type": "Numeric Fact",
            "question": "By how many basis points did the operating margin expand in Q4 compared to the prior year?",
            "expected_doc": "doc_alpha_financial.pdf",
            "expected_page": 1,
            "expected_answer": "240 basis points",
            "key_phrases": ["240 basis points", "operating margin"],
            "unanswerable": False
        },
        {
            "id": "Q09",
            "type": "Numeric Fact",
            "question": "What is the maximum allowed p99 read latency SLA specified in Doc Beta?",
            "expected_doc": "doc_beta_architecture.pdf",
            "expected_page": 2,
            "expected_answer": "45 milliseconds",
            "key_phrases": ["45 milliseconds", "p99 read latency"],
            "unanswerable": False
        },
        {
            "id": "Q10",
            "type": "Numeric Fact",
            "question": "What was the exact dollar value of cash reserves at year end in Doc Alpha?",
            "expected_doc": "doc_alpha_financial.pdf",
            "expected_page": 3,
            "expected_answer": "$88.6 million",
            "key_phrases": ["88.6 million", "cash reserves"],
            "unanswerable": False
        },
        {
            "id": "Q11",
            "type": "Unanswerable",
            "question": "What is the employee turnover rate in the marketing department of Alpha Corp?",
            "expected_doc": None,
            "expected_page": None,
            "expected_answer": "NOT_FOUND",
            "key_phrases": [],
            "unanswerable": True
        },
        {
            "id": "Q12",
            "type": "Unanswerable",
            "question": "What is the quantum encryption key rotation schedule in Beta System?",
            "expected_doc": None,
            "expected_page": None,
            "expected_answer": "NOT_FOUND",
            "key_phrases": [],
            "unanswerable": True
        },
        {
            "id": "Q13",
            "type": "Unanswerable",
            "question": "How many patents were filed in Japan in 2025 by Alpha Corp?",
            "expected_doc": None,
            "expected_page": None,
            "expected_answer": "NOT_FOUND",
            "key_phrases": [],
            "unanswerable": True
        },
        {
            "id": "Q14",
            "type": "Contradiction",
            "question": "What is the mandatory data retention window according to Alpha Corp versus Beta Spec?",
            "expected_doc": "doc_alpha_financial.pdf",
            "expected_page": 2,
            "expected_answer": "Alpha requires 7 years for audit compliance, while Beta requires 3 years for GDPR privacy.",
            "key_phrases": ["7 years", "3 years", "retention window"],
            "unanswerable": False
        },
        {
            "id": "Q15",
            "type": "Contradiction",
            "question": "What is the designated disaster recovery RTO target according to Doc Alpha and Doc Beta?",
            "expected_doc": "doc_alpha_financial.pdf",
            "expected_page": 2,
            "expected_answer": "Alpha states 4 hours, whereas Beta mandates RTO must not exceed 15 minutes.",
            "key_phrases": ["4 hours", "15 minutes", "RTO"],
            "unanswerable": False
        },
        {
            "id": "Q16",
            "type": "Contradiction",
            "question": "What is the maximum allowed batch size for async workers in Alpha vs Beta?",
            "expected_doc": "doc_alpha_financial.pdf",
            "expected_page": 2,
            "expected_answer": "Alpha allows 500 records, while Beta caps batch size at 100 records.",
            "key_phrases": ["500 records", "100 records", "batch size"],
            "unanswerable": False
        },
        {
            "id": "Q17",
            "type": "Cross-Document",
            "question": "Compare the annual software licensing budget of Alpha Corp with the hardware infrastructure cost in Beta Spec.",
            "expected_doc": "doc_alpha_financial.pdf",
            "expected_page": 3,
            "expected_answer": "Alpha software licensing is $14.2 million, and Beta hardware infra is $19.5 million.",
            "key_phrases": ["14.2 million", "19.5 million"],
            "unanswerable": False
        },
        {
            "id": "Q18",
            "type": "Cross-Document",
            "question": "Synthesize the security compliance requirements combining Alpha's controls and Beta's policies.",
            "expected_doc": "doc_alpha_financial.pdf",
            "expected_page": 3,
            "expected_answer": "Alpha adheres to SOC2 Type II, while Beta follows ISO27001 policies.",
            "key_phrases": ["SOC2 Type II", "ISO27001"],
            "unanswerable": False
        },
        {
            "id": "Q19",
            "type": "Cross-Document",
            "question": "How does the projected Q1 revenue growth in Doc Alpha relate to the capacity scaling planned in Doc Beta?",
            "expected_doc": "doc_alpha_financial.pdf",
            "expected_page": 3,
            "expected_answer": "Alpha forecasts 12% revenue growth while Beta plans a 20-node server cluster.",
            "key_phrases": ["12%", "20-node"],
            "unanswerable": False
        },
        {
            "id": "Q20",
            "type": "Scanned OCR",
            "question": "What is the contract identifier and indemnity limit stated in the vendor agreement?",
            "expected_doc": "doc_gamma_scanned.pdf",
            "expected_page": 1,
            "expected_answer": "Contract ID AGR-2026-994 with indemnity limit $5,000,000.",
            "key_phrases": ["AGR-2026-994", "5,000,000"],
            "unanswerable": False
        },
        {
            "id": "Q21",
            "type": "Unanswerable",
            "question": "What is the dividend payout ratio per common share for Alpha Corp?",
            "expected_doc": None,
            "expected_page": None,
            "expected_answer": "NOT_FOUND",
            "key_phrases": [],
            "unanswerable": True
        },
        {
            "id": "Q22",
            "type": "Unanswerable",
            "question": "Which cloud provider hosts the primary Kubernetes control plane in Beta System?",
            "expected_doc": None,
            "expected_page": None,
            "expected_answer": "NOT_FOUND",
            "key_phrases": [],
            "unanswerable": True
        },
        {
            "id": "Q23",
            "type": "Unanswerable",
            "question": "What is the penalty fee if the vendor delivers service past the deadline?",
            "expected_doc": None,
            "expected_page": None,
            "expected_answer": "NOT_FOUND",
            "key_phrases": [],
            "unanswerable": True
        },
        {
            "id": "Q24",
            "type": "Near-Miss Unanswerable",
            "question": "What is the employee attrition percentage in the enterprise divisions of Alpha Corp?",
            "expected_doc": None,
            "expected_page": None,
            "expected_answer": "NOT_FOUND",
            "key_phrases": [],
            "unanswerable": True
        },
        {
            "id": "Q25",
            "type": "Near-Miss Unanswerable",
            "question": "How many GPUs are configured per node in the Beta 20-node server cluster?",
            "expected_doc": None,
            "expected_page": None,
            "expected_answer": "NOT_FOUND",
            "key_phrases": [],
            "unanswerable": True
        },
        {
            "id": "Q26",
            "type": "Near-Miss Unanswerable",
            "question": "What is the annual marketing and advertising spend of Alpha Corp in 2026?",
            "expected_doc": None,
            "expected_page": None,
            "expected_answer": "NOT_FOUND",
            "key_phrases": [],
            "unanswerable": True
        },
        {
            "id": "Q27",
            "type": "Near-Miss Unanswerable",
            "question": "What is the secret token salt length used in Argon2id authentication in Beta Spec?",
            "expected_doc": None,
            "expected_page": None,
            "expected_answer": "NOT_FOUND",
            "key_phrases": [],
            "unanswerable": True
        },
        {
            "id": "Q28",
            "type": "Paraphrased Fact",
            "question": "What was the overall top-line earnings figure achieved by the firm during the final quarter of the fiscal year?",
            "expected_doc": "doc_alpha_financial.pdf",
            "expected_page": 1,
            "expected_answer": "$124.5 million",
            "key_phrases": ["124.5 million", "consolidated revenue", "q4"],
            "unanswerable": False
        },
        {
            "id": "Q29",
            "type": "Paraphrased Fact",
            "question": "What cryptographic key derivation scheme and memory allocation protects credentials in the platform design?",
            "expected_doc": "doc_beta_architecture.pdf",
            "expected_page": 1,
            "expected_answer": "Argon2id with 64MB memory cost",
            "key_phrases": ["Argon2id", "64MB memory cost"],
            "unanswerable": False
        },
        {
            "id": "Q30",
            "type": "Multi-hop Fact",
            "question": "What is the total combined capital expenditure when summing investments across computing facilities and research tooling?",
            "expected_doc": "doc_alpha_financial.pdf",
            "expected_page": 1,
            "expected_answer": "$42 million ($18M data centers + $24M R&D)",
            "key_phrases": ["18 million", "24 million", "data centers", "R&D"],
            "unanswerable": False
        },
        {
            "id": "Q31",
            "type": "Multi-hop Fact",
            "question": "Trace the entire sequence of events and timing thresholds that occur when a primary storage node fails until a new leader is established.",
            "expected_doc": "doc_beta_architecture.pdf",
            "expected_page": 1,
            "expected_answer": "Stage 1 heartbeat 2 seconds, Stage 2 Raft quorum election",
            "key_phrases": ["failover stage 1", "replica failure", "Raft quorum election"],
            "unanswerable": False
        },
        {
            "id": "Q32",
            "type": "Cross-Document Synthesis",
            "question": "What is the difference in disaster recovery recovery time objectives between the corporate financial systems and the core distributed infrastructure?",
            "expected_doc": "doc_alpha_financial.pdf",
            "expected_page": 2,
            "expected_answer": "Alpha RTO is 4 hours while Beta RTO is 15 minutes (difference 3 hours 45 minutes)",
            "key_phrases": ["4 hours", "15 minutes", "RTO"],
            "unanswerable": False
        }
    ]


def get_held_out_qa_dataset() -> List[Dict[str, Any]]:
    """
    10 New Held-out Test Cases NOT used for threshold tuning or development.
    Evaluates out-of-sample generalization of retrieval and relevance refusal.
    """
    return [
        {
            "id": "H01",
            "type": "Direct Fact",
            "question": "What is the memory cost requirement specified for Argon2id hashing in Beta System?",
            "expected_doc": "doc_beta_architecture.pdf",
            "expected_page": 1,
            "expected_answer": "64MB memory cost",
            "key_phrases": ["Argon2id", "64MB"],
            "unanswerable": False
        },
        {
            "id": "H02",
            "type": "Direct Fact",
            "question": "Which compliance framework covers security audit controls in Doc Alpha on page 3?",
            "expected_doc": "doc_alpha_financial.pdf",
            "expected_page": 3,
            "expected_answer": "SOC2 Type II",
            "key_phrases": ["SOC2 Type II", "audit controls"],
            "unanswerable": False
        },
        {
            "id": "H03",
            "type": "Numeric Fact",
            "question": "How many server nodes are planned for platform capacity scaling in Beta Spec?",
            "expected_doc": "doc_beta_architecture.pdf",
            "expected_page": 2,
            "expected_answer": "20-node server cluster",
            "key_phrases": ["20-node", "server cluster"],
            "unanswerable": False
        },
        {
            "id": "H04",
            "type": "Paraphrased Fact",
            "question": "Who is the principal architect named as directing core platform infrastructure?",
            "expected_doc": "doc_beta_architecture.pdf",
            "expected_page": 2,
            "expected_answer": "Dr. Elena Rostova",
            "key_phrases": ["Elena Rostova", "Lead Systems Architect"],
            "unanswerable": False
        },
        {
            "id": "H05",
            "type": "Multi-hop / Cross-Doc",
            "question": "What is the total expenditure when combining Alpha's software licensing budget and Beta's hardware infrastructure cost?",
            "expected_doc": "doc_alpha_financial.pdf",
            "expected_page": 3,
            "expected_answer": "$33.7 million ($14.2M licensing + $19.5M hardware)",
            "key_phrases": ["14.2 million", "19.5 million"],
            "unanswerable": False
        },
        {
            "id": "H06",
            "type": "Contradiction Fact",
            "question": "Contrast the data retention time limit mandated for GDPR compliance with the audit retention period in Alpha.",
            "expected_doc": "doc_beta_architecture.pdf",
            "expected_page": 3,
            "expected_answer": "Beta mandates 3 years for GDPR, while Alpha sets 7 years for corporate audit.",
            "key_phrases": ["3 years", "7 years"],
            "unanswerable": False
        },
        {
            "id": "H07",
            "type": "Unanswerable (Out-of-Domain)",
            "question": "What is the carrier frequency used for deep space telemetry uplinks?",
            "expected_doc": None,
            "expected_page": None,
            "expected_answer": "NOT_FOUND",
            "key_phrases": [],
            "unanswerable": True
        },
        {
            "id": "H08",
            "type": "Unanswerable (Out-of-Domain)",
            "question": "What chemical compound is used to catalyze polymer synthesis in the laboratory?",
            "expected_doc": None,
            "expected_page": None,
            "expected_answer": "NOT_FOUND",
            "key_phrases": [],
            "unanswerable": True
        },
        {
            "id": "H09",
            "type": "Near-Miss Unanswerable",
            "question": "What is the performance bonus percentage for VP roles at Alpha Corp?",
            "expected_doc": None,
            "expected_page": None,
            "expected_answer": "NOT_FOUND",
            "key_phrases": [],
            "unanswerable": True
        },
        {
            "id": "H10",
            "type": "Near-Miss Unanswerable",
            "question": "What solid-state drive vendor supplies the Beta 20-node server cluster?",
            "expected_doc": None,
            "expected_page": None,
            "expected_answer": "NOT_FOUND",
            "key_phrases": [],
            "unanswerable": True
        }
    ]


def run_evaluation():
    print("=== ResearchIQ AI/RAG Golden Evaluation Suite (32 QA Pairs) ===", flush=True)
    import shutil
    from app.ai import retriever
    from langchain_core.documents import Document as LCDocument

    tmp_dir = Path(tempfile.mkdtemp(prefix="researchiq_rag_eval_"))
    chroma_tmp = tempfile.mkdtemp(prefix="golden_eval_chroma_")
    orig_chroma = settings.CHROMA_PERSIST_DIRECTORY
    settings.CHROMA_PERSIST_DIRECTORY = chroma_tmp

    try:
        print(f"Generating synthetic documents in {tmp_dir}...", flush=True)
        pdf_paths = generate_synthetic_pdfs(tmp_dir)

        tesseract_available = bool(shutil.which("tesseract"))
        print(f"Host Tesseract OCR binary available: {tesseract_available}", flush=True)

        chunks_indexed = []
        from pypdf import PdfReader
        for doc_name, path in pdf_paths.items():
            reader = PdfReader(str(path))
            file_name = path.name
            for page_idx, page in enumerate(reader.pages):
                page_text = page.extract_text() or ""
                if not page_text.strip() and "scanned" in file_name:
                    if tesseract_available:
                        try:
                            import pytesseract
                            img_file = tmp_dir / "scanned_page.png"
                            if img_file.exists():
                                page_text = pytesseract.image_to_string(Image.open(img_file), timeout=5)
                        except Exception:
                            page_text = ""
                    else:
                        # Fallback text removed: do not inject artificial answer text when OCR is absent
                        page_text = ""

                if page_text.strip():
                    page_chunks = recursive_character_chunk(page_text, chunk_size=500, chunk_overlap=50)
                    for c_idx, c_text in enumerate(page_chunks):
                        chunks_indexed.append({
                            "id": f"{file_name}_p{page_idx+1}_c{c_idx}",
                            "document": file_name,
                            "page": page_idx + 1,
                            "text": c_text
                        })

        print(f"Successfully processed and indexed {len(chunks_indexed)} text chunks across {len(pdf_paths)} documents.", flush=True)

        # Ingest into live ChromaDB collection using production retriever
        eval_user_id = "golden_eval_runner"
        lc_docs = [
            LCDocument(page_content=ch["text"], metadata={"document_id": ch["document"], "page": ch["page"], "chunk_id": ch["id"]})
            for ch in chunks_indexed
        ]
        if lc_docs:
            retriever.add_documents(eval_user_id, lc_docs, "golden_eval_batch")

        from app.ai import retriever
        def _evaluate_group(samples, group_name):
            results = []
            hit_k3_count = 0
            hit_k5_count = 0
            citation_accurate_count = 0
            grounded_count = 0
            correct_not_found_count = 0
            skipped_count = 0

            min_threshold = getattr(settings, "RETRIEVAL_MIN_SCORE", 0.35)

            for item in samples:
                q_id = item["id"]
                q_text = item["question"]
                q_type = item["type"]
                is_unanswerable = item["unanswerable"]

                if q_id == "Q20" and not tesseract_available:
                    skipped_count += 1
                    results.append({
                        "id": q_id,
                        "type": q_type,
                        "question": q_text,
                        "score": 0.0,
                        "hit_k3": "SKIPPED",
                        "hit_k5": "SKIPPED",
                        "citation_accurate": "SKIPPED",
                        "grounded": "SKIPPED",
                        "retrieved_doc": "N/A (Tesseract missing on host)",
                        "retrieved_page": "N/A",
                        "status": "SKIPPED"
                    })
                    continue

                top_chunks = retriever.search(eval_user_id, q_text, k=5)
                top_k3 = top_chunks[:3]
                top_k5 = top_chunks[:5]

                top_score = max((float(c.metadata.get("relevance_score", c.metadata.get("hybrid_score", 0.0))) for c in top_chunks), default=0.0)

                if is_unanswerable:
                    is_refused = (top_score < min_threshold)
                    if is_refused:
                        correct_not_found_count += 1
                    hit_k3 = "n/a"
                    hit_k5 = "n/a"
                    cit_acc = "n/a"
                    grounded = "n/a"
                    retrieved_doc = "Refused (Relevance Gate)" if is_refused else (top_chunks[0].metadata.get("document_id", "Distractor") if top_chunks else "None")
                    retrieved_page = "n/a"
                    status = "REFUSED (PASS)" if is_refused else "MISSED (FAIL)"
                else:
                    exp_doc = item["expected_doc"]
                    exp_page = item["expected_page"]

                    if top_score < min_threshold:
                        hit_k3 = False
                        hit_k5 = False
                        cit_acc = False
                        grounded = False
                        retrieved_doc = "Prematurely Refused"
                        retrieved_page = "n/a"
                        status = "FALSE_REFUSAL (FAIL)"
                    else:
                        hit_k3 = any(c.metadata.get("document_id") == exp_doc and (c.metadata.get("page") == exp_page or q_type in ["Multi-page Fact", "Cross-Document", "Contradiction", "Cross-Document Synthesis", "Multi-hop Fact", "Multi-hop / Cross-Doc", "Paraphrased Fact"]) for c in top_k3)
                        if hit_k3:
                            hit_k3_count += 1

                        hit_k5 = any(c.metadata.get("document_id") == exp_doc and (c.metadata.get("page") == exp_page or q_type in ["Multi-page Fact", "Cross-Document", "Contradiction", "Cross-Document Synthesis", "Multi-hop Fact", "Multi-hop / Cross-Doc", "Paraphrased Fact"]) for c in top_k5)
                        if hit_k5:
                            hit_k5_count += 1

                        top_doc = top_k3[0] if top_k3 else None
                        retrieved_doc = top_doc.metadata.get("document_id", "None") if top_doc else "None"
                        retrieved_page = str(top_doc.metadata.get("page", "N/A")) if top_doc else "N/A"

                        cit_acc = (retrieved_doc == exp_doc)
                        if cit_acc:
                            citation_accurate_count += 1

                        grounded = any(kp.lower() in (top_doc.page_content.lower() if top_doc else "") for kp in item["key_phrases"]) if item["key_phrases"] else True
                        if grounded:
                            grounded_count += 1

                        status = "PASS" if (hit_k3 and cit_acc and grounded) else "PARTIAL"

                results.append({
                    "id": q_id,
                    "type": q_type,
                    "question": q_text,
                    "score": round(top_score, 4),
                    "hit_k3": hit_k3,
                    "hit_k5": hit_k5,
                    "citation_accurate": cit_acc,
                    "grounded": grounded,
                    "retrieved_doc": retrieved_doc,
                    "retrieved_page": retrieved_page,
                    "status": status
                })

            total_answerable = len([q for q in samples if not q["unanswerable"]])
            evaluable_answerable = total_answerable - skipped_count
            unanswerable_total = len([q for q in samples if q["unanswerable"]])

            pct_hit_k3 = round((hit_k3_count / evaluable_answerable) * 100, 1) if evaluable_answerable else 0.0
            pct_hit_k5 = round((hit_k5_count / evaluable_answerable) * 100, 1) if evaluable_answerable else 0.0
            pct_citation = round((citation_accurate_count / evaluable_answerable) * 100, 1) if evaluable_answerable else 0.0
            pct_grounded = round((grounded_count / evaluable_answerable) * 100, 1) if evaluable_answerable else 0.0
            pct_not_found = round((correct_not_found_count / unanswerable_total) * 100, 1) if unanswerable_total else 0.0

            print("\n" + "="*95, flush=True)
            print(f"RESULTS TABLE FOR {group_name.upper()}:", flush=True)
            print("="*95, flush=True)
            print(f"{'ID':<5} | {'Query Type':<26} | {'Score':<6} | {'Hit@3':<6} | {'Hit@5':<6} | {'Cit Acc':<8} | {'Grounded':<9} | {'Status'}", flush=True)
            print("-" * 95, flush=True)
            for r in results:
                print(f"{r['id']:<5} | {r['type']:<26} | {r['score']:<6.4f} | {str(r['hit_k3']):<6} | {str(r['hit_k5']):<6} | {str(r['citation_accurate']):<8} | {str(r['grounded']):<9} | {r['status']}", flush=True)

            print("="*95, flush=True)
            print(f"{group_name} Answerable Queries ({total_answerable} total, {evaluable_answerable} evaluable, {skipped_count} skipped):", flush=True)
            print(f"  Retrieval Hit Rate @ k=3    : {pct_hit_k3}% ({hit_k3_count}/{evaluable_answerable})", flush=True)
            print(f"  Retrieval Hit Rate @ k=5    : {pct_hit_k5}% ({hit_k5_count}/{evaluable_answerable})", flush=True)
            print(f"  Citation Accuracy (Doc/Page): {pct_citation}% ({citation_accurate_count}/{evaluable_answerable})", flush=True)
            print(f"  Fact Groundedness           : {pct_grounded}% ({grounded_count}/{evaluable_answerable})", flush=True)
            print(f"{group_name} Unanswerable / Near-Miss Queries ({unanswerable_total} total):", flush=True)
            print(f"  Correct Refusal Rate        : {pct_not_found}% ({correct_not_found_count}/{unanswerable_total})", flush=True)
            print("="*95, flush=True)

            return {
                "group_name": group_name,
                "hit_k3": pct_hit_k3,
                "hit_k5": pct_hit_k5,
                "citation_accuracy": pct_citation,
                "groundedness": pct_grounded,
                "not_found_accuracy": pct_not_found,
                "skipped_count": skipped_count,
                "rows": results
            }

        golden_samples = get_golden_qa_dataset()
        held_out_samples = get_held_out_qa_dataset()

        print(f"\nEvaluating Golden Tuning Set ({len(golden_samples)} cases)...", flush=True)
        golden_results = _evaluate_group(golden_samples, "Golden Tuning Set (32 Cases)")

        print(f"\nEvaluating Held-Out Test Set ({len(held_out_samples)} cases)...", flush=True)
        held_out_results = _evaluate_group(held_out_samples, "Held-Out Test Set (10 Cases)")

        print("\n" + "="*95, flush=True)
        print("TUNING SET VS. HELD-OUT GENERALIZATION SET COMPARISON:", flush=True)
        print("="*95, flush=True)
        print(f"{'Metric':<32} | {'Tuning Set (32)':<18} | {'Held-Out Set (10)':<18} | {'Difference'}", flush=True)
        print("-" * 95, flush=True)
        print(f"{'Retrieval Hit Rate @ k=3':<32} | {golden_results['hit_k3']}%{' '*12} | {held_out_results['hit_k3']}%{' '*12} | {held_out_results['hit_k3'] - golden_results['hit_k3']:+.1f}%", flush=True)
        print(f"{'Retrieval Hit Rate @ k=5':<32} | {golden_results['hit_k5']}%{' '*12} | {held_out_results['hit_k5']}%{' '*12} | {held_out_results['hit_k5'] - golden_results['hit_k5']:+.1f}%", flush=True)
        print(f"{'Citation Accuracy (Doc/Page)':<32} | {golden_results['citation_accuracy']}%{' '*12} | {held_out_results['citation_accuracy']}%{' '*12} | {held_out_results['citation_accuracy'] - golden_results['citation_accuracy']:+.1f}%", flush=True)
        print(f"{'Fact Groundedness':<32} | {golden_results['groundedness']}%{' '*12} | {held_out_results['groundedness']}%{' '*12} | {held_out_results['groundedness'] - golden_results['groundedness']:+.1f}%", flush=True)
        print(f"{'Correct Not-Found Refusal Rate':<32} | {golden_results['not_found_accuracy']}%{' '*12} | {held_out_results['not_found_accuracy']}%{' '*12} | {held_out_results['not_found_accuracy'] - golden_results['not_found_accuracy']:+.1f}%", flush=True)
        print("="*95, flush=True)

        full_output = {
            "tuning_set_32": golden_results,
            "held_out_set_10": held_out_results,
            "comparison": {
                "hit_k3": {"tuning": golden_results["hit_k3"], "held_out": held_out_results["hit_k3"]},
                "hit_k5": {"tuning": golden_results["hit_k5"], "held_out": held_out_results["hit_k5"]},
                "citation_accuracy": {"tuning": golden_results["citation_accuracy"], "held_out": held_out_results["citation_accuracy"]},
                "groundedness": {"tuning": golden_results["groundedness"], "held_out": held_out_results["groundedness"]},
                "not_found_accuracy": {"tuning": golden_results["not_found_accuracy"], "held_out": held_out_results["not_found_accuracy"]}
            }
        }

        out_json = backend_dir.parent / "docs" / "rag_eval_results.json"
        out_json.write_text(json.dumps(full_output, indent=2), encoding="utf-8")
        print(f"\nSaved RAG evaluation outputs to {out_json}", flush=True)

        return full_output
    finally:
        settings.CHROMA_PERSIST_DIRECTORY = orig_chroma
        shutil.rmtree(chroma_tmp, ignore_errors=True)
        shutil.rmtree(tmp_dir, ignore_errors=True)


if __name__ == "__main__":
    run_evaluation()
