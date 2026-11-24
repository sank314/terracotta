"""
PDF report for a search: analysis with numbered citations, then every
matched entry with its verification status and source link.
"""

import io
from datetime import date
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import inch
from reportlab.platypus import (
    HRFlowable, KeepTogether, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle,
)

BRAND = "#1F5BD8"
TERRACOTTA = colors.HexColor(BRAND)
INK = colors.HexColor("#0E1B2E")
MUTED = colors.HexColor("#5A6A80")
LINE = colors.HexColor("#E2E9F3")
AMBER = colors.HexColor("#9A6A12")
GREEN = colors.HexColor("#2F6B45")

S = {
    "brand": ParagraphStyle("brand", fontName="Helvetica-Bold", fontSize=10, textColor=TERRACOTTA, leading=12),
    "title": ParagraphStyle("title", fontName="Times-Bold", fontSize=22, textColor=INK, leading=26, spaceAfter=4),
    "meta": ParagraphStyle("meta", fontName="Helvetica", fontSize=9, textColor=MUTED, leading=12),
    "h2": ParagraphStyle("h2", fontName="Times-Bold", fontSize=14, textColor=INK, leading=18, spaceBefore=14, spaceAfter=6),
    "body": ParagraphStyle("body", fontName="Helvetica", fontSize=9.5, textColor=INK, leading=13.5, alignment=TA_LEFT),
    "bullet": ParagraphStyle("bullet", fontName="Helvetica", fontSize=9.5, textColor=INK, leading=13.5, leftIndent=12, bulletIndent=0, spaceAfter=3),
    "entry_title": ParagraphStyle("et", fontName="Helvetica-Bold", fontSize=11, textColor=INK, leading=14),
    "label": ParagraphStyle("label", fontName="Helvetica-Bold", fontSize=7.5, textColor=MUTED, leading=10),
    "small": ParagraphStyle("small", fontName="Helvetica", fontSize=8, textColor=MUTED, leading=11),
}


def _p(text, style="body"):
    return Paragraph(escape(text or "—"), S[style])


def _link(url):
    if not url:
        return _p("No source listed", "small")
    u = escape(url)
    return Paragraph(f'<link href="{u}" color="{BRAND}">{u}</link>', S["small"])


def _verification(entry):
    facts = ""
    if entry.get("is_facts_checked"):
        facts = (f'<font color="#2F6B45"><b>FACTS CHECKED</b></font> against source on '
                 f'{escape(entry.get("facts_checked_date") or "undated")} · ')
    if entry["is_verified"]:
        who = entry["checked_by"] or "unknown"
        when = entry["checked_date"] or "undated"
        return facts + f'<font color="#2F6B45"><b>EXPERT VERIFIED</b></font> by {escape(who)} on {escape(when)}'
    return facts + '<font color="#9A6A12"><b>NOT EXPERT-REVIEWED</b></font> — mechanism and category not yet checked by an expert'


def build_pdf(query, results, analysis):
    buf = io.BytesIO()
    doc = SimpleDocTemplate(
        buf, pagesize=letter,
        leftMargin=0.8 * inch, rightMargin=0.8 * inch, topMargin=0.7 * inch, bottomMargin=0.7 * inch,
        title=f"Terracotta report: {query}", author="Terracotta",
    )
    story = [
        Paragraph("TERRACOTTA", S["brand"]),
        Spacer(1, 6),
        Paragraph(f"Failed programs: {escape(query)}", S["title"]),
        Paragraph(
            f"Generated {date.today().isoformat()} · {len(results)} matching "
            f"entr{'y' if len(results) == 1 else 'ies'} · helloterra.app", S["meta"]),
        Spacer(1, 8),
        HRFlowable(width="100%", color=LINE, thickness=1),
    ]

    if not results:
        story += [Spacer(1, 12), _p("No entries in the dataset match this search.")]
    else:
        story.append(Paragraph("Analysis", S["h2"]))
        for s in analysis:
            refs = "".join(
                f' <link href="{escape(results[i]["source_url"])}" color="{BRAND}">[{i + 1}]</link>'
                if results[i]["source_url"] else f" [{i + 1}]"
                for i in s["refs"][:8]
            )
            more = f" (+{len(s['refs']) - 8} more)" if len(s["refs"]) > 8 else ""
            story.append(Paragraph(escape(s["text"]) + refs + more, S["bullet"], bulletText="•"))
        story.append(Paragraph(
            "Every statement above is built from the entries below. Each bracketed number links to that "
            "entry's source and matches the entry's number.",
            S["small"]))

        story.append(Paragraph("Entries", S["h2"]))
        for i, e in enumerate(results):
            fields = [
                ("TARGET", e["target"]), ("INDICATION", e["indication"]),
                ("YEAR", e["year"]), ("PRECLINICAL MODEL", e["preclinical_model_used"]),
            ]
            grid = Table(
                [[_p(k, "label") for k, _ in fields], [_p(v) for _, v in fields]],
                colWidths=[1.4 * inch, 1.6 * inch, 0.6 * inch, 3.3 * inch],
            )
            grid.setStyle(TableStyle([
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 0),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
            ]))
            block = [
                Paragraph(f"[{i + 1}] {escape(e['company_or_program'])}", S["entry_title"]),
                Spacer(1, 3),
                Paragraph(
                    f"{_verification(e)}"
                    + (f" · Confidence {escape(e['confidence'])}/10 ({escape(e['confidence_label'])})" if e['confidence'] else "")
                    + f" · Category {escape(e['ontology_category'] or '—')}",
                    S["small"]),
                Spacer(1, 6),
                grid,
                Spacer(1, 4),
                _p("STATED FAILURE REASON", "label"), _p(e["stated_failure_reason"]),
                Spacer(1, 4),
                _p("MECHANISTIC ASSESSMENT", "label"), _p(e["mechanistic_assessment"]),
            ]
            if e["notes"]:
                block += [Spacer(1, 4), _p("NOTES", "label"), _p(e["notes"])]
            block += [Spacer(1, 4), _p("SOURCE", "label"), _link(e["source_url"]),
                      Spacer(1, 10), HRFlowable(width="100%", color=LINE, thickness=0.6), Spacer(1, 10)]
            story.append(KeepTogether(block))

    story += [
        Spacer(1, 6),
        Paragraph(
            "Unverified entries are labeled as such and should be checked against the cited source "
            "before being relied on. Mechanistic assessments are interpretations, not established fact.",
            S["small"]),
    ]

    def footer(canvas, doc_):
        canvas.saveState()
        canvas.setFont("Helvetica", 7.5)
        canvas.setFillColor(MUTED)
        canvas.drawString(0.8 * inch, 0.45 * inch, "Terracotta — Scientific intelligence. Built on what didn't work.")
        canvas.drawRightString(letter[0] - 0.8 * inch, 0.45 * inch, f"Page {doc_.page}")
        canvas.restoreState()

    doc.build(story, onFirstPage=footer, onLaterPages=footer)
    return buf.getvalue()
