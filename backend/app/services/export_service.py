"""
Export service for Research Dossiers & Document Summaries.
Supports PDF (via ReportLab), DOCX (via python-docx), and Markdown formats.
"""
import io
from datetime import datetime
from reportlab.lib.pagesizes import letter
from reportlab.lib import colors
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, HRFlowable, ListFlowable, ListItem
)
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from docx import Document as DocxDocument
from docx.shared import Inches, Pt, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH


def export_research_to_pdf(task_data: dict) -> bytes:
    """
    Generates a publication-quality PDF report from research task data.
    """
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=letter,
        rightMargin=54,
        leftMargin=54,
        topMargin=54,
        bottomMargin=54
    )

    styles = getSampleStyleSheet()

    # Custom styles
    title_style = ParagraphStyle(
        'DocTitle',
        parent=styles['Heading1'],
        fontName='Helvetica-Bold',
        fontSize=20,
        leading=24,
        textColor=colors.HexColor('#1E293B'),
        spaceAfter=8
    )

    h2_style = ParagraphStyle(
        'SectionHeading',
        parent=styles['Heading2'],
        fontName='Helvetica-Bold',
        fontSize=13,
        leading=16,
        textColor=colors.HexColor('#2563EB'),
        spaceBefore=12,
        spaceAfter=6
    )

    body_style = ParagraphStyle(
        'Body',
        parent=styles['Normal'],
        fontName='Helvetica',
        fontSize=10,
        leading=14,
        textColor=colors.HexColor('#334155'),
        spaceAfter=6
    )

    meta_style = ParagraphStyle(
        'Meta',
        parent=styles['Normal'],
        fontName='Helvetica',
        fontSize=9,
        leading=12,
        textColor=colors.HexColor('#64748B'),
        spaceAfter=12
    )

    story = []

    # Title & Header
    result = task_data.get("result", {})
    title = result.get("title") or f"Research Dossier: {task_data.get('question', 'Analysis')}"
    story.append(Paragraph(title, title_style))

    # Metadata
    date_str = datetime.now().strftime("%B %d, %Y")
    status = task_data.get("status", "complete").upper()
    v_score = result.get("verification_score")
    v_info = f" | Citation Veracity: {v_score}%" if v_score is not None else ""
    meta_text = f"Generated on {date_str} | Status: {status}{v_info}"
    story.append(Paragraph(meta_text, meta_style))
    story.append(HRFlowable(width="100%", thickness=1.5, color=colors.HexColor("#2563EB"), spaceAfter=14))

    # Executive Summary
    exec_summary = result.get("executive_summary")
    if exec_summary:
        story.append(Paragraph("Executive Summary", h2_style))
        story.append(Paragraph(str(exec_summary).replace("\n", "<br/>"), body_style))
        story.append(Spacer(1, 8))

    # Key Findings
    key_findings = result.get("key_findings", [])
    if key_findings and isinstance(key_findings, list):
        story.append(Paragraph("Key Findings", h2_style))
        for i, finding in enumerate(key_findings, 1):
            finding_text = f"<b>{i}.</b> {finding}"
            story.append(Paragraph(finding_text, body_style))
        story.append(Spacer(1, 8))

    # Detailed Analysis
    analysis = result.get("detailed_analysis")
    if analysis:
        story.append(Paragraph("Detailed Analysis & Synthesis", h2_style))
        story.append(Paragraph(str(analysis).replace("\n", "<br/>"), body_style))
        story.append(Spacer(1, 8))

    # Cross-Source Synthesis
    synthesis = result.get("cross_source_synthesis")
    if synthesis:
        story.append(Paragraph("Cross-Source Evidence Synthesis", h2_style))
        story.append(Paragraph(str(synthesis).replace("\n", "<br/>"), body_style))
        story.append(Spacer(1, 8))

    # Recommendations
    recommendations = result.get("recommendations")
    if recommendations:
        story.append(Paragraph("Recommendations", h2_style))
        story.append(Paragraph(str(recommendations).replace("\n", "<br/>"), body_style))
        story.append(Spacer(1, 8))

    # Sources & References
    sources = result.get("sources", [])
    if sources and isinstance(sources, list):
        story.append(HRFlowable(width="100%", thickness=0.8, color=colors.HexColor("#CBD5E1"), spaceBefore=10, spaceAfter=10))
        story.append(Paragraph("References & Evidence Citations", h2_style))
        for s in sources:
            story.append(Paragraph(f"• {s}", body_style))

    doc.build(story)
    buffer.seek(0)
    return buffer.getvalue()


def export_research_to_docx(task_data: dict) -> bytes:
    """
    Generates a structured DOCX Word document from research task data.
    """
    doc = DocxDocument()

    # Style definitions
    normal_style = doc.styles['Normal']
    normal_style.font.name = 'Calibri'
    normal_style.font.size = Pt(11)
    normal_style.font.color.rgb = RGBColor(0x33, 0x41, 0x55)

    result = task_data.get("result", {})
    title = result.get("title") or f"Research Dossier: {task_data.get('question', 'Analysis')}"

    # Document Title
    h1 = doc.add_heading(level=0)
    run = h1.add_run(title)
    run.font.name = 'Calibri'
    run.font.size = Pt(22)
    run.font.bold = True
    run.font.color.rgb = RGBColor(0x1E, 0x29, 0x3B)

    # Subtitle / Metadata
    date_str = datetime.now().strftime("%B %d, %Y")
    status = task_data.get("status", "complete").upper()
    v_score = result.get("verification_score")
    v_info = f" | Citation Veracity: {v_score}%" if v_score is not None else ""
    meta_p = doc.add_paragraph()
    meta_run = meta_p.add_run(f"Generated on {date_str} | Status: {status}{v_info}")
    meta_run.font.size = Pt(9.5)
    meta_run.font.italic = True
    meta_run.font.color.rgb = RGBColor(0x64, 0x74, 0x8B)

    doc.add_paragraph().paragraph_format.space_after = Pt(10)

    # Helper function for section headings
    def add_section(heading_text: str):
        h = doc.add_heading(level=2)
        r = h.add_run(heading_text)
        r.font.name = 'Calibri'
        r.font.size = Pt(14)
        r.font.bold = True
        r.font.color.rgb = RGBColor(0x25, 0x63, 0xEB)
        h.paragraph_format.space_before = Pt(12)
        h.paragraph_format.space_after = Pt(4)

    # Executive Summary
    exec_summary = result.get("executive_summary")
    if exec_summary:
        add_section("Executive Summary")
        doc.add_paragraph(str(exec_summary))

    # Key Findings
    key_findings = result.get("key_findings", [])
    if key_findings and isinstance(key_findings, list):
        add_section("Key Findings")
        for finding in key_findings:
            doc.add_paragraph(str(finding), style='List Bullet')

    # Detailed Analysis
    analysis = result.get("detailed_analysis")
    if analysis:
        add_section("Detailed Analysis & Synthesis")
        doc.add_paragraph(str(analysis))

    # Cross-Source Synthesis
    synthesis = result.get("cross_source_synthesis")
    if synthesis:
        add_section("Cross-Source Evidence Synthesis")
        doc.add_paragraph(str(synthesis))

    # Recommendations
    recommendations = result.get("recommendations")
    if recommendations:
        add_section("Recommendations")
        doc.add_paragraph(str(recommendations))

    # References
    sources = result.get("sources", [])
    if sources and isinstance(sources, list):
        add_section("References & Evidence Citations")
        for s in sources:
            doc.add_paragraph(str(s), style='List Bullet')

    buffer = io.BytesIO()
    doc.save(buffer)
    buffer.seek(0)
    return buffer.getvalue()


def export_research_to_markdown(task_data: dict) -> str:
    """
    Generates GitHub-flavored Markdown from research task data.
    """
    result = task_data.get("result", {})
    title = result.get("title") or f"Research Dossier: {task_data.get('question', 'Analysis')}"
    date_str = datetime.now().strftime("%B %d, %Y")

    lines = [
        f"# {title}\n",
        f"**Date**: {date_str}  ",
        f"**Status**: {task_data.get('status', 'complete')}  ",
    ]

    v_score = result.get("verification_score")
    if v_score is not None:
        lines.append(f"**Citation Veracity Score**: {v_score}%  ")

    lines.append("\n---\n")

    if result.get("executive_summary"):
        lines.append("## Executive Summary\n")
        lines.append(f"{result['executive_summary']}\n")

    if result.get("key_findings"):
        lines.append("## Key Findings\n")
        for f in result["key_findings"]:
            lines.append(f"- {f}")
        lines.append("")

    if result.get("detailed_analysis"):
        lines.append("## Detailed Analysis\n")
        lines.append(f"{result['detailed_analysis']}\n")

    if result.get("cross_source_synthesis"):
        lines.append("## Cross-Source Synthesis\n")
        lines.append(f"{result['cross_source_synthesis']}\n")

    if result.get("recommendations"):
        lines.append("## Recommendations\n")
        lines.append(f"{result['recommendations']}\n")

    if result.get("sources"):
        lines.append("## References\n")
        for s in result["sources"]:
            lines.append(f"- {s}")
        lines.append("")

    return "\n".join(lines)

