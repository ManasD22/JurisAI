import io
import logging
import re

from django.http import HttpResponse
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import GeneratedDocument
from .services import generate_document
from .templates_catalog import (
    CATEGORIES,
    DEPARTMENTS,
    SUPPORTED_LANGUAGES,
    TEMPLATES,
)

logger = logging.getLogger(__name__)


class TemplatesAPIView(APIView):
    """Return the template catalog used by the Generate Document + Admin pages."""

    permission_classes = [IsAuthenticated]

    def get(self, request):
        return Response(
            {
                "templates": TEMPLATES,
                "categories": CATEGORIES,
                "departments": DEPARTMENTS,
                "languages": SUPPORTED_LANGUAGES,
            }
        )


class GenerateDocumentAPIView(APIView):
    """Generate a legal document from a template or a free-form request."""

    permission_classes = [IsAuthenticated]

    def post(self, request):
        doc_type = request.data.get("type") or request.data.get("template_id") or ""
        details = request.data.get("details") or {}
        language = request.data.get("language") or "English"
        custom_request = request.data.get("custom_request") or request.data.get("prompt") or ""

        if not doc_type and not custom_request:
            return Response(
                {"error": "Please fill all required details before generating the document."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        if isinstance(details, str):
            import json
            try:
                details = json.loads(details)
            except Exception:
                details = {"notes": details}

        result = generate_document(
            doc_type=doc_type,
            details=details,
            language=language,
            custom_request=custom_request,
        )

        try:
            doc = GeneratedDocument.objects.create(
                user=request.user,
                title=result["title"],
                doc_type=result["doc_type"],
                language=result["language"],
                content=result["document"],
                status="completed",
            )
            result["id"] = doc.id
        except Exception as exc:
            logger.warning("Could not persist generated document: %s", exc)

        # Expose both keys so the editor can bind to either field name.
        result["content"] = result["document"]
        return Response(result)


class RecentDraftsAPIView(APIView):
    """List the current user's recent drafts for the 'Recent Drafts' panel."""

    permission_classes = [IsAuthenticated]

    def get(self, request):
        drafts = GeneratedDocument.objects.filter(user=request.user)[:15]
        return Response(
            [
                {
                    "id": d.id,
                    "title": d.title,
                    "doc_type": d.doc_type,
                    "language": d.language,
                    "status": d.status,
                    "updated_at": d.updated_at,
                }
                for d in drafts
            ]
        )


class DraftDetailAPIView(APIView):
    """Retrieve or update a specific draft."""

    permission_classes = [IsAuthenticated]

    def get(self, request, draft_id):
        draft = GeneratedDocument.objects.filter(id=draft_id, user=request.user).first()
        if draft is None:
            return Response({"error": "Draft not found."}, status=status.HTTP_404_NOT_FOUND)
        return Response(_draft_payload(draft))

    def patch(self, request, draft_id):
        """Save user edits to a draft's content and/or title."""
        draft = GeneratedDocument.objects.filter(id=draft_id, user=request.user).first()
        if draft is None:
            return Response({"error": "Draft not found."}, status=status.HTTP_404_NOT_FOUND)

        # Accept both `content` and `document` from the frontend editor.
        new_content = request.data.get("content")
        if new_content is None:
            new_content = request.data.get("document")
        new_title = request.data.get("title")

        if new_content is not None:
            draft.content = new_content
        if new_title is not None:
            draft.title = new_title

        draft.save()
        logger.info("Draft %d updated by user %s", draft.id, request.user)
        return Response(_draft_payload(draft))


class DownloadDraftDocxAPIView(APIView):
    """Download a draft as a DOCX file."""

    permission_classes = [IsAuthenticated]

    def get(self, request, draft_id):
        draft = GeneratedDocument.objects.filter(id=draft_id, user=request.user).first()
        if draft is None:
            return Response({"error": "Draft not found."}, status=status.HTTP_404_NOT_FOUND)

        docx_bytes = _render_docx(draft.title, draft.content)
        if docx_bytes is not None:
            response = HttpResponse(
                docx_bytes,
                content_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
            )
            response["Content-Disposition"] = (
                f'attachment; filename="{_safe_name(draft.title)}.docx"'
            )
            return response

        # Fallback: plain text
        response = HttpResponse(
            f"{draft.title}\n\n{draft.content}", content_type="text/plain"
        )
        response["Content-Disposition"] = f'attachment; filename="{_safe_name(draft.title)}.txt"'
        return response


class ExportPDFAPIView(APIView):
    """Render arbitrary title + content into a downloadable PDF."""

    permission_classes = [IsAuthenticated]

    def post(self, request):
        title, content = _extract_export_payload(request)
        return _file_response(
            title,
            content,
            _render_pdf(title, content),
            "pdf",
            "application/pdf",
        )


class ExportDocxAPIView(APIView):
    """Render arbitrary title + content into a downloadable DOCX file."""

    permission_classes = [IsAuthenticated]

    def post(self, request):
        title, content = _extract_export_payload(request)
        return _file_response(
            title,
            content,
            _render_docx(title, content),
            "docx",
            "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        )


# ---------------------------------------------------------------------------
# Rendering helpers
# ---------------------------------------------------------------------------

def _draft_payload(draft: GeneratedDocument) -> dict:
    """Serialize a draft with both `content` and `document` keys for the editor."""
    return {
        "id": draft.id,
        "title": draft.title,
        "doc_type": draft.doc_type,
        "language": draft.language,
        "content": draft.content,
        "document": draft.content,
        "status": draft.status,
        "updated_at": draft.updated_at,
    }


def _extract_export_payload(request) -> tuple[str, str]:
    title = (request.data.get("title") or "JurisAI Document").strip()
    content = request.data.get("content")
    if content is None:
        content = request.data.get("document")
    return title, content or ""


def _file_response(title: str, content: str, rendered_bytes, ext: str, content_type: str):
    if rendered_bytes is not None:
        response = HttpResponse(rendered_bytes, content_type=content_type)
        response["Content-Disposition"] = f'attachment; filename="{_safe_name(title)}.{ext}"'
        return response

    response = HttpResponse(f"{title}\n\n{content}", content_type="text/plain")
    response["Content-Disposition"] = f'attachment; filename="{_safe_name(title)}.txt"'
    return response


def _safe_name(title: str) -> str:
    import re
    return re.sub(r"[^A-Za-z0-9_-]+", "_", title)[:60] or "document"


def _render_pdf(title: str, content: str):
    import re
    try:
        from reportlab.lib.pagesizes import A4
        from reportlab.lib.styles import getSampleStyleSheet
        from reportlab.lib.units import cm
        from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer
    except Exception:
        return None

    try:
        buffer = io.BytesIO()
        doc = SimpleDocTemplate(
            buffer,
            pagesize=A4,
            leftMargin=2.5 * cm,
            rightMargin=2.5 * cm,
            topMargin=2.5 * cm,
            bottomMargin=2.5 * cm,
        )
        styles = getSampleStyleSheet()
        story = [Paragraph(title, styles["Title"]), Spacer(1, 16)]
        for block in content.split("\n"):
            if block.strip():

                trimmed = block.strip()

                trimmed = re.sub(r"\*\*(.*?)\*\*", r"\1", trimmed)
                trimmed = re.sub(r"\*(.*?)\*", r"\1", trimmed)
                trimmed = re.sub(r"#+\s*", "", trimmed)

                safe_block = (
                    trimmed
                    .replace("&", "&amp;")
                    .replace("<", "&lt;")
                    .replace(">", "&gt;")
                )

                if (
                    trimmed.isupper()
                    or (len(trimmed) < 80 and trimmed.endswith(":"))
                ):
                    story.append(
                        Paragraph(f"<b>{safe_block}</b>", styles["Normal"])
                    )
                else:
                    story.append(
                        Paragraph(safe_block, styles["BodyText"])
                    )
            else:
                story.append(Spacer(1, 8))


        doc.build(story)
        return buffer.getvalue()
    except Exception as exc:
        logger.warning("PDF generation failed: %s", exc)
        return None


def _render_docx(title: str, content: str):
    import re
    content = re.sub(r"\*\*(.*?)\*\*", r"\1", content)
    """Render content into a DOCX file using python-docx."""
    try:
        from docx import Document
        from docx.shared import Pt
    except ImportError:
        logger.warning("python-docx not installed; DOCX download unavailable.")
        return None

    try:
        doc = Document()

        # Title
        heading = doc.add_heading(title, 0)
        heading.alignment = 1  # Center

        doc.add_paragraph()  # Spacer

        for line in content.split("\n"):
            if not line.strip():
                doc.add_paragraph()
                continue

            line_stripped = line.strip()
            # Detect headings (ALL CAPS short lines or lines ending with ':')
            if line_stripped.isupper() and len(line_stripped) < 80:
                doc.add_heading(line_stripped, level=2)
            elif line_stripped.endswith(":") and len(line_stripped) < 60:
                doc.add_heading(line_stripped, level=3)
            else:
                p = doc.add_paragraph(line)
                p.style.font.size = Pt(11)

        buffer = io.BytesIO()
        doc.save(buffer)
        return buffer.getvalue()
    except Exception as exc:
        logger.warning("DOCX generation failed: %s", exc)
        return None
