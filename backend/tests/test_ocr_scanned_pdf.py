import os
import shutil
import pytest
import pypdf
from pathlib import Path
from unittest.mock import patch

from app.services.document_service import _extract_text_with_ocr_fallback

FIXTURE_PATH = Path(__file__).resolve().parent / "fixtures" / "pdfs" / "true_scanned_image.pdf"


def test_pypdf_extracts_no_text_from_true_scanned_pdf():
    """Confirms that the scanned PDF fixture contains 0 extractable text characters via pypdf."""
    assert FIXTURE_PATH.exists(), f"Fixture missing at {FIXTURE_PATH}"
    reader = pypdf.PdfReader(str(FIXTURE_PATH))
    extracted = "".join(p.extract_text() or "" for p in reader.pages)
    assert len(extracted.strip()) == 0, f"Expected 0 text from image PDF, got: {extracted}"


def test_ocr_extraction_recovers_text_from_scanned_pdf():
    """
    Tests that the OCR pipeline processes the image-only PDF and recovers expected text.
    Skips cleanly with a clear message if tesseract or pdftoppm is not in the system environment.
    """
    if not shutil.which("tesseract"):
        pytest.skip("tesseract binary not available in PATH (installed in Docker image via tesseract-ocr)")
    if not shutil.which("pdftoppm"):
        pytest.skip("pdftoppm (poppler-utils) not available in PATH (installed in Docker image via poppler-utils)")

    pages, is_ocr_used = _extract_text_with_ocr_fallback(str(FIXTURE_PATH))
    assert is_ocr_used is True, "OCR flag must be True for scanned PDF"
    assert len(pages) > 0, "Expected at least 1 extracted page"
    recovered_text = pages[0].page_content
    assert "CONFIDENTIAL" in recovered_text.upper() or "OCR" in recovered_text.upper(), (
        f"Expected text tokens not recovered: {recovered_text}"
    )


def test_graceful_fallback_when_tesseract_missing():
    """
    Verifies that if Tesseract is missing, _extract_text_with_ocr_fallback
    returns cleanly without crashing or raising unhandled exceptions.
    """
    with patch("pytesseract.image_to_string", side_effect=Exception("tesseract is not installed or not in PATH")):
        pages, is_ocr_used = _extract_text_with_ocr_fallback(str(FIXTURE_PATH))
        assert is_ocr_used is False
        assert len(pages) == 1
        assert len(pages[0].page_content.strip()) == 0
