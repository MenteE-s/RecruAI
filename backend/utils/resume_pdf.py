"""Render a structured resume to PDF with reportlab.

The input is a plain dict, not the page: the same structure can drive the
HTML preview and other exports later, and the PDF is produced server-side so
private profile data is never handed to a third-party renderer.

Template registry: a template is styling data. Adding one must not mean a
second rendering path.
"""

from io import BytesIO
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate

TEMPLATES = {
    "modern": {
        "accent": colors.HexColor("#1D4ED8"),
        "name_size": 22,
        "section_case": str.upper,
    },
    "classic": {
        "accent": colors.HexColor("#111827"),
        "name_size": 20,
        "section_case": str.title,
    },
}
DEFAULT_TEMPLATE = "modern"

MAX_TEXT_CHARS = 4000
MAX_ENTRIES_PER_SECTION = 50
MAX_BULLETS_PER_ENTRY = 20


def _safe(text, limit=MAX_TEXT_CHARS):
    """Plain text for reportlab: truncate first, then flatten and escape.

    Paragraph treats its input as mini-HTML, so user content with "<" would
    either be parsed as markup or raise. Truncating before escaping keeps an
    entity like "&amp;" from being cut in half.
    """
    flattened = str(text or "")[:limit]
    # Core PDF fonts are Latin-1; a name in another script becomes "?"
    # instead of a 500.
    flattened = flattened.encode("latin-1", "replace").decode("latin-1")
    return escape(flattened)


def _styles(template):
    config = TEMPLATES[template]
    ink = colors.HexColor("#111827")
    muted = colors.HexColor("#4B5563")
    return {
        "name": ParagraphStyle(
            "name", fontName="Helvetica-Bold", fontSize=config["name_size"],
            leading=config["name_size"] + 2, textColor=ink, spaceAfter=2,
        ),
        "headline": ParagraphStyle(
            "headline", fontName="Helvetica", fontSize=10.5, leading=14,
            textColor=colors.HexColor("#374151"),
        ),
        "contact": ParagraphStyle(
            "contact", fontName="Helvetica", fontSize=8.5, leading=12,
            textColor=muted, spaceBefore=2,
        ),
        "section": ParagraphStyle(
            "section", fontName="Helvetica-Bold", fontSize=10, leading=13,
            textColor=config["accent"], spaceBefore=10, spaceAfter=3,
        ),
        "entry": ParagraphStyle(
            "entry", fontName="Helvetica-Bold", fontSize=9.5, leading=12.5,
            textColor=ink, spaceBefore=3,
        ),
        "meta": ParagraphStyle(
            "meta", fontName="Helvetica-Oblique", fontSize=8.5, leading=11.5,
            textColor=colors.HexColor("#6B7280"),
        ),
        "body": ParagraphStyle(
            "body", fontName="Helvetica", fontSize=9, leading=12.5,
            textColor=colors.HexColor("#1F2937"),
        ),
    }


def build_resume_pdf(resume, template=DEFAULT_TEMPLATE):
    """PDF bytes for ``resume``.

    Shape::

        {"name", "headline", "contact": [str],
         "sections": [{"title", "entries": [
             {"heading", "meta", "detail", "bullets": [str]}]}]}
    """
    template = template if template in TEMPLATES else DEFAULT_TEMPLATE
    styles = _styles(template)
    buffer = BytesIO()
    document = SimpleDocTemplate(
        buffer,
        pagesize=A4,
        leftMargin=18 * mm,
        rightMargin=18 * mm,
        topMargin=16 * mm,
        bottomMargin=16 * mm,
        title=_safe(resume.get("name") or "Resume", 200),
        author=_safe(resume.get("name") or "", 200),
    )

    story = [Paragraph(_safe(resume.get("name") or "Your name"), styles["name"])]
    if resume.get("headline"):
        story.append(Paragraph(_safe(resume["headline"]), styles["headline"]))
    contact = [str(part) for part in resume.get("contact") or [] if part]
    if contact:
        story.append(Paragraph(_safe(" · ".join(contact)), styles["contact"]))

    for section in resume.get("sections") or []:
        entries = list(section.get("entries") or [])[:MAX_ENTRIES_PER_SECTION]
        if not entries:
            continue
        story.append(
            Paragraph(
                _safe(TEMPLATES[template]["section_case"](section.get("title") or "")),
                styles["section"],
            )
        )
        for entry in entries:
            if entry.get("heading"):
                story.append(Paragraph(_safe(entry["heading"]), styles["entry"]))
            if entry.get("meta"):
                story.append(Paragraph(_safe(entry["meta"]), styles["meta"]))
            if entry.get("detail"):
                story.append(Paragraph(_safe(entry["detail"]), styles["body"]))
            for line in (entry.get("bullets") or [])[:MAX_BULLETS_PER_ENTRY]:
                story.append(Paragraph("• " + _safe(line), styles["body"]))

    document.build(story)
    return buffer.getvalue()
