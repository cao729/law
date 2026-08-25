"""Async document generation and batch processing tasks."""
import logging

from app.tasks.celery_app import celery_app

logger = logging.getLogger(__name__)


@celery_app.task(name="app.tasks.document_tasks.generate_document")
def generate_document(document_id: int, params: dict | None = None):
    """Call Dify workflow to generate a legal document.

    Args:
        document_id: The ID of the document to generate content for.
        params: Parameters for the document template (e.g., names, dates, amounts).
    """
    import asyncio

    async def _run():
        from app.core.database import AsyncSessionLocal
        from app.models.document import Document, DocumentTemplate
        from sqlalchemy import select
        import httpx
        from app.config import get_settings

        settings = get_settings()
        params = params or {}

        async with AsyncSessionLocal() as db:
            doc = await db.get(Document, document_id)
            if doc is None:
                logger.error(f"Document {document_id} not found")
                return

            # Get template info
            template = None
            if doc.template_id:
                template = await db.get(DocumentTemplate, doc.template_id)

            # If template has a Dify workflow, call it
            dify_workflow_id = template.dify_workflow_id if template else None
            generated_text = ""

            dify_api_key = settings.DIFY_DOC_WORKBENCH_API_KEY
            if dify_workflow_id and dify_api_key:
                try:
                    async with httpx.AsyncClient(timeout=120) as client:
                        payload = {
                            "inputs": {
                                "document_type": template.sub_category if template else "",
                                "title": doc.title,
                                **params,
                            },
                            "response_mode": "blocking",
                            "user": f"user-{doc.user_id}",
                        }
                        resp = await client.post(
                            f"{settings.DIFY_API_URL}/workflows/{dify_workflow_id}/run",
                            headers={
                                "Authorization": f"Bearer {dify_api_key}",
                                "Content-Type": "application/json",
                            },
                            json=payload,
                        )
                        if resp.status_code == 200:
                            data = resp.json()
                            generated_text = data.get("data", {}).get("outputs", {}).get("text", "")
                            logger.info(f"Dify workflow returned {len(generated_text)} chars for doc {document_id}")
                        else:
                            logger.warning(f"Dify API returned {resp.status_code}: {resp.text[:200]}")
                except Exception as e:
                    logger.error(f"Dify API call failed: {e}")

            # If Dify generated text, store it as TipTap JSON
            if generated_text:
                import json
                content = {
                    "type": "doc",
                    "content": [
                        {"type": "heading", "attrs": {"level": 1}, "content": [{"type": "text", "text": doc.title}]},
                        {"type": "paragraph", "content": []},
                    ],
                }
                for paragraph in generated_text.split("\n"):
                    if paragraph.strip():
                        content["content"].append(
                            {"type": "paragraph", "content": [{"type": "text", "text": paragraph.strip()}]}
                        )
                doc.content = content
                doc.dify_task_id = str(document_id)
                await db.flush()
                logger.info(f"Document {document_id} content generated via Dify")
            else:
                # Fallback: use template-based generation
                if template:
                    doc.content = {
                        "type": "doc",
                        "content": [
                            {"type": "heading", "attrs": {"level": 1},
                             "content": [{"type": "text", "text": template.name}]},
                            {"type": "paragraph", "content": [
                                {"type": "text",
                                 "text": f"本文书基于模板「{template.name}」生成。请在编辑器中完善具体内容。"}
                            ]},
                        ],
                    }
                    await db.flush()
                    logger.info(f"Document {document_id} initialized with template {template.name}")

    loop = asyncio.new_event_loop()
    try:
        loop.run_until_complete(_run())
    finally:
        loop.close()


@celery_app.task(name="app.tasks.document_tasks.batch_generate_documents")
def batch_generate_documents(document_ids: list[int]):
    """Batch generate multiple documents by dispatching individual tasks."""
    for doc_id in document_ids:
        generate_document.delay(doc_id, {})
    logger.info(f"Dispatched {len(document_ids)} document generation tasks")


@celery_app.task(name="app.tasks.document_tasks.export_document")
def export_document(document_id: int, format: str = "pdf"):
    """Export a document to Word/PDF format.

    Converts TipTap JSON content to python-docx (Word) or PDF.
    """
    import asyncio

    async def _run():
        from app.core.database import AsyncSessionLocal
        from app.models.document import Document

        async with AsyncSessionLocal() as db:
            doc = await db.get(Document, document_id)
            if doc is None:
                logger.error(f"Document {document_id} not found")
                return

            if not doc.content:
                logger.warning(f"Document {document_id} has no content")
                return

            # Extract plain text from TipTap JSON
            plain_text = _extract_text_from_tiptap(doc.content)

            if format == "docx":
                _export_to_docx(doc.title, plain_text)
            elif format == "pdf":
                _export_to_pdf(doc.title, plain_text)
            else:
                logger.error(f"Unsupported export format: {format}")

            logger.info(f"Document {document_id} exported as {format}")

    loop = asyncio.new_event_loop()
    try:
        loop.run_until_complete(_run())
    finally:
        loop.close()


def _extract_text_from_tiptap(content: dict) -> str:
    """Extract plain text from TipTap JSON content."""
    lines = []

    def walk(node):
        if node.get("type") == "text":
            lines.append(node.get("text", ""))
        elif node.get("type") == "heading":
            level = node.get("attrs", {}).get("level", 1)
            text = "".join(
                child.get("text", "") for child in node.get("content", [])
            )
            lines.append(f"{'#' * level} {text}")
        elif node.get("type") == "paragraph":
            for child in node.get("content", []):
                walk(child)
            lines.append("")
        elif node.get("type") == "bulletList" or node.get("type") == "orderedList":
            for item in node.get("content", []):
                for child in item.get("content", []):
                    walk(child)
                lines.append("")
        elif "content" in node:
            for child in node["content"]:
                walk(child)

    walk(content)
    return "\n".join(lines)


def _export_to_docx(title: str, text: str):
    """Export to Word document using python-docx."""
    try:
        from docx import Document as DocxDocument
        import os

        output_dir = os.path.join(os.path.dirname(__file__), "..", "..", "exports")
        os.makedirs(output_dir, exist_ok=True)

        doc = DocxDocument()
        doc.add_heading(title, level=1)
        for line in text.split("\n"):
            if line.startswith("# "):
                doc.add_heading(line[2:], level=1)
            elif line.startswith("## "):
                doc.add_heading(line[3:], level=2)
            elif line.strip():
                doc.add_paragraph(line)

        filepath = os.path.join(output_dir, f"{title}.docx")
        doc.save(filepath)
        logger.info(f"Exported to {filepath}")
    except ImportError:
        logger.warning("python-docx not installed, skipping DOCX export")
    except Exception as e:
        logger.error(f"DOCX export failed: {e}")


def _export_to_pdf(title: str, text: str):
    """Export to PDF. Requires additional libraries (reportlab or weasyprint)."""
    try:
        from fpdf import FPDF
        import os

        output_dir = os.path.join(os.path.dirname(__file__), "..", "..", "exports")
        os.makedirs(output_dir, exist_ok=True)

        pdf = FPDF()
        pdf.add_page()
        # Use built-in font for CJK compatibility
        pdf.set_font("Helvetica", size=16)
        pdf.cell(200, 10, text=title, align="C")
        pdf.ln(10)
        pdf.set_font("Helvetica", size=11)
        for line in text.split("\n")[:200]:  # Limit pages
            line = line.encode("latin-1", "ignore").decode("latin-1")
            if line.strip():
                pdf.cell(200, 8, text=line)
                pdf.ln(6)

        filepath = os.path.join(output_dir, f"{title}.pdf")
        pdf.output(filepath)
        logger.info(f"Exported to {filepath}")
    except ImportError:
        logger.warning("fpdf not installed, skipping PDF export")
    except Exception as e:
        logger.error(f"PDF export failed: {e}")
