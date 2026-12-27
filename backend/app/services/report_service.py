import io
from datetime import datetime, timezone
from typing import List, Optional
from xml.sax.saxutils import escape

from app.schemas.analysis import AnalysisResult, CodeIssue
from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import (
    HRFlowable,
    Paragraph,
    Preformatted,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)


def _format_issue_md(issue: CodeIssue) -> str:
    loc = f"Line {issue.line_number}" if issue.line_number else "General"
    parts = [
        f"#### [{issue.severity}] {issue.title}",
        f"- **ID:** `{issue.id}` | **Location:** {loc} | **Verification:** {issue.verification} | **Confidence:** {issue.confidence}",
        f"- **Description:** {issue.description}",
        f"- **Impact:** {issue.impact}",
        f"- **Recommendation:** {issue.recommendation}",
    ]
    if issue.reference_url:
        parts.append(f"- **Reference:** {issue.reference_url}")
    if issue.code_example:
        parts.append(f"\n```\n{issue.code_example}\n```")
    return "\n".join(parts)


def generate_markdown_report(
    result: AnalysisResult,
    filename: str = "untitled",
    analysis_mode: str = "complete",
    repository_url: Optional[str] = None,
    created_at: Optional[str] = None,
) -> str:
    date_str = created_at or datetime.now(timezone.utc).isoformat()
    lines: List[str] = [
        "# CodeGuardian AI — Code Analysis Report",
        "",
        "## 1. Project Information",
        f"- **File / Target:** `{filename}`",
        f"- **Programming Language:** {result.language}",
        f"- **Analysis Mode:** {analysis_mode}",
        f"- **Analysis Date:** {date_str}",
        f"- **AI Engine:** {result.ai_provider + ' (' + (result.ai_model or '') + ')' if result.ai_status == 'completed' and result.ai_provider else 'Not used (' + result.ai_status + ')'}",
    ]
    if repository_url:
        lines.append(f"- **Repository:** {repository_url}")

    lines.extend(
        [
            "",
            "## 2. Executive Summary",
            f"- **Quality Score:** **{result.quality_score} / 100**",
            f"- **Risk Level:** **{result.risk_level}**",
            f"- **Total Findings:** {result.total_issues}",
            "",
            result.summary,
            "",
            "> **Note:** " + result.disclaimer,
            "",
            "## 3. Static Analyzers Executed",
        ]
    )
    if result.static_analyzers:
        for st in result.static_analyzers:
            lines.append(f"- **{st.name}** (`{st.status}`): {st.message}")
    else:
        lines.append("- None executed.")

    sections = [
        ("4. Syntax Errors", result.syntax_errors),
        ("5. Bugs Found", result.bugs),
        ("6. Security Findings", result.security_issues),
        ("7. Performance Findings", result.performance_issues),
        ("8. Code Quality Issues", result.quality_issues),
        ("9. Improvement Suggestions", result.suggestions),
    ]
    for heading, items in sections:
        lines.extend(["", f"## {heading} ({len(items)})"])
        if not items:
            lines.append("No findings reported in this category.")
        else:
            for item in items:
                lines.extend(["", _format_issue_md(item)])

    if result.corrected_code:
        lines.extend(["", "## 9. Recommended Corrected Code"])
        if result.change_summary:
            lines.append("")
            for bullet in result.change_summary:
                lines.append(f"- {bullet}")
        lang_tag = result.language.lower().replace("c++", "cpp")
        lines.extend(["", f"```{lang_tag}", result.corrected_code, "```"])

    return "\n".join(lines) + "\n"


def generate_pdf_report(
    result: AnalysisResult,
    filename: str = "untitled",
    analysis_mode: str = "complete",
    repository_url: Optional[str] = None,
    created_at: Optional[str] = None,
) -> bytes:
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(
        buffer,
        pagesize=letter,
        rightMargin=0.6 * inch,
        leftMargin=0.6 * inch,
        topMargin=0.6 * inch,
        bottomMargin=0.6 * inch,
        title="CodeGuardian AI Analysis Report",
    )

    styles = getSampleStyleSheet()
    navy = colors.HexColor("#0B1120")
    accent = colors.HexColor("#0EA5E9")
    slate = colors.HexColor("#334155")
    light_bg = colors.HexColor("#F1F5F9")

    title_style = ParagraphStyle("CGTitle", parent=styles["Title"], textColor=navy, fontSize=20, spaceAfter=6)
    h2_style = ParagraphStyle("CGH2", parent=styles["Heading2"], textColor=navy, fontSize=13, spaceBefore=14, spaceAfter=6)
    body_style = ParagraphStyle("CGBody", parent=styles["BodyText"], textColor=slate, fontSize=9.5, leading=13)
    code_style = ParagraphStyle("CGCode", parent=styles["Code"], fontSize=7.5, leading=9.5, backColor=light_bg, borderPadding=6)

    story = [
        Paragraph("CodeGuardian AI — Code Analysis Report", title_style),
        HRFlowable(width="100%", thickness=2, color=accent, spaceAfter=10),
    ]

    date_str = created_at or datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    meta_rows = [
        ["Target / Filename", filename, "Quality Score", f"{result.quality_score} / 100"],
        ["Language", result.language, "Risk Level", result.risk_level],
        ["Analysis Mode", analysis_mode.title(), "Total Issues", str(result.total_issues)],
        ["Date", date_str, "AI Status", result.ai_model if result.ai_status == "completed" and result.ai_model else result.ai_status],
    ]
    if repository_url:
        meta_rows.append(["Repository", repository_url, "", ""])

    meta_table = Table(meta_rows, colWidths=[1.35 * inch, 2.35 * inch, 1.2 * inch, 2.3 * inch])
    meta_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (0, -1), light_bg),
                ("BACKGROUND", (2, 0), (2, -1), light_bg),
                ("TEXTCOLOR", (0, 0), (-1, -1), navy),
                ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                ("FONTNAME", (2, 0), (2, -1), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 8.5),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#CBD5E1")),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("PADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )
    story.extend([meta_table, Spacer(1, 10)])

    story.append(Paragraph("Executive Summary", h2_style))
    story.append(Paragraph(escape(result.summary), body_style))
    story.append(Spacer(1, 6))
    story.append(Paragraph(f"<i>{escape(result.disclaimer)}</i>", body_style))

    categories = [
        ("Syntax Errors", result.syntax_errors),
        ("Bugs Detected", result.bugs),
        ("Security Findings", result.security_issues),
        ("Performance Findings", result.performance_issues),
        ("Code Quality Issues", result.quality_issues),
        ("Suggestions", result.suggestions),
    ]

    for heading, items in categories:
        story.append(Paragraph(f"{heading} ({len(items)})", h2_style))
        if not items:
            story.append(Paragraph("No issues reported in this category.", body_style))
            continue

        for item in items:
            loc = f"Line {item.line_number}" if item.line_number else "General"
            header = f"<b>[{escape(item.severity)}] {escape(item.title)}</b> ({escape(loc)} &bull; {escape(item.verification)})"
            story.append(Paragraph(header, body_style))
            story.append(Paragraph(f"Description: {escape(item.description)}", body_style))
            story.append(Paragraph(f"Recommendation: {escape(item.recommendation)}", body_style))
            if item.code_example:
                story.append(Preformatted(item.code_example[:1200], code_style))
            story.append(Spacer(1, 5))

    if result.corrected_code:
        story.append(Paragraph("Recommended Corrected Code", h2_style))
        if result.change_summary:
            for change in result.change_summary[:10]:
                story.append(Paragraph(f"&bull; {escape(change)}", body_style))
            story.append(Spacer(1, 4))
        story.append(Preformatted(result.corrected_code[:5000], code_style))

    doc.build(story)
    return buffer.getvalue()
