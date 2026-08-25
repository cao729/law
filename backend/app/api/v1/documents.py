"""Document workbench API — templates, generation, editing, annotations, compliance."""
import io
from typing import Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user, get_db, require_subscription
from app.models.user import User
from app.schemas.common import APIResponse
from app.services import document_service

router = APIRouter()


def _audit_doc(action: str, target_id: int, detail: str, user: User, db: AsyncSession):
    from app.models.audit import AuditLog
    db.add(AuditLog(operator_id=user.id, action=action, target_type="document",
                     target_id=str(target_id), after_snapshot={"detail": detail[:500]}))


# ==================== Templates ====================

@router.get("/templates", response_model=APIResponse[dict])
async def list_templates(
    category: Optional[str] = Query(default=None),
    db: AsyncSession = Depends(get_db),
):
    """List document templates, grouped by category if specified."""
    templates = await document_service.list_templates(db, category)
    # Group by category → sub_category
    grouped: dict = {}
    for t in templates:
        grouped.setdefault(t.category, {}).setdefault(t.sub_category, []).append({
            "id": t.id,
            "name": t.name,
            "description": t.description,
            "required_params": t.required_params,
        })
    return APIResponse(data={"templates": grouped})


@router.get("/templates/categories", response_model=APIResponse[list[str]])
async def get_template_categories(db: AsyncSession = Depends(get_db)):
    """Get all template top-level categories."""
    cats = await document_service.get_template_categories(db)
    return APIResponse(data=cats)


# ==================== Documents CRUD ====================

@router.get("/shared", response_model=APIResponse[dict])
async def list_shared_documents(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """List documents shared with current user via notifications."""
    from app.models.notification import Notification
    from sqlalchemy import select as s
    # Find notifications of type DOCUMENT_SHARED for this user
    notif_result = await db.execute(
        s(Notification).where(
            Notification.user_id == current_user.id,
            Notification.type == "DOCUMENT_SHARED",
            Notification.related_type == "document",
        ).order_by(Notification.created_at.desc()).limit(50)
    )
    notifications = notif_result.scalars().all()
    doc_ids = [n.related_id for n in notifications if n.related_id]

    if not doc_ids:
        return APIResponse(data={"items": [], "total": 0})

    # Fetch the documents
    from app.models.document import Document
    doc_result = await db.execute(
        s(Document).where(Document.id.in_(doc_ids))
    )
    docs = {d.id: d for d in doc_result.scalars().all()}

    items = []
    for n in notifications:
        if n.related_id and n.related_id in docs:
            d = docs[n.related_id]
            items.append({
                "id": d.id, "title": d.title, "status": d.status.value,
                "shared_at": n.created_at.isoformat(),
                "created_at": d.created_at.isoformat(),
            })

    return APIResponse(data={"items": items, "total": len(items)})


# ==================== Documents CRUD (continued) ====================

@router.post("/", response_model=APIResponse[dict])
async def create_document(
    body: dict,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Create a new document from a template."""
    doc = await document_service.create_document(
        db,
        user_id=current_user.id,
        template_id=body["template_id"],
        title=body.get("title", "未命名文书"),
        case_id=body.get("case_id"),
    )
    _audit_doc("CREATE", doc.id, doc.title, current_user, db)
    return APIResponse(
        data={"id": doc.id, "title": doc.title, "status": doc.status.value},
        message="文书创建成功",
    )


@router.get("/", response_model=APIResponse[dict])
async def list_documents(
    status: Optional[str] = Query(default=None),
    case_id: Optional[int] = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """List current user's documents."""
    items, total = await document_service.list_user_documents(
        db, current_user.id, status, case_id, page, page_size
    )
    return APIResponse(data={
        "items": [
            {
                "id": d.id, "title": d.title, "status": d.status.value,
                "template_id": d.template_id, "case_id": d.case_id,
                "created_at": d.created_at.isoformat(),
                "updated_at": d.updated_at.isoformat(),
            }
            for d in items
        ],
        "total": total, "page": page, "page_size": page_size,
    })


@router.get("/{document_id}", response_model=APIResponse[dict])
async def get_document(
    document_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Get a document with its annotations."""
    doc = await document_service.get_document(db, document_id, current_user.id)
    return APIResponse(data={
        "id": doc.id, "title": doc.title, "content": doc.content,
        "status": doc.status.value, "template_id": doc.template_id,
        "case_id": doc.case_id,
        "compliance_check_result": doc.compliance_check_result,
        "annotations": [
            {
                "id": a.id, "user_id": a.user_id, "content": a.content,
                "resolved": a.resolved, "anchor_position": a.anchor_position,
                "parent_id": a.parent_id, "created_at": a.created_at.isoformat(),
                "replies": [
                    {"id": r.id, "user_id": r.user_id, "content": r.content, "resolved": r.resolved}
                    for r in (a.replies or [])
                ],
            }
            for a in (doc.annotations or []) if a.parent_id is None
        ],
        "created_at": doc.created_at.isoformat(),
        "updated_at": doc.updated_at.isoformat(),
    })


@router.delete("/{document_id}", response_model=APIResponse[dict])
async def delete_document(
    document_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Delete a document."""
    await document_service.delete_document(db, document_id, current_user.id)
    _audit_doc("DELETE", document_id, "", current_user, db)
    return APIResponse(message="文书已删除")


@router.put("/{document_id}/content", response_model=APIResponse[dict])
async def update_content(
    document_id: int,
    body: dict,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Update document content (TipTap JSON)."""
    doc = await document_service.update_document_content(
        db, document_id, current_user.id, body.get("content", {})
    )
    return APIResponse(message="内容已保存")


@router.post("/{document_id}/finalize", response_model=APIResponse[dict])
async def finalize_document(
    document_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Mark a document as final."""
    await document_service.finalize_document(db, document_id, current_user.id)
    return APIResponse(message="文书已定稿")


# ==================== AI Generation ====================

@router.post("/{document_id}/generate", response_model=APIResponse[dict])
async def generate_document(
    document_id: int,
    body: dict,
    current_user: User = Depends(get_current_user),
    user: User = Depends(require_subscription("PRO")),
    db: AsyncSession = Depends(get_db),
):
    """Trigger Dify workflow to generate document content with given params."""
    result = await document_service.generate_document_with_dify(
        db, document_id, current_user.id, body.get("params", {})
    )
    return APIResponse(data=result, message="生成任务已提交")


# ==================== Annotations ====================

@router.post("/{document_id}/annotations", response_model=APIResponse[dict])
async def add_annotation(
    document_id: int,
    body: dict,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Add an annotation (comment) to a document."""
    annotation = await document_service.add_annotation(
        db, document_id, current_user.id,
        content=body["content"],
        anchor_position=body.get("anchor_position"),
        parent_id=body.get("parent_id"),
    )
    return APIResponse(
        data={"id": annotation.id, "content": annotation.content, "resolved": annotation.resolved},
        message="批注已添加",
    )


@router.put("/{document_id}/annotations/{annotation_id}/resolve", response_model=APIResponse[dict])
async def resolve_annotation(
    document_id: int,
    annotation_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Resolve (close) an annotation."""
    await document_service.resolve_annotation(db, annotation_id, current_user.id)
    return APIResponse(message="批注已解决")


# ==================== Export & Share ====================

@router.get("/{document_id}/download")
async def download_document(
    document_id: int,
    token: Optional[str] = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Download document as Word (.docx) file."""
    from fastapi.responses import StreamingResponse
    import io

    doc = await document_service.get_document(db, document_id, current_user.id)
    file_bytes = _tiptap_to_docx(doc.title, doc.content or {})
    return StreamingResponse(
        io.BytesIO(file_bytes),
        media_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        headers={"Content-Disposition": f'attachment; filename="document.docx"'},
    )


@router.post("/{document_id}/share", response_model=APIResponse[dict])
async def share_document(
    document_id: int,
    body: dict,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Share a document with a client via notification."""
    from app.models.notification import Notification
    from app.models.user import User as UserModel
    from sqlalchemy import select as s

    client_phone = body.get("phone", "")
    if not client_phone:
        return APIResponse(success=False, message="请提供当事人手机号")

    # Find the client user
    result = await db.execute(s(UserModel).where(UserModel.phone == client_phone))
    client_user = result.scalar_one_or_none()

    doc = await document_service.get_document(db, document_id, current_user.id)

    if client_user:
        # Send in-platform notification
        db.add(Notification(
            user_id=client_user.id,
            type="DOCUMENT_SHARED",
            title=f"律师分享了文书给您",
            content=f"律师向您分享了文书「{doc.title}」，请登录查看。",
            related_type="document",
            related_id=document_id,
        ))
        msg = f"已发送给用户 {client_phone}"
    else:
        msg = f"用户 {client_phone} 未注册，请通知对方注册后查看"

    await db.flush()
    return APIResponse(data={"shared": True}, message=msg)


def _tiptap_to_docx(title: str, content: dict) -> bytes:
    """Convert TipTap JSON to Word .docx bytes."""
    try:
        from docx import Document as DocxDocument
        from docx.shared import Pt, Inches

        doc = DocxDocument()
        doc.add_heading(title, level=1)

        def walk_nodes(nodes, parent_doc):
            for node in nodes:
                t = node.get("type", "")
                text = ""
                if "content" in node and isinstance(node["content"], list):
                    text = "".join(
                        child.get("text", "")
                        for child in node["content"]
                        if isinstance(child, dict) and child.get("type") == "text"
                    )
                if t == "heading":
                    level = min(node.get("attrs", {}).get("level", 2), 5)
                    if text.strip():
                        parent_doc.add_heading(text.strip(), level=level)
                elif t == "paragraph":
                    if text.strip():
                        parent_doc.add_paragraph(text.strip())
                    else:
                        parent_doc.add_paragraph()
                elif t == "bulletList":
                    for item in node.get("content", []):
                        item_text = ""
                        if "content" in item and isinstance(item["content"], list):
                            for inner in item["content"]:
                                if inner.get("type") == "paragraph" and "content" in inner:
                                    item_text = "".join(c.get("text", "") for c in inner["content"] if c.get("type") == "text")
                        if item_text.strip():
                            parent_doc.add_paragraph(item_text.strip(), style="List Bullet")
                elif t == "orderedList":
                    for i, item in enumerate(node.get("content", []), 1):
                        item_text = ""
                        if "content" in item and isinstance(item["content"], list):
                            for inner in item["content"]:
                                if inner.get("type") == "paragraph" and "content" in inner:
                                    item_text = "".join(c.get("text", "") for c in inner["content"] if c.get("type") == "text")
                        if item_text.strip():
                            parent_doc.add_paragraph(f"{i}. {item_text.strip()}")

        walk_nodes(content.get("content", []), doc)
        buf = io.BytesIO()
        doc.save(buf)
        buf.seek(0)
        return buf.read()
    except ImportError:
        raise Exception("python-docx not installed")


# ==================== Compliance Check ====================

@router.post("/{document_id}/compliance-check", response_model=APIResponse[dict])
async def compliance_check(
    document_id: int,
    current_user: User = Depends(get_current_user),
    user: User = Depends(require_subscription("PRO")),
    db: AsyncSession = Depends(get_db),
):
    """Run compliance check on document terms."""
    result = await document_service.run_compliance_check(db, document_id, current_user.id)
    return APIResponse(data=result, message="合规检测完成")
