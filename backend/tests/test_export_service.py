"""
Unit tests for the Research Report Export Service (PDF, DOCX, Markdown).
"""
import io
import pytest
from app.services.export_service import (
    export_research_to_pdf,
    export_research_to_docx,
    export_research_to_markdown,
)


@pytest.fixture
def sample_task_data():
    return {
        "id": "660000000000000000000001",
        "question": "Artificial Intelligence in Oncology Diagnosis",
        "status": "complete",
        "result": {
            "title": "Oncology AI Research Dossier",
            "executive_summary": "Vision transformers show high diagnostic accuracy for oncology biopsy analysis.",
            "key_findings": [
                "96.4% accuracy achieved on biopsy image analysis.",
                "Reduction in false positive rate by 42%.",
                "Automated clinical decision support enhances pathology workflows."
            ],
            "detailed_analysis": "Deep neural architectures trained on multiresolution histopathology slides demonstrate statistically significant improvements.",
            "cross_source_synthesis": "Both internal clinical trials and external studies converge on transformer superiority.",
            "recommendations": "Deploy within controlled pathology department pilots with clinician-in-the-loop validation.",
            "verification_score": 94.5,
            "sources": [
                "Document: Oncology_Study_2025.pdf (Page 4)",
                "Document: Pathology_Review.pdf (Page 12)"
            ]
        }
    }


def test_export_pdf_generates_valid_pdf_bytes(sample_task_data):
    pdf_bytes = export_research_to_pdf(sample_task_data)
    assert isinstance(pdf_bytes, bytes)
    assert len(pdf_bytes) > 500
    assert pdf_bytes.startswith(b"%PDF-")


def test_export_docx_generates_valid_docx_bytes(sample_task_data):
    docx_bytes = export_research_to_docx(sample_task_data)
    assert isinstance(docx_bytes, bytes)
    assert len(docx_bytes) > 500
    # DOCX is a ZIP container, starts with PK\x03\x04
    assert docx_bytes.startswith(b"PK\x03\x04")


def test_export_markdown_generates_formatted_markdown(sample_task_data):
    md_text = export_research_to_markdown(sample_task_data)
    assert isinstance(md_text, str)
    assert "# Oncology AI Research Dossier" in md_text
    assert "## Executive Summary" in md_text
    assert "96.4% accuracy" in md_text
    assert "## Key Findings" in md_text
    assert "94.5%" in md_text
    assert "Oncology_Study_2025.pdf" in md_text


def test_export_handles_empty_fields_gracefully():
    empty_task = {"question": "Minimal query", "status": "complete", "result": {}}
    pdf_bytes = export_research_to_pdf(empty_task)
    assert pdf_bytes.startswith(b"%PDF-")

    docx_bytes = export_research_to_docx(empty_task)
    assert docx_bytes.startswith(b"PK\x03\x04")

    md_text = export_research_to_markdown(empty_task)
    assert "Minimal query" in md_text

