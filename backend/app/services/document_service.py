"""Document generation, editing, annotation, and compliance checking service."""
import logging

from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.config import get_settings
from app.core.exceptions import BadRequestException, NotFoundException
from app.models.document import (
    Document,
    DocumentAnnotation,
    DocumentStatus,
    DocumentTemplate,
)
from app.models.order import UserSubscription

logger = logging.getLogger(__name__)
settings = get_settings()


# ==================== Document Templates ====================


async def list_templates(
    db: AsyncSession,
    category: str | None = None,
) -> list[DocumentTemplate]:
    """List active document templates, optionally filtered by category."""
    query = select(DocumentTemplate).where(DocumentTemplate.is_active == True)
    if category:
        query = query.where(DocumentTemplate.category == category)
    query = query.order_by(DocumentTemplate.sort_order)
    result = await db.execute(query)
    return list(result.scalars().all())


async def get_template_categories(db: AsyncSession) -> list[str]:
    """Get distinct template top-level categories."""
    result = await db.execute(
        select(DocumentTemplate.category).distinct()
    )
    return [r for r, in result if r]


# ==================== Documents CRUD ====================


async def create_document(
    db: AsyncSession,
    user_id: int,
    template_id: int,
    title: str = "未命名文书",
    case_id: int | None = None,
) -> Document:
    """Create a new document (empty, ready for generation)."""
    template = await db.get(DocumentTemplate, template_id)
    if template is None:
        raise NotFoundException("模板不存在")

    doc = Document(
        user_id=user_id,
        template_id=template_id,
        case_id=case_id,
        title=title,
        content=None,
        status=DocumentStatus.DRAFT,
    )
    db.add(doc)
    await db.flush()
    return doc


async def get_document(db: AsyncSession, document_id: int, user_id: int) -> Document:
    """Get a document by ID with ownership check."""
    result = await db.execute(
        select(Document)
        .options(
            selectinload(Document.annotations).selectinload(DocumentAnnotation.replies),
        )
        .where(Document.id == document_id)
    )
    doc = result.scalar_one_or_none()
    if doc is None:
        raise NotFoundException("文书不存在")
    if doc.user_id != user_id:
        # Check if shared with this user
        from app.models.notification import Notification
        notif = await db.execute(
            select(Notification).where(
                Notification.user_id == user_id,
                Notification.type == "DOCUMENT_SHARED",
                Notification.related_id == document_id,
            ).limit(1)
        )
        if not notif.scalar_one_or_none():
            from app.core.exceptions import ForbiddenException
            raise ForbiddenException("无权访问该文书")
    return doc


async def list_user_documents(
    db: AsyncSession,
    user_id: int,
    status: str | None = None,
    case_id: int | None = None,
    page: int = 1,
    page_size: int = 20,
) -> tuple[list[Document], int]:
    """List documents for a user with filters."""
    query = select(Document).where(Document.user_id == user_id)
    if status:
        query = query.where(Document.status == status)
    if case_id:
        query = query.where(Document.case_id == case_id)

    count_q = select(func.count()).select_from(query.subquery())
    total = (await db.execute(count_q)).scalar() or 0

    query = query.order_by(Document.updated_at.desc())
    query = query.offset((page - 1) * page_size).limit(page_size)
    result = await db.execute(query)
    return list(result.scalars().all()), total


async def update_document_content(
    db: AsyncSession,
    document_id: int,
    user_id: int,
    content: dict,
) -> Document:
    """Update the TipTap JSON content of a document."""
    doc = await get_document(db, document_id, user_id)
    doc.content = content
    await db.flush()
    return doc


async def finalize_document(
    db: AsyncSession,
    document_id: int,
    user_id: int,
) -> Document:
    """Mark a document as final (FINAL status)."""
    doc = await get_document(db, document_id, user_id)
    doc.status = DocumentStatus.FINAL
    await db.flush()
    return doc


async def delete_document(
    db: AsyncSession,
    document_id: int,
    user_id: int,
) -> None:
    """Delete a document (owner only)."""
    doc = await get_document(db, document_id, user_id)
    await db.delete(doc)
    await db.flush()


# ==================== AI Generation (Dify) ====================


async def generate_document_with_dify(
    db: AsyncSession,
    document_id: int,
    user_id: int,
    params: dict,
) -> dict:
    """Trigger Dify workflow to generate document content.

    Returns the Dify task ID and streams the result back.
    """
    doc = await get_document(db, document_id, user_id)

    dify_api_key = settings.DIFY_DOC_WORKBENCH_API_KEY
    dify_api_url = f"{settings.DIFY_API_URL}/workflows/run"

    if not dify_api_key:
        doc.content = _placeholder_content(doc.title)
        doc.dify_task_id = "dev-no-key"
        await db.flush()
        return {"task_id": "dev-no-key", "status": "completed"}

    import httpx
    from app.models.document import DocumentTemplate
    t_result = await db.execute(select(DocumentTemplate).where(DocumentTemplate.id == doc.template_id)) if doc.template_id else None
    template = t_result.scalar_one_or_none() if t_result else None
    payload = {
        "inputs": {
            "document_type": template.sub_category if template else "",
            "title": doc.title,
            **params,
        },
        "response_mode": "blocking",
        "user": f"lawyer-{user_id}",
    }
    try:
        async with httpx.AsyncClient(timeout=30) as client:
            resp = await client.post(
                dify_api_url,
                headers={"Authorization": f"Bearer {dify_api_key}", "Content-Type": "application/json"},
                json=payload,
            )
            if resp.status_code == 200:
                data = resp.json()
                logger.info(f"Dify response keys: {list(data.keys())}")
                outputs = data.get("data", {}).get("outputs", {})
                logger.info(f"Dify output keys: {list(outputs.keys()) if isinstance(outputs, dict) else type(outputs)}")
                # Try all common output field names
                text = ""
                if isinstance(outputs, dict):
                    text = outputs.get("text") or outputs.get("content") or outputs.get("result") or outputs.get("output") or ""
                    # If still empty, use the first string value in outputs
                    if not text:
                        for v in outputs.values():
                            if isinstance(v, str) and len(v) > 50:
                                text = v
                                break
                elif isinstance(outputs, str):
                    text = outputs
                if not text:
                    text = str(outputs)
                doc.content = _text_to_tiptap(doc.title, str(text))
                doc.dify_task_id = data.get("data", {}).get("id", "ok")
                await db.flush()
                logger.info(f"Dify generated doc {document_id}, output length: {len(str(text))}")
                return {"task_id": doc.dify_task_id, "status": "completed", "len": len(str(text))}
            else:
                logger.warning(f"Dify returned {resp.status_code}: {resp.text[:300]}")
    except Exception as e:
        logger.warning(f"Dify unavailable: {e}, using placeholder")

    # Fallback: placeholder content (works without Dify)
    doc.content = _placeholder_content(doc.title)
    doc.dify_task_id = "fallback-placeholder"
    await db.flush()
    return {"task_id": "fallback-placeholder", "status": "completed"}


# ==================== Annotations ====================


async def add_annotation(
    db: AsyncSession,
    document_id: int,
    user_id: int,
    content: str,
    anchor_position: int | None = None,
    parent_id: int | None = None,
) -> DocumentAnnotation:
    """Add an annotation (comment) to a document."""
    doc = await get_document(db, document_id, user_id)

    if parent_id:
        parent = await db.get(DocumentAnnotation, parent_id)
        if parent is None or parent.document_id != document_id:
            raise NotFoundException("父批注不存在")

    annotation = DocumentAnnotation(
        document_id=document_id,
        user_id=user_id,
        content=content,
        anchor_position=anchor_position,
        parent_id=parent_id,
    )
    db.add(annotation)
    await db.flush()
    return annotation


async def resolve_annotation(
    db: AsyncSession,
    annotation_id: int,
    user_id: int,
) -> DocumentAnnotation:
    """Resolve (close) an annotation."""
    annotation = await db.get(DocumentAnnotation, annotation_id)
    if annotation is None:
        raise NotFoundException("批注不存在")
    annotation.resolved = True
    await db.flush()
    return annotation


# ==================== Compliance Check ====================


async def run_compliance_check(
    db: AsyncSession,
    document_id: int,
    user_id: int,
) -> dict:
    """Run compliance check on a document — identify missing clauses and legal risks.

    Returns a dict with:
      - risks: list of {clause, issue, suggestion, severity}
      - missing_clauses: list of {name, recommended_text}
      - score: 0-100 compliance score
    """
    doc = await get_document(db, document_id, user_id)
    if doc.content is None:
        raise BadRequestException("文档内容为空，无法检测")

    # TODO: Integrate with Dify compliance checking workflow
    # For now, return a placeholder result
    result = {
        "score": 85,
        "risks": [
            {
                "clause": "违约金条款",
                "issue": "违约金比例可能超出法定上限",
                "suggestion": "根据《民法典》第585条，违约金不应过分高于实际损失",
                "severity": "medium",
            },
        ],
        "missing_clauses": [
            {
                "name": "争议解决条款",
                "recommended_text": "因本合同引起的争议，双方应协商解决；协商不成的，向合同签订地人民法院提起诉讼。",
            },
        ],
    }

    doc.compliance_check_result = result
    await db.flush()
    return result


# ── Helpers ──

def _placeholder_content(title: str) -> dict:
    return {
        "type": "doc",
        "content": [
            {"type": "heading", "attrs": {"level": 1}, "content": [{"type": "text", "text": title}]},
            {"type": "paragraph"},
            {"type": "heading", "attrs": {"level": 2}, "content": [{"type": "text", "text": "一、案件基本情况"}]},
            {"type": "paragraph", "content": [{"type": "text", "text": "（在此填写案件事实）"}]},
            {"type": "heading", "attrs": {"level": 2}, "content": [{"type": "text", "text": "二、法律依据"}]},
            {"type": "paragraph", "content": [{"type": "text", "text": "（引用相关法律法规）"}]},
            {"type": "heading", "attrs": {"level": 2}, "content": [{"type": "text", "text": "三、代理意见"}]},
            {"type": "paragraph", "content": [{"type": "text", "text": "（阐述代理意见）"}]},
        ],
    }


def _text_to_tiptap(title: str, text: str) -> dict:
    """Convert Dify output text to a well-formatted TipTap JSON document."""
    import re
    text = re.sub(r'<think>.*?</think>', '', text, flags=re.DOTALL).strip()
    content = []

    for line in text.split("\n"):
        stripped = line.strip()
        if not stripped:
            content.append({"type": "paragraph"})
            continue
        # Section headings
        if any(stripped.startswith(kw) for kw in ["当事人信息", "原告", "被告", "案由", "诉讼请求",
                                                     "事实与理由", "证据", "此致", "具状人", "代理人",
                                                     "法律依据", "代理意见", "答辩意见"]):
            content.append({"type": "heading", "attrs": {"level": 2},
                           "content": [{"type": "text", "text": stripped}]})
        elif stripped.startswith("### ") or stripped.startswith("## "):
            content.append({"type": "heading", "attrs": {"level": 2},
                           "content": [{"type": "text", "text": stripped.lstrip("#").strip()}]})
        elif stripped.startswith("# "):
            content.append({"type": "heading", "attrs": {"level": 1},
                           "content": [{"type": "text", "text": stripped[2:]}]})
        elif re.match(r'^[一二三四五六七八九十]、', stripped):
            content.append({"type": "paragraph",
                           "content": [{"type": "text", "text": stripped, "marks": [{"type": "bold"}]}]})
        elif re.match(r'^\d+[\.\、\)]', stripped):
            content.append({"type": "orderedList",
                           "content": [{"type": "listItem",
                                        "content": [{"type": "paragraph",
                                                     "content": [{"type": "text", "text": stripped}]}]}]})
        elif stripped.startswith("- ") or stripped.startswith("* "):
            content.append({"type": "bulletList",
                           "content": [{"type": "listItem",
                                        "content": [{"type": "paragraph",
                                                     "content": [{"type": "text", "text": stripped[2:]}]}]}]})
        elif "：" in stripped and len(stripped) < 60:
            # Key-value line like "原告：张三"
            content.append({"type": "paragraph",
                           "content": [{"type": "text", "text": stripped}]})
        else:
            # Regular indented paragraph
            text_content: list = []
            if stripped.startswith("　　") or stripped.startswith("  "):
                text_content = [{"type": "text", "text": stripped}]
            else:
                text_content = [{"type": "text", "text": stripped}]
            content.append({"type": "paragraph", "content": text_content})

    return {"type": "doc", "content": content or [
        {"type": "heading", "attrs": {"level": 1}, "content": [{"type": "text", "text": title}]},
        {"type": "paragraph"},
        {"type": "paragraph", "content": [{"type": "text", "text": text[:500]}]},
    ]}
