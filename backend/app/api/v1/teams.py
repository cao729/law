"""Team collaboration API — tasks, file permissions, discussions."""
from datetime import datetime, timezone
from typing import Optional
from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from app.api.deps import get_current_lawyer, get_db, require_subscription
from app.models.user import User
from app.models.task import Task, TaskStatus, CaseDiscussion
from app.models.lawyer import LawyerProfile
from app.schemas.common import APIResponse

router = APIRouter()


@router.post("/tasks", response_model=APIResponse[dict])
async def assign_task(body: dict, current_user: User = Depends(get_current_lawyer),
                      user: User = Depends(require_subscription("ENTERPRISE")),
                      db: AsyncSession = Depends(get_db)):
    """Assign a task to a team member."""
    task = Task(
        case_id=body["case_id"], assigner_id=current_user.id,
        assignee_id=body["assignee_id"], title=body["title"],
        description=body.get("description"), task_type=body.get("task_type", "OTHER"),
        status=TaskStatus.TODO,
    )
    if body.get("deadline"):
        from datetime import datetime
        task.deadline = datetime.fromisoformat(body["deadline"])
    db.add(task)
    await db.flush()

    # Notify assignee
    from app.models.notification import Notification
    db.add(Notification(
        user_id=body["assignee_id"],
        type="TASK_ASSIGNED",
        title=f"新任务指派：{task.title}",
        content=f"律师 #{current_user.id} 向您指派了任务「{task.title}」"
                 + (f"，截止 {body['deadline']}" if body.get('deadline') else '')
                 + (f"。备注：{body['description']}" if body.get('description') else ''),
        related_type="task",
        related_id=task.id,
    ))

    return APIResponse(data={"id": task.id, "title": task.title}, message="任务已指派，已通知对方")


@router.get("/tasks", response_model=APIResponse[dict])
async def list_tasks(case_id: Optional[int] = None, assignee_id: Optional[int] = None,
                     status: Optional[str] = None,
                     current_user: User = Depends(get_current_lawyer),
                     db: AsyncSession = Depends(get_db)):
    query = select(Task).where(
        (Task.assigner_id == current_user.id) | (Task.assignee_id == current_user.id)
    )
    if case_id: query = query.where(Task.case_id == case_id)
    if assignee_id: query = query.where(Task.assignee_id == assignee_id)
    if status: query = query.where(Task.status == status)
    query = query.order_by(Task.created_at.desc())
    result = await db.execute(query)
    tasks = result.scalars().all()
    # Enrich with user names
    all_uids = set()
    for t in tasks:
        all_uids.add(t.assigner_id)
        all_uids.add(t.assignee_id)
    names = {}
    if all_uids:
        from app.models.user import User as UserModel
        users_res = await db.execute(
            select(UserModel.id, UserModel.phone).where(UserModel.id.in_(all_uids))
        )
        for u in users_res:
            lp_res = await db.execute(
                select(LawyerProfile.real_name).where(LawyerProfile.user_id == u.id).limit(1)
            )
            lp_name = lp_res.scalar_one_or_none()
            names[u.id] = lp_name or u.phone or f'用户{u.id}'

    return APIResponse(data={
        "items": [{"id": t.id, "case_id": t.case_id, "title": t.title,
                    "assigner_id": t.assigner_id, "assignee_id": t.assignee_id,
                    "assigner_name": names.get(t.assigner_id, f'用户{t.assigner_id}'),
                    "assignee_name": names.get(t.assignee_id, f'用户{t.assignee_id}'),
                    "description": t.description,
                    "status": t.status.value,
                    "deadline": t.deadline.isoformat() if t.deadline else None}
                  for t in tasks]
    })


@router.put("/tasks/{task_id}/status", response_model=APIResponse[dict])
async def update_task_status(task_id: int, body: dict,
                             current_user: User = Depends(get_current_lawyer),
                             db: AsyncSession = Depends(get_db)):
    t = await db.get(Task, task_id)
    if not t: return APIResponse(success=False, message="任务不存在")
    old_status = t.status
    t.status = body["status"]
    if body["status"] == "DONE" and old_status != "DONE":
        t.completed_at = datetime.now(timezone.utc)

    # Notify when task is submitted (SUBMITTED) — assignee → assigner
    if body["status"] == "SUBMITTED":
        from app.models.notification import Notification
        note = body.get('note', '')
        # Store submission details on task
        t.description = (t.description or '') + f"\n\n[提交内容] {note}"
        db.add(Notification(
            user_id=t.assigner_id,
            type="TASK_SUBMITTED",
            title=f"任务已提交审核：{t.title}",
            content=f"律师 #{current_user.id} 已提交任务「{t.title}」等待您审核。"
                     + (f"备注：{note}" if note else ''),
            related_type="task",
            related_id=t.id,
            extra_data={"note": note, "submitted_by": current_user.id},
        ))

    # Notify when task is marked DONE — assigner → assignee
    if body["status"] == "DONE" and old_status != "DONE":
        from app.models.notification import Notification
        db.add(Notification(
            user_id=t.assignee_id,
            type="TASK_APPROVED",
            title=f"任务审核通过：{t.title}",
            content=f"律师 #{current_user.id} 已确认任务「{t.title}」完成。",
            related_type="task",
            related_id=t.id,
        ))

    await db.flush()
    return APIResponse(message="状态已更新")


async def _require_firm_team(current_user: User, db: AsyncSession) -> None:
    """Raise ForbiddenException if the lawyer is not FIRM_TEAM."""
    from app.core.exceptions import ForbiddenException
    row = await db.execute(
        select(LawyerProfile.lawyer_type).where(LawyerProfile.user_id == current_user.id).limit(1)
    )
    lawyer_type = row.scalar_one_or_none()
    if not lawyer_type or getattr(lawyer_type, 'value', str(lawyer_type)) != 'FIRM_TEAM':
        raise ForbiddenException("内部讨论仅限律所团队使用，个体律师不可用")


@router.post("/discussions", response_model=APIResponse[dict])
async def add_discussion(body: dict, current_user: User = Depends(get_current_lawyer),
                         db: AsyncSession = Depends(get_db)):
    await _require_firm_team(current_user, db)
    case_id = body.get("case_id") or None
    d = CaseDiscussion(case_id=case_id, user_id=current_user.id,
                       content=body["content"], mentioned_user_ids=body.get("mentioned_user_ids"))
    db.add(d)
    await db.flush()
    return APIResponse(data={"id": d.id}, message="已发送")


@router.get("/discussions", response_model=APIResponse[dict])
async def list_discussions(case_id: Optional[int] = Query(default=None),
                           current_user: User = Depends(get_current_lawyer),
                           db: AsyncSession = Depends(get_db)):
    await _require_firm_team(current_user, db)
    from sqlalchemy import select as s
    query = s(CaseDiscussion).where(CaseDiscussion.is_hidden == False)
    if case_id is not None:
        query = query.where(CaseDiscussion.case_id == case_id)
    result = await db.execute(
        query.order_by(CaseDiscussion.created_at)
    )
    items = result.scalars().all()
    # Enrich with user names
    uids = list(set(d.user_id for d in items))
    names = {}
    if uids:
        from app.models.user import User as UserModel
        users_res = await db.execute(
            select(UserModel.id, UserModel.phone).where(UserModel.id.in_(uids))
        )
        for u in users_res:
            # Try to get lawyer real name
            lp_res = await db.execute(
                select(LawyerProfile.real_name).where(LawyerProfile.user_id == u.id).limit(1)
            )
            lp_name = lp_res.scalar_one_or_none()
            names[u.id] = lp_name or u.phone or f'用户{u.id}'

    return APIResponse(data={
        "items": [{"id": d.id, "user_id": d.user_id,
                    "user_name": names.get(d.user_id, f'用户{d.user_id}'),
                    "content": d.content,
                    "created_at": d.created_at.isoformat()} for d in items]
    })
