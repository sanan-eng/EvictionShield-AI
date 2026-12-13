"""In-memory exports of explicitly approved drafts."""

from io import BytesIO
from xml.sax.saxutils import escape

from core.agents.drafting import validate_draft_body
from core.safety.disclaimers import DISCLAIMER, DRAFT_WARNING
from core.state import Draft


def export_draft(draft: Draft, format: str) -> bytes:
    """Export approved content with mandatory warnings; never write to disk."""
    if not draft.approved:
        raise ValueError("Approve the draft before export.")
    validate_draft_body(draft.body)
    lines = [
        draft.title,
        "REVIEW REQUIRED — not a court filing.",
        DISCLAIMER,
        DRAFT_WARNING,
        draft.verify_warning,
        *draft.body.splitlines(),
    ]
    out = BytesIO()
    if format == "docx":
        from docx import Document

        doc = Document()
        for line in lines:
            doc.add_paragraph(line)
        doc.save(out)
    elif format == "pdf":
        from reportlab.lib.styles import getSampleStyleSheet
        from reportlab.platypus import Paragraph, SimpleDocTemplate

        style = getSampleStyleSheet()["BodyText"]
        SimpleDocTemplate(out).build([Paragraph(escape(line), style) for line in lines])
    else:
        raise ValueError("Unsupported export format")
    return out.getvalue()
