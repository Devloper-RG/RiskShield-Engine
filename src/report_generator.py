"""Report Generator for the SBA 1919 Commercial Loan Vetting System.

Generates professional Commercial Loan Underwriting Reports in PDF, HTML, and Markdown formats.
Saves generated reports to the ``reports/`` folder.
"""

from __future__ import annotations

import datetime
import html
import re
from pathlib import Path
from typing import Any

from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.platypus import HRFlowable, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from .schemas import FormattedOutput, Profile


def _clean_markdown_for_pdf(text: str) -> str:
    """Convert basic markdown bold/italic tags to ReportLab HTML tags."""
    if not text:
        return ""
    text = html.escape(text)
    text = re.sub(r"\*\*(.*?)\*\*", r"<b>\1</b>", text)
    text = re.sub(r"\*(.*?)\*", r"<i>\1</i>", text)
    text = text.replace("\n", "<br/>")
    return text


def generate_reports(
    formatted_output: FormattedOutput,
    output_dir: str | Path = "reports",
) -> dict[str, Path]:
    """Generate PDF, HTML, and Markdown research reports for an SBA 1919 loan application case.

    Args:
        formatted_output: The final FormattedOutput schema.
        output_dir: Directory where reports should be saved (default: "reports").

    Returns:
        Dictionary mapping format keys ("pdf", "html", "md") to file Path objects.
    """
    out_path = Path(output_dir)
    out_path.mkdir(parents=True, exist_ok=True)

    timestamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    case_id = formatted_output.case_id or "CASE-SBA-UNKNOWN"
    base_name = f"loan_vetting_report_{case_id}_{timestamp}"

    pdf_file = out_path / f"{base_name}.pdf"
    html_file = out_path / f"{base_name}.html"
    md_file = out_path / f"{base_name}.md"

    profile = formatted_output.profile or Profile(case_id=case_id, summary="Completed research profile")

    # 1. Generate Markdown Report
    md_content = _build_markdown_report(formatted_output, profile)
    md_file.write_text(md_content, encoding="utf-8")

    # 2. Generate HTML Report
    html_content = _build_html_report(formatted_output, profile)
    html_file.write_text(html_content, encoding="utf-8")

    # 3. Generate PDF Report using ReportLab
    _build_pdf_report(pdf_file, formatted_output, profile)

    print(f"\n[ReportGenerator] SUCCESS: PDF Report generated -> {pdf_file}")
    print(f"[ReportGenerator] SUCCESS: HTML Report generated -> {html_file}")
    print(f"[ReportGenerator] SUCCESS: Markdown Report generated -> {md_file}\n")

    return {
        "pdf": pdf_file,
        "html": html_file,
        "md": md_file,
    }


def _build_markdown_report(formatted_output: FormattedOutput, profile: Profile) -> str:
    """Build Markdown formatted report string."""
    now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    borrower_name = profile.borrower.borrower_name if profile.borrower else "Applicant Entity"
    borrower_addr = profile.borrower.address if profile.borrower else "N/A"
    loan_amt = f"${profile.borrower.loan_amount:,.2f}" if profile.borrower and profile.borrower.loan_amount else "N/A"

    md = [
        f"# SBA FORM 1919 COMMERCIAL LOAN VETTING REPORT",
        f"**Case ID:** {profile.case_id}  ",
        f"**Generated:** {now_str}  ",
        f"**Confidence Score:** {formatted_output.confidence * 100:.1f}%  ",
        f"**Applicant Borrower Name:** {borrower_name}  ",
        f"**Business Address:** {borrower_addr}  ",
        f"**Requested Loan Amount:** {loan_amt}  ",
        "\n---",
        "\n## EXECUTIVE CREDIT RISK & VETTING SUMMARY",
        profile.summary or "No summary available.",
        "\n---",
        "\n## APPLICANT PRINCIPALS & OWNERS (20%+ EQUITY)",
    ]

    for ent in profile.entities:
        md.append(f"- **Name:** {ent.name} | **Title:** {ent.title} | **Ownership:** {ent.ownership_pct}% | **SSN/FEIN:** {ent.tax_id or 'N/A'}")
        md.append(f"  **Address:** {ent.address or 'N/A'}")

    md.extend([
        "\n---",
        "\n## KEY CREDIT & LEGAL RISK FACTORS",
    ])
    for rf in profile.risk_factors:
        md.append(f"- ⚠️ {rf}")

    md.extend([
        "\n---",
        "\n## AUDIT & STATUS METADATA",
        f"- **Status:** Complete",
        f"- **Metadata Notes:** {formatted_output.metadata_notes}",
    ])

    return "\n".join(md)


def _build_html_report(formatted_output: FormattedOutput, profile: Profile) -> str:
    """Build responsive, styled HTML report."""
    now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    borrower_name = profile.borrower.borrower_name if profile.borrower else "Applicant Entity"
    borrower_addr = profile.borrower.address if profile.borrower else "N/A"
    loan_amt = f"${profile.borrower.loan_amount:,.2f}" if profile.borrower and profile.borrower.loan_amount else "N/A"

    summary_html = html.escape(profile.summary).replace("\n", "<br/>")

    entities_rows = ""
    for ent in profile.entities:
        entities_rows += f"""
        <tr>
            <td><strong>{html.escape(ent.name or '')}</strong></td>
            <td><span class="badge badge-info">{html.escape(ent.title or 'Owner')}</span></td>
            <td>{ent.ownership_pct}%</td>
            <td>{html.escape(ent.tax_id or 'N/A')}</td>
            <td>{html.escape(ent.address or 'N/A')}</td>
        </tr>
        """

    risk_items = "".join([f"<li>⚠️ {html.escape(rf)}</li>" for rf in profile.risk_factors])

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <title>SBA Commercial Loan Vetting Report - {profile.case_id}</title>
    <style>
        body {{ font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif; background-color: #f4f7f6; color: #333; margin: 0; padding: 40px; }}
        .container {{ max-width: 900px; margin: auto; background: #fff; padding: 40px; border-radius: 10px; box-shadow: 0 4px 15px rgba(0,0,0,0.08); }}
        .header {{ border-bottom: 3px solid #1a5276; padding-bottom: 20px; margin-bottom: 30px; display: flex; justify-content: space-between; align-items: center; }}
        .header h1 {{ margin: 0; color: #1a5276; font-size: 24px; }}
        .badge {{ padding: 5px 12px; border-radius: 15px; font-size: 13px; font-weight: bold; color: #fff; display: inline-block; }}
        .badge-success {{ background-color: #27ae60; }}
        .badge-info {{ background-color: #2980b9; }}
        .badge-danger {{ background-color: #c0392b; }}
        .meta-grid {{ display: grid; grid-template-columns: 1fr 1fr; gap: 15px; background: #ebf5fb; padding: 20px; border-radius: 8px; margin-bottom: 30px; }}
        .meta-item {{ font-size: 14px; }}
        .meta-item label {{ font-weight: bold; color: #2c3e50; }}
        h2 {{ color: #2c3e50; border-bottom: 1px solid #d5dbdb; padding-bottom: 8px; margin-top: 30px; font-size: 18px; }}
        .summary-box {{ background: #fafafa; border-left: 4px solid #1a5276; padding: 20px; border-radius: 4px; line-height: 1.6; font-size: 14px; }}
        table {{ width: 100%; border-collapse: collapse; margin-top: 15px; }}
        th, td {{ padding: 12px; border: 1px solid #e5e7e9; text-align: left; font-size: 13px; }}
        th {{ background-color: #f2f4f4; color: #2c3e50; }}
        ul.risk-list {{ list-style-type: none; padding-left: 0; }}
        ul.risk-list li {{ background: #fdf2e9; border-left: 4px solid #e67e22; padding: 10px 15px; margin-bottom: 8px; border-radius: 4px; font-size: 14px; }}
        .footer {{ margin-top: 40px; font-size: 12px; color: #7f8c8d; text-align: center; border-top: 1px solid #eee; padding-top: 15px; }}
    </style>
</head>
<body>
    <div class="container">
        <div class="header">
            <div>
                <h1>SBA Form 1919 Commercial Loan Vetting Report</h1>
                <div style="font-size: 13px; color: #7f8c8d; margin-top: 5px;">Case ID: <strong>{profile.case_id}</strong></div>
            </div>
            <div>
                <span class="badge badge-success">Confidence: {formatted_output.confidence * 100:.0f}%</span>
            </div>
        </div>

        <div class="meta-grid">
            <div class="meta-item"><label>Borrower Entity:</label> {html.escape(borrower_name)}</div>
            <div class="meta-item"><label>Generated Date:</label> {now_str}</div>
            <div class="meta-item"><label>Requested Loan Amount:</label> {loan_amt}</div>
            <div class="meta-item"><label>Business Address:</label> {html.escape(borrower_addr)}</div>
        </div>

        <h2>Executive Credit Risk & Vetting Summary</h2>
        <div class="summary-box">
            {summary_html}
        </div>

        <h2>Applicant Principals & Owners (20%+ Equity)</h2>
        <table>
            <thead>
                <tr>
                    <th>Principal Name</th>
                    <th>Title</th>
                    <th>Ownership %</th>
                    <th>SSN / FEIN</th>
                    <th>Address</th>
                </tr>
            </thead>
            <tbody>
                {entities_rows}
            </tbody>
        </table>

        <h2>Key Credit & Legal Risk Factors</h2>
        <ul class="risk-list">
            {risk_items}
        </ul>

        <div class="footer">
            Generated automatically by SBA Form 1919 Commercial Loan Vetting System &bull; Persisted Trace File
        </div>
    </div>
</body>
</html>
"""


def _build_pdf_report(pdf_path: Path, formatted_output: FormattedOutput, profile: Profile) -> None:
    """Build printable PDF report using ReportLab platypus document engine."""
    doc = SimpleDocTemplate(
        str(pdf_path),
        pagesize=letter,
        leftMargin=36,
        rightMargin=36,
        topMargin=36,
        bottomMargin=36,
    )

    styles = getSampleStyleSheet()
    
    title_style = ParagraphStyle(
        "ReportTitle",
        parent=styles["Heading1"],
        fontName="Helvetica-Bold",
        fontSize=18,
        leading=22,
        textColor=colors.HexColor("#1A5276"),
        spaceAfter=6,
    )

    subtitle_style = ParagraphStyle(
        "ReportSubtitle",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=10,
        leading=13,
        textColor=colors.HexColor("#5D6D7E"),
        spaceAfter=12,
    )

    heading2_style = ParagraphStyle(
        "Heading2Custom",
        parent=styles["Heading2"],
        fontName="Helvetica-Bold",
        fontSize=12,
        leading=15,
        textColor=colors.HexColor("#2C3E50"),
        spaceBefore=14,
        spaceAfter=6,
    )

    body_style = ParagraphStyle(
        "BodyCustom",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=9,
        leading=13,
        textColor=colors.HexColor("#2C3E50"),
        spaceAfter=6,
    )

    borrower_name = profile.borrower.borrower_name if profile.borrower else "Applicant Entity"
    borrower_addr = profile.borrower.address if profile.borrower else "N/A"
    loan_amt = f"${profile.borrower.loan_amount:,.2f}" if profile.borrower and profile.borrower.loan_amount else "N/A"

    story = []

    # Title Banner
    story.append(Paragraph("SBA Form 1919 Commercial Loan Vetting Report", title_style))
    story.append(
        Paragraph(
            f"Case ID: <b>{profile.case_id}</b> | Generated: {datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')} | Vetting Confidence: <b>{formatted_output.confidence * 100:.0f}%</b>",
            subtitle_style,
        )
    )
    story.append(HRFlowable(width="100%", thickness=2, color=colors.HexColor("#1A5276"), spaceAfter=12))

    # Metadata Table
    meta_data = [
        [
            Paragraph("<b>Borrower Business:</b>", body_style),
            Paragraph(_clean_markdown_for_pdf(borrower_name), body_style),
            Paragraph("<b>Requested Loan:</b>", body_style),
            Paragraph(loan_amt, body_style),
        ],
        [
            Paragraph("<b>Address:</b>", body_style),
            Paragraph(_clean_markdown_for_pdf(borrower_addr), body_style),
            Paragraph("<b>Pipeline Status:</b>", body_style),
            Paragraph("COMPLETE", body_style),
        ],
    ]
    meta_table = Table(meta_data, colWidths=[110, 190, 90, 150])
    meta_table.setStyle(
        TableStyle([
            ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#EBF5FB")),
            ("PADDING", (0, 0), (-1, -1), 6),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("BOX", (0, 0), (-1, -1), 1, colors.HexColor("#AED6F1")),
            ("INNERGRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#D4E6F1")),
        ])
    )
    story.append(meta_table)
    story.append(Spacer(1, 10))

    # Executive Summary Section
    story.append(Paragraph("Executive Credit Risk & Vetting Summary", heading2_style))
    summary_text = _clean_markdown_for_pdf(profile.summary or "No summary available.")
    story.append(Paragraph(summary_text, body_style))
    story.append(Spacer(1, 10))

    # Entities Table Section
    story.append(Paragraph("Applicant Principals & Owners (20%+ Equity)", heading2_style))
    entity_table_data = [
        [
            Paragraph("<b>Principal Name</b>", body_style),
            Paragraph("<b>Title</b>", body_style),
            Paragraph("<b>Ownership</b>", body_style),
            Paragraph("<b>SSN / FEIN</b>", body_style),
            Paragraph("<b>Address</b>", body_style),
        ]
    ]

    for ent in profile.entities:
        entity_table_data.append([
            Paragraph(_clean_markdown_for_pdf(ent.name or "N/A"), body_style),
            Paragraph(_clean_markdown_for_pdf(ent.title or "Owner"), body_style),
            Paragraph(f"{ent.ownership_pct}%", body_style),
            Paragraph(_clean_markdown_for_pdf(ent.tax_id or "N/A"), body_style),
            Paragraph(_clean_markdown_for_pdf(ent.address or "N/A"), body_style),
        ])

    ent_table = Table(entity_table_data, colWidths=[130, 80, 60, 90, 180])
    ent_table.setStyle(
        TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#F2F4F4")),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.HexColor("#2C3E50")),
            ("PADDING", (0, 0), (-1, -1), 6),
            ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#E5E7E9")),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ])
    )
    story.append(ent_table)
    story.append(Spacer(1, 10))

    # Risk Factors Section
    story.append(Paragraph("Key Credit & Legal Risk Factors", heading2_style))
    for rf in profile.risk_factors:
        story.append(Paragraph(f"• <b>[RISK]</b> {_clean_markdown_for_pdf(rf)}", body_style))

    story.append(Spacer(1, 15))
    story.append(HRFlowable(width="100%", thickness=0.5, color=colors.HexColor("#BDC3C7"), spaceAfter=8))
    story.append(
        Paragraph(
            f"<font size=8 color='#7F8C8D'>Generated by SBA 1919 Commercial Loan Vetting System &bull; File: {pdf_path.name}</font>",
            subtitle_style,
        )
    )

    doc.build(story)
