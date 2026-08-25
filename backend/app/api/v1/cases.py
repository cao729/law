"""Case lifecycle management API."""
from typing import Optional

from fastapi import APIRouter, Depends, Query, UploadFile
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_lawyer, get_current_lawyer_id, get_db
from app.models.user import User
from app.schemas.case import TimelineNodeCreate, TimelineNodeUpdate
from app.schemas.common import APIResponse
from app.services import case_service

router = APIRouter()


def _audit(action: str, target_type: str, target_id: int, detail: str, user: User, db: AsyncSession):
    """Quick audit log helper."""
    from app.models.audit import AuditLog
    db.add(AuditLog(
        operator_id=user.id, action=action, target_type=target_type,
        target_id=str(target_id), after_snapshot={"detail": detail[:500]},
    ))


@router.post("/", response_model=APIResponse[dict])
async def create_case(
    body: dict,
    lawyer_id: int = Depends(get_current_lawyer_id),
    current_user: User = Depends(get_current_lawyer),
    db: AsyncSession = Depends(get_db),
):
    """Create a new case with auto-generated timeline."""
    case = await case_service.create_case(
        db, lawyer_id=lawyer_id, **body
    )
    _audit("CREATE", "case", case.id, str(body), current_user, db)
    return APIResponse(data={"id": case.id, "case_name": case.case_name}, message="案件创建成功")


@router.get("/", response_model=APIResponse[dict])
async def list_cases(
    status: Optional[str] = None, keyword: Optional[str] = None,
    page: int = 1, page_size: int = 20,
    lawyer_id: int = Depends(get_current_lawyer_id),
    db: AsyncSession = Depends(get_db),
):
    """List cases for the current lawyer."""
    items, total = await case_service.list_cases(
        db, lawyer_id, status, keyword, page, page_size
    )
    return APIResponse(data={
        "items": [{"id": c.id, "case_name": c.case_name, "cause_of_action": c.cause_of_action,
                    "court": c.court, "status": c.status.value, "case_number": c.case_number,
                    "created_at": c.created_at.isoformat(), "updated_at": c.updated_at.isoformat()}
                  for c in items],
        "total": total, "page": page, "page_size": page_size,
    })


@router.get("/{case_id}", response_model=APIResponse[dict])
async def get_case(case_id: int,
                   lawyer_id: int = Depends(get_current_lawyer_id),
                   db: AsyncSession = Depends(get_db)):
    """Get case detail with timeline and files."""
    c = await case_service.get_case(db, case_id, lawyer_id)
    is_owner = (c.lawyer_id == lawyer_id)
    return APIResponse(data={
        "id": c.id, "case_name": c.case_name, "cause_of_action": c.cause_of_action,
        "client_name": c.client_name, "client_phone": c.client_phone,
        "opponent_name": c.opponent_name, "opponent_lawyer": c.opponent_lawyer,
        "opponent_firm": c.opponent_firm, "court": c.court, "case_number": c.case_number,
        "status": c.status.value, "judgment_date": str(c.judgment_date) if c.judgment_date else None,
        "notes": c.notes, "is_owner": is_owner,
        "timeline": [
            {"id": n.id, "node_type": n.node_type, "node_name": n.node_name,
             "scheduled_date": str(n.scheduled_date), "actual_date": str(n.actual_date) if n.actual_date else None,
             "is_auto_generated": n.is_auto_generated}
            for n in (c.timeline_nodes or [])
        ],
        "files": [
            {"id": f.id, "file_name": f.file_name, "file_size": f.file_size,
             "mime_type": f.mime_type, "permission": f.permission.value,
             "url": f.oss_key}
            for f in (c.files or [])
        ],
        "created_at": c.created_at.isoformat(),
    })


@router.put("/{case_id}", response_model=APIResponse[dict])
async def update_case(case_id: int, body: dict,
                      lawyer_id: int = Depends(get_current_lawyer_id),
                      current_user: User = Depends(get_current_lawyer),
                      db: AsyncSession = Depends(get_db)):
    c = await case_service.update_case(db, case_id, lawyer_id, **body)
    _audit("UPDATE", "case", case_id, str(body), current_user, db)
    return APIResponse(message="更新成功")


@router.delete("/{case_id}", response_model=APIResponse[dict])
async def delete_case(case_id: int,
                      lawyer_id: int = Depends(get_current_lawyer_id),
                      current_user: User = Depends(get_current_lawyer),
                      db: AsyncSession = Depends(get_db)):
    await case_service.delete_case(db, case_id, lawyer_id)
    _audit("DELETE", "case", case_id, "", current_user, db)
    return APIResponse(message="案件已删除")


@router.post("/{case_id}/timeline", response_model=APIResponse[dict])
async def create_timeline_node(case_id: int, body: TimelineNodeCreate,
                                lawyer_id: int = Depends(get_current_lawyer_id),
                                db: AsyncSession = Depends(get_db)):
    from datetime import date as d
    node = await case_service.create_timeline_node(
        db, case_id, lawyer_id,
        node_name=body.node_name,
        node_type=body.node_type,
        scheduled_date=d.fromisoformat(body.scheduled_date),
        actual_date=d.fromisoformat(body.actual_date) if body.actual_date else None,
    )
    return APIResponse(data={"id": node.id, "node_name": node.node_name}, message="节点已创建")


@router.put("/timeline/{node_id}", response_model=APIResponse[dict])
async def update_timeline_node(node_id: int, body: TimelineNodeUpdate,
                               lawyer_id: int = Depends(get_current_lawyer_id),
                               db: AsyncSession = Depends(get_db)):
    from datetime import date as d
    node = await case_service.update_timeline_node(
        db, node_id, lawyer_id,
        node_name=body.node_name,
        scheduled_date=d.fromisoformat(body.scheduled_date) if body.scheduled_date else None,
        actual_date=d.fromisoformat(body.actual_date) if body.actual_date else None,
    )
    return APIResponse(message="节点已更新")


@router.delete("/timeline/{node_id}", response_model=APIResponse[dict])
async def delete_timeline_node(node_id: int,
                                lawyer_id: int = Depends(get_current_lawyer_id),
                                db: AsyncSession = Depends(get_db)):
    await case_service.delete_timeline_node(db, node_id, lawyer_id)
    return APIResponse(message="节点已删除")


@router.get("/deadlines/upcoming", response_model=APIResponse[list])
async def upcoming_deadlines(
    lawyer_id: int = Depends(get_current_lawyer_id),
    db: AsyncSession = Depends(get_db),
):
    deadlines = await case_service.get_upcoming_deadlines(db, lawyer_id)
    return APIResponse(data=deadlines)


@router.post("/{case_id}/files", response_model=APIResponse[dict])
async def upload_file(case_id: int, body: dict,
                      lawyer_id: int = Depends(get_current_lawyer_id),
                      current_user: User = Depends(get_current_lawyer),
                      db: AsyncSession = Depends(get_db)):
    f = await case_service.upload_case_file(
        db, case_id, lawyer_id, user_id=current_user.id, **body
    )
    return APIResponse(data={"id": f.id, "file_name": f.file_name}, message="上传成功")


@router.post("/{case_id}/upload", response_model=APIResponse[dict])
async def upload_file_direct(
    case_id: int,
    file: UploadFile,
    lawyer_id: int = Depends(get_current_lawyer_id),
    current_user: User = Depends(get_current_lawyer),
    db: AsyncSession = Depends(get_db),
):
    """One-step file upload + save to case."""
    import os, uuid

    UPLOAD_DIR = os.path.join(os.path.dirname(__file__), "..", "..", "..", "uploads")
    os.makedirs(UPLOAD_DIR, exist_ok=True)

    ext = os.path.splitext(file.filename or "file")[1] or ".bin"
    filename = f"{uuid.uuid4().hex}{ext}"
    filepath = os.path.join(UPLOAD_DIR, filename)
    content = await file.read()
    with open(filepath, "wb") as f:
        f.write(content)

    f = await case_service.upload_case_file(
        db, case_id, lawyer_id,
        file_name=file.filename or "文件",
        oss_key=f"/uploads/{filename}",
        file_size=len(content),
        mime_type=(file.content_type or "application/octet-stream")[:64],
        user_id=current_user.id,
    )
    return APIResponse(data={"id": f.id, "file_name": f.file_name}, message="上传成功")


@router.delete("/{case_id}/files/{file_id}", response_model=APIResponse[dict])
async def delete_file(case_id: int, file_id: int,
                      lawyer_id: int = Depends(get_current_lawyer_id),
                      db: AsyncSession = Depends(get_db)):
    await case_service.delete_case_file(db, file_id, lawyer_id)
    return APIResponse(message="文件已删除")
