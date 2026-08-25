"""Case lifecycle management — CRUD, timeline, deadlines, file management."""
from datetime import date, datetime, timedelta

from sqlalchemy import select, func, and_
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.core.exceptions import BadRequestException, NotFoundException, ForbiddenException
from app.models.case import Case, CaseStatus, CaseTimelineNode, CaseFile, FilePermission
from app.models.lawyer import LawyerProfile

# Chinese statutory holidays (simplified — production needs a complete holiday DB)
CHINESE_HOLIDAYS_2024 = {
    date(2024, 1, 1), date(2024, 2, 10), date(2024, 2, 11), date(2024, 2, 12),
    date(2024, 4, 4), date(2024, 5, 1), date(2024, 6, 10), date(2024, 9, 17),
    date(2024, 10, 1), date(2024, 10, 2), date(2024, 10, 3),
}


def _next_business_day(d: date) -> date:
    """Return the next business day after d (skip weekends and holidays)."""
    d = d + timedelta(days=1)
    while d.weekday() >= 5 or d in CHINESE_HOLIDAYS_2024:
        d = d + timedelta(days=1)
    return d


def _compute_timeline(case: Case, filing_date: date | None = None) -> list[dict]:
    """Compute procedural timeline nodes based on case cause_of_action."""
    nodes = []
    base = filing_date or date.today()

    # Standard civil procedure timeline
    nodes.append({"node_type": "FILING", "node_name": "立案", "scheduled_date": base, "sort": 1})
    nodes.append({"node_type": "EVIDENCE_DEADLINE", "node_name": "举证期截止",
                   "scheduled_date": base + timedelta(days=30), "sort": 2})
    nodes.append({"node_type": "EXCHANGE", "node_name": "证据交换",
                   "scheduled_date": base + timedelta(days=25), "sort": 3})
    nodes.append({"node_type": "HEARING", "node_name": "开庭",
                   "scheduled_date": base + timedelta(days=60), "sort": 4})
    nodes.append({"node_type": "JUDGMENT", "node_name": "判决",
                   "scheduled_date": base + timedelta(days=120), "sort": 5})

    if case.judgment_date:
        appeal_deadline = _next_business_day(case.judgment_date + timedelta(days=15))
        nodes.append({"node_type": "APPEAL_DEADLINE", "node_name": "上诉期截止",
                       "scheduled_date": appeal_deadline, "sort": 6})

    return nodes


# ==================== Helpers ====================


async def _get_user_id_from_profile(db: AsyncSession, profile_id: int) -> int | None:
    """Get users.id from lawyer_profiles.id."""
    from sqlalchemy import select as sel
    row = await db.execute(
        sel(LawyerProfile.user_id).where(LawyerProfile.id == profile_id).limit(1)
    )
    return row.scalar_one_or_none()


async def _is_assigned_to_case(db: AsyncSession, case_id: int, user_id: int) -> bool:
    """Check if the user has been assigned any task in this case."""
    from sqlalchemy import select as sel
    from app.models.task import Task as TaskModel
    row = await db.execute(
        sel(TaskModel.id).where(
            TaskModel.case_id == case_id,
            TaskModel.assignee_id == user_id,
        ).limit(1)
    )
    return row.scalar_one_or_none() is not None


def _require_case_owner(case: Case, lawyer_id: int) -> None:
    """Raise ForbiddenException unless the lawyer is the case owner."""
    if case.lawyer_id != lawyer_id:
        raise ForbiddenException("仅案件负责人可执行此操作")


# ==================== Case CRUD ====================


async def create_case(
    db: AsyncSession,
    lawyer_id: int,
    case_name: str,
    cause_of_action: str | None = None,
    client_name: str | None = None,
    client_phone: str | None = None,
    opponent_name: str | None = None,
    opponent_lawyer: str | None = None,
    opponent_firm: str | None = None,
    court: str | None = None,
    case_number: str | None = None,
    notes: str | None = None,
) -> Case:
    """Create a new case and auto-generate timeline nodes."""
    case = Case(
        lawyer_id=lawyer_id,
        case_name=case_name,
        cause_of_action=cause_of_action,
        client_name=client_name,
        client_phone=client_phone,
        opponent_name=opponent_name,
        opponent_lawyer=opponent_lawyer,
        opponent_firm=opponent_firm,
        court=court,
        case_number=case_number,
        notes=notes,
        status=CaseStatus.ACTIVE,
    )
    db.add(case)
    await db.flush()

    # Auto-generate timeline
    for node_data in _compute_timeline(case):
        node = CaseTimelineNode(
            case_id=case.id,
            node_type=node_data["node_type"],
            node_name=node_data["node_name"],
            scheduled_date=node_data["scheduled_date"],
            is_auto_generated=True,
            sort_order=node_data["sort"],
        )
        db.add(node)

    await db.flush()
    return case


async def get_case(db: AsyncSession, case_id: int, lawyer_id: int) -> Case:
    """Get a case by ID — owner or task assignee can read."""
    result = await db.execute(
        select(Case)
        .options(
            selectinload(Case.timeline_nodes),
            selectinload(Case.files),
        )
        .where(Case.id == case_id)
    )
    case = result.scalar_one_or_none()
    if case is None:
        raise NotFoundException("案件不存在")
    if case.lawyer_id != lawyer_id:
        user_id = await _get_user_id_from_profile(db, lawyer_id)
        if user_id is None or not await _is_assigned_to_case(db, case_id, user_id):
            raise ForbiddenException("无权访问该案件")
    return case


async def list_cases(
    db: AsyncSession,
    lawyer_id: int,
    status: str | None = None,
    keyword: str | None = None,
    page: int = 1,
    page_size: int = 20,
) -> tuple[list[Case], int]:
    """List cases visible to a lawyer — own cases + cases with assigned tasks."""
    from sqlalchemy import select as sel
    from app.models.task import Task as TaskModel

    user_id = await _get_user_id_from_profile(db, lawyer_id)

    # Subquery: cases where this user is a task assignee
    if user_id:
        assigned_case_ids = (
            sel(TaskModel.case_id)
            .where(TaskModel.assignee_id == user_id)
            .distinct()
        )
        query = select(Case).where(
            (Case.lawyer_id == lawyer_id)
            | Case.id.in_(assigned_case_ids)
        )
    else:
        query = select(Case).where(Case.lawyer_id == lawyer_id)
    if status:
        query = query.where(Case.status == status)
    if keyword:
        pattern = f"%{keyword}%"
        query = query.where(
            Case.case_name.like(pattern) | Case.case_number.like(pattern)
        )

    count_q = select(func.count()).select_from(query.subquery())
    total = (await db.execute(count_q)).scalar() or 0

    query = query.order_by(Case.updated_at.desc())
    query = query.offset((page - 1) * page_size).limit(page_size)
    result = await db.execute(query)
    return list(result.scalars().all()), total


async def update_case(
    db: AsyncSession,
    case_id: int,
    lawyer_id: int,
    **kwargs,
) -> Case:
    """Update case fields — owner only."""
    case = await get_case(db, case_id, lawyer_id)
    _require_case_owner(case, lawyer_id)
    allowed = [
        "case_name", "cause_of_action", "client_name", "client_phone",
        "opponent_name", "opponent_lawyer", "opponent_firm", "court",
        "case_number", "status", "judgment_date", "notes",
    ]
    for key in allowed:
        if key in kwargs and kwargs[key] is not None:
            setattr(case, key, kwargs[key])
    await db.flush()
    return case


async def delete_case(db: AsyncSession, case_id: int, lawyer_id: int) -> None:
    """Delete a case — owner only."""
    case = await get_case(db, case_id, lawyer_id)
    _require_case_owner(case, lawyer_id)
    await db.delete(case)
    await db.flush()


# ==================== Timeline ====================

# Sort priority for known procedural node types (custom nodes go last)
_NODE_TYPE_PRIORITY: dict[str, int] = {
    "FILING": 100,
    "EVIDENCE_DEADLINE": 200,
    "EXCHANGE": 300,
    "HEARING": 400,
    "JUDGMENT": 500,
    "APPEAL_DEADLINE": 600,
}


async def create_timeline_node(
    db: AsyncSession,
    case_id: int,
    lawyer_id: int,
    node_name: str,
    scheduled_date: date,
    node_type: str = "CUSTOM",
    actual_date: date | None = None,
) -> CaseTimelineNode:
    """Manually add a timeline node to a case.

    - Known procedural types (FILING, HEARING, …) are inserted at the
      correct position among existing nodes and subsequent sort orders
      are shifted.
    - CUSTOM nodes are appended at the end.
    """
    case = await get_case(db, case_id, lawyer_id)
    _require_case_owner(case, lawyer_id)

    from sqlalchemy import select as sel, func as f

    # Fetch existing nodes ordered by sort_order
    existing = (
        await db.execute(
            sel(CaseTimelineNode)
            .where(CaseTimelineNode.case_id == case_id)
            .order_by(CaseTimelineNode.sort_order)
        )
    ).scalars().all()

    if node_type != "CUSTOM" and node_type in _NODE_TYPE_PRIORITY:
        priority = _NODE_TYPE_PRIORITY[node_type]
        # Find insertion point: after last node with priority <= our priority
        insert_pos = 0
        for n in existing:
            n_priority = _NODE_TYPE_PRIORITY.get(n.node_type, 999)
            if n_priority <= priority:
                insert_pos = n.sort_order
        # Shift subsequent nodes
        for n in existing:
            if n.sort_order > insert_pos:
                n.sort_order += 1
        sort_order = insert_pos + 1
    else:
        sort_order = (max((n.sort_order for n in existing), default=0) + 1)

    node = CaseTimelineNode(
        case_id=case_id,
        node_type=node_type,
        node_name=node_name,
        scheduled_date=scheduled_date,
        actual_date=actual_date,
        is_auto_generated=False,
        sort_order=sort_order,
    )
    db.add(node)
    await db.flush()
    return node


async def update_timeline_node(
    db: AsyncSession,
    node_id: int,
    lawyer_id: int,
    node_name: str | None = None,
    scheduled_date: date | None = None,
    actual_date: date | None = None,
) -> CaseTimelineNode:
    """Update a timeline node and recalculate subsequent nodes."""
    node = await db.get(CaseTimelineNode, node_id)
    if node is None:
        raise NotFoundException("节点不存在")

    case = await get_case(db, node.case_id, lawyer_id)
    _require_case_owner(case, lawyer_id)

    if node_name:
        node.node_name = node_name
    if scheduled_date:
        delta = scheduled_date - node.scheduled_date
        node.scheduled_date = scheduled_date
        # Shift subsequent nodes
        subsequent = await db.execute(
            select(CaseTimelineNode)
            .where(
                CaseTimelineNode.case_id == case.id,
                CaseTimelineNode.sort_order > node.sort_order,
            )
        )
        for sub in subsequent.scalars().all():
            sub.scheduled_date = sub.scheduled_date + delta
    if actual_date is not None:
        node.actual_date = actual_date

    await db.flush()
    return node


async def delete_timeline_node(
    db: AsyncSession,
    node_id: int,
    lawyer_id: int,
) -> None:
    """Delete a timeline node — owner only."""
    node = await db.get(CaseTimelineNode, node_id)
    if node is None:
        raise NotFoundException("节点不存在")

    case = await get_case(db, node.case_id, lawyer_id)
    _require_case_owner(case, lawyer_id)

    # Re-sort remaining nodes
    remaining = (
        await db.execute(
            select(CaseTimelineNode)
            .where(
                CaseTimelineNode.case_id == case.id,
                CaseTimelineNode.id != node_id,
            )
            .order_by(CaseTimelineNode.sort_order)
        )
    ).scalars().all()
    for i, n in enumerate(remaining, start=1):
        n.sort_order = i

    await db.delete(node)
    await db.flush()


async def get_upcoming_deadlines(
    db: AsyncSession,
    lawyer_id: int,
    within_days: int = 7,
) -> list[dict]:
    """Get upcoming deadlines visible to a lawyer within N days."""
    from sqlalchemy import select as sel
    from app.models.task import Task as TaskModel

    user_id = await _get_user_id_from_profile(db, lawyer_id)

    cutoff = date.today() + timedelta(days=within_days)

    if user_id:
        assigned_case_ids = (
            sel(TaskModel.case_id)
            .where(TaskModel.assignee_id == user_id)
            .distinct()
        )
        result = await db.execute(
            select(CaseTimelineNode, Case.case_name)
            .join(Case, Case.id == CaseTimelineNode.case_id)
            .where(
                (Case.lawyer_id == lawyer_id) | Case.id.in_(assigned_case_ids),
                Case.status == CaseStatus.ACTIVE,
                CaseTimelineNode.scheduled_date.between(date.today(), cutoff),
                CaseTimelineNode.actual_date.is_(None),
            )
            .order_by(CaseTimelineNode.scheduled_date)
        )
    else:
        result = await db.execute(
            select(CaseTimelineNode, Case.case_name)
            .join(Case, Case.id == CaseTimelineNode.case_id)
            .where(
                Case.lawyer_id == lawyer_id,
                Case.status == CaseStatus.ACTIVE,
                CaseTimelineNode.scheduled_date.between(date.today(), cutoff),
                CaseTimelineNode.actual_date.is_(None),
            )
            .order_by(CaseTimelineNode.scheduled_date)
        )
    deadlines = []
    for node, case_name in result:
        days_left = (node.scheduled_date - date.today()).days
        deadlines.append({
            "id": node.id,
            "case_id": node.case_id,
            "case_name": case_name,
            "node_name": node.node_name,
            "scheduled_date": str(node.scheduled_date),
            "days_left": days_left,
            "urgent": days_left <= 1,
        })
    return deadlines


# ==================== File Management ====================


async def upload_case_file(
    db: AsyncSession,
    case_id: int,
    lawyer_id: int,
    file_name: str,
    oss_key: str,
    file_size: int,
    mime_type: str = "application/octet-stream",
    permission: str = "OWNER",
    user_id: int = 0,
) -> CaseFile:
    """Upload a file to a case — owner only."""
    case = await get_case(db, case_id, lawyer_id)
    _require_case_owner(case, lawyer_id)
    f = CaseFile(
        case_id=case.id,
        file_name=file_name,
        oss_key=oss_key,
        file_size=file_size,
        mime_type=mime_type,
        permission=FilePermission[permission],
        uploaded_by=user_id or lawyer_id,
    )
    db.add(f)
    await db.flush()
    return f


async def delete_case_file(db: AsyncSession, file_id: int, lawyer_id: int) -> None:
    """Delete a case file — owner only."""
    f = await db.get(CaseFile, file_id)
    if f is None:
        raise NotFoundException("文件不存在")
    case = await get_case(db, f.case_id, lawyer_id)
    _require_case_owner(case, lawyer_id)
    await db.delete(f)
    await db.flush()
