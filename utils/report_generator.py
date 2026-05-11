"""
utils/report_generator.py — Generates a professional PDF shortlist report using ReportLab.
"""

from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import cm
from reportlab.lib import colors
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, HRFlowable, PageBreak
)
from reportlab.lib.enums import TA_CENTER, TA_LEFT
from datetime import datetime
from models import CandidateScorecard, JobRequirements

# ── Color palette ────────────────────────────────────────────────────────────
BRAND_DARK   = colors.HexColor("#1a1a2e")
BRAND_MID    = colors.HexColor("#16213e")
BRAND_ACCENT = colors.HexColor("#0f3460")
BRAND_BLUE   = colors.HexColor("#533AB7")
GREEN        = colors.HexColor("#1D9E75")
AMBER        = colors.HexColor("#BA7517")
RED          = colors.HexColor("#A32D2D")
LIGHT_BG     = colors.HexColor("#f8f8fc")
BORDER       = colors.HexColor("#e0dff5")

REC_COLORS = {
    "hire":    (GREEN, colors.HexColor("#EAF3DE")),
    "maybe":   (AMBER, colors.HexColor("#FAEEDA")),
    "no-hire": (RED,   colors.HexColor("#FCEBEB")),
}


def _medal(rank: int) -> str:
    return {1: "🥇", 2: "🥈", 3: "🥉"}.get(rank, f"#{rank}")


def _score_bar(score: float, max_score: float = 10.0, width: int = 20) -> str:
    """ASCII progress bar for score visualization."""
    filled = int((score / max_score) * width)
    return "█" * filled + "░" * (width - filled)


def generate_report(
    scorecards: list[CandidateScorecard],
    jd: JobRequirements,
    output_path: str,
) -> str:
    """
    Generate a PDF shortlist report.

    Args:
        scorecards: List of scored candidates, already sorted by score descending.
        jd: Parsed job requirements (for context in report header).
        output_path: Where to save the PDF.

    Returns:
        Path to the generated PDF.
    """
    doc = SimpleDocTemplate(
        output_path,
        pagesize=A4,
        rightMargin=2*cm, leftMargin=2*cm,
        topMargin=2*cm, bottomMargin=2*cm,
    )

    styles = getSampleStyleSheet()
    story = []

    # ── Title block ────────────────────────────────────────────────────────
    title_style = ParagraphStyle(
        "Title", parent=styles["Normal"],
        fontSize=24, fontName="Helvetica-Bold",
        textColor=BRAND_DARK, spaceAfter=4, alignment=TA_CENTER
    )
    sub_style = ParagraphStyle(
        "Sub", parent=styles["Normal"],
        fontSize=12, textColor=colors.HexColor("#555566"),
        alignment=TA_CENTER, spaceAfter=2
    )
    meta_style = ParagraphStyle(
        "Meta", parent=styles["Normal"],
        fontSize=9, textColor=colors.HexColor("#888899"),
        alignment=TA_CENTER, spaceAfter=16
    )

    story.append(Spacer(1, 0.5*cm))
    story.append(Paragraph("AI Resume Shortlist Report", title_style))
    story.append(Paragraph(f"Role: {jd.title}", sub_style))
    story.append(Paragraph(
        f"Generated: {datetime.now().strftime('%d %B %Y, %H:%M')}  |  "
        f"Candidates evaluated: {len(scorecards)}  |  "
        f"Domain: {jd.domain}",
        meta_style
    ))
    story.append(HRFlowable(width="100%", thickness=1, color=BORDER, spaceAfter=16))

    # ── Summary table ──────────────────────────────────────────────────────
    section_style = ParagraphStyle(
        "Section", parent=styles["Normal"],
        fontSize=14, fontName="Helvetica-Bold",
        textColor=BRAND_ACCENT, spaceBefore=12, spaceAfter=8
    )
    story.append(Paragraph("Shortlist Summary", section_style))

    table_data = [["Rank", "Candidate", "Score / 10", "Recommendation", "Override"]]
    for i, sc in enumerate(scorecards, 1):
        rec_color, _ = REC_COLORS.get(sc.recommendation, (colors.black, colors.white))
        override_note = "Yes" if sc.override_applied else "—"
        table_data.append([
            _medal(i),
            sc.candidate_name,
            f"{sc.weighted_total:.2f}",
            sc.recommendation.upper(),
            override_note,
        ])

    summary_table = Table(
        table_data,
        colWidths=[1.5*cm, 6*cm, 2.5*cm, 4*cm, 2.5*cm]
    )
    summary_table.setStyle(TableStyle([
        ("BACKGROUND",   (0, 0), (-1, 0), BRAND_ACCENT),
        ("TEXTCOLOR",    (0, 0), (-1, 0), colors.white),
        ("FONTNAME",     (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE",     (0, 0), (-1, 0), 10),
        ("ALIGN",        (0, 0), (-1, -1), "CENTER"),
        ("VALIGN",       (0, 0), (-1, -1), "MIDDLE"),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [LIGHT_BG, colors.white]),
        ("GRID",         (0, 0), (-1, -1), 0.5, BORDER),
        ("FONTSIZE",     (0, 1), (-1, -1), 9),
        ("BOTTOMPADDING",(0, 0), (-1, -1), 8),
        ("TOPPADDING",   (0, 0), (-1, -1), 8),
    ]))
    story.append(summary_table)
    story.append(Spacer(1, 0.5*cm))

    # ── Individual scorecards ──────────────────────────────────────────────
    story.append(Paragraph("Detailed Scorecards", section_style))

    card_style = ParagraphStyle(
        "Card", parent=styles["Normal"],
        fontSize=9, leading=14, textColor=BRAND_DARK
    )
    dim_label_style = ParagraphStyle(
        "DimLabel", parent=styles["Normal"],
        fontSize=9, fontName="Helvetica-Bold", textColor=BRAND_DARK
    )
    just_style = ParagraphStyle(
        "Just", parent=styles["Normal"],
        fontSize=8, textColor=colors.HexColor("#555566"), leading=12
    )

    for i, sc in enumerate(scorecards, 1):
        rec_color, rec_bg = REC_COLORS.get(sc.recommendation, (colors.black, colors.white))

        # Candidate header
        header_data = [[
            Paragraph(f"{_medal(i)}  {sc.candidate_name}", ParagraphStyle(
                "CH", parent=styles["Normal"], fontSize=13,
                fontName="Helvetica-Bold", textColor=BRAND_DARK
            )),
            Paragraph(
                f"<b>{sc.weighted_total:.2f}</b> / 10",
                ParagraphStyle("Score", parent=styles["Normal"], fontSize=13,
                               fontName="Helvetica-Bold", textColor=rec_color,
                               alignment=TA_CENTER)
            ),
            Paragraph(sc.recommendation.upper(), ParagraphStyle(
                "Rec", parent=styles["Normal"], fontSize=11,
                fontName="Helvetica-Bold", textColor=rec_color,
                alignment=TA_CENTER
            )),
        ]]
        header_table = Table(header_data, colWidths=[9*cm, 3.5*cm, 4*cm])
        header_table.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, -1), rec_bg),
            ("BOX", (0, 0), (-1, -1), 1, rec_color),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("LEFTPADDING", (0, 0), (-1, -1), 10),
            ("RIGHTPADDING", (0, 0), (-1, -1), 10),
            ("TOPPADDING", (0, 0), (-1, -1), 8),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
            ("ROUNDEDCORNERS", [5]),
        ]))
        story.append(header_table)
        story.append(Spacer(1, 0.2*cm))

        # Dimension scores
        dim_data = [["Dimension", "Weight", "Score", "Visual", "Justification"]]
        for ds in sc.scores:
            bar = _score_bar(ds.score)
            dim_data.append([
                ds.dimension,
                f"{int(ds.weight * 100)}%",
                f"{ds.score:.0f}/10",
                Paragraph(f'<font face="Courier" size="7">{bar}</font>', card_style),
                Paragraph(ds.justification, just_style),
            ])

        dim_table = Table(dim_data, colWidths=[3.5*cm, 1.5*cm, 1.5*cm, 3.5*cm, 6.5*cm])
        dim_table.setStyle(TableStyle([
            ("BACKGROUND",   (0, 0), (-1, 0), BRAND_MID),
            ("TEXTCOLOR",    (0, 0), (-1, 0), colors.white),
            ("FONTNAME",     (0, 0), (-1, 0), "Helvetica-Bold"),
            ("FONTSIZE",     (0, 0), (-1, 0), 8),
            ("ALIGN",        (1, 0), (2, -1), "CENTER"),
            ("ROWBACKGROUNDS",(0, 1), (-1, -1), [LIGHT_BG, colors.white]),
            ("GRID",         (0, 0), (-1, -1), 0.5, BORDER),
            ("FONTSIZE",     (0, 1), (-1, -1), 8),
            ("VALIGN",       (0, 0), (-1, -1), "MIDDLE"),
            ("BOTTOMPADDING",(0, 0), (-1, -1), 6),
            ("TOPPADDING",   (0, 0), (-1, -1), 6),
        ]))
        story.append(dim_table)
        story.append(Spacer(1, 0.15*cm))

        # Overall summary
        story.append(Paragraph(
            f"<b>Assessment:</b> {sc.overall_summary}",
            ParagraphStyle("Summ", parent=styles["Normal"], fontSize=8,
                           textColor=colors.HexColor("#444455"), leading=12,
                           leftIndent=5, spaceAfter=4)
        ))

        # Override note
        if sc.override_applied:
            story.append(Paragraph(
                f"⚠ HR Override applied by {sc.override_by}: {sc.override_reason}",
                ParagraphStyle("Override", parent=styles["Normal"], fontSize=8,
                               textColor=AMBER, leftIndent=5)
            ))

        story.append(Spacer(1, 0.4*cm))
        story.append(HRFlowable(width="100%", thickness=0.5, color=BORDER))
        story.append(Spacer(1, 0.3*cm))

    # ── Footer ─────────────────────────────────────────────────────────────
    story.append(Spacer(1, 0.5*cm))
    story.append(Paragraph(
        "This report was generated by an AI agent. All scores and recommendations "
        "are for HR review purposes only. Final hiring decisions must be made by a "
        "qualified human HR professional.",
        ParagraphStyle("Footer", parent=styles["Normal"], fontSize=7,
                       textColor=colors.HexColor("#aaaaaa"), alignment=TA_CENTER)
    ))

    doc.build(story)
    return output_path
