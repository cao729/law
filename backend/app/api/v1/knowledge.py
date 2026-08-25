"""Knowledge base search API — regulations, case laws, AI semantic search."""
from typing import Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_db
from app.schemas.common import APIResponse, PaginatedResponse
from app.services import knowledge_service

router = APIRouter()


# ==================== Regulations ====================

@router.get("/regulations/categories", response_model=APIResponse[list[str]])
async def get_categories(db: AsyncSession = Depends(get_db)):
    """Get all regulation categories for filter dropdown."""
    cats = await knowledge_service.get_regulation_categories(db)
    return APIResponse(data=cats)


@router.get("/regulations", response_model=APIResponse[dict])
async def search_regulations(
    keyword: str = Query(default="", max_length=200, description="搜索关键词"),
    category: Optional[str] = Query(default=None, description="法规分类"),
    authority: Optional[str] = Query(default=None, description="发布机关"),
    status: str = Query(default="CURRENT", description="状态: CURRENT/AMENDED/REPEALED"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
):
    """Full-text search for regulations with filters."""
    items, total = await knowledge_service.search_regulations(
        db, keyword, category, authority, status, page, page_size
    )
    return APIResponse(data={
        "items": [
            {
                "id": r.id,
                "title": r.title,
                "issuing_authority": r.issuing_authority,
                "publish_date": str(r.publish_date) if r.publish_date else None,
                "effective_date": str(r.effective_date) if r.effective_date else None,
                "category": r.category,
                "status": r.status,
                "snippet": (r.content or "")[:200],
            }
            for r in items
        ],
        "total": total,
        "page": page,
        "page_size": page_size,
    })


@router.get("/regulations/{regulation_id}", response_model=APIResponse[dict])
async def get_regulation_detail(regulation_id: int, db: AsyncSession = Depends(get_db)):
    """Get full regulation text by ID."""
    r = await db.get(knowledge_service.Regulation, regulation_id)
    if r is None:
        from app.core.exceptions import NotFoundException
        raise NotFoundException("法规不存在")
    return APIResponse(data={
        "id": r.id, "title": r.title, "issuing_authority": r.issuing_authority,
        "document_number": r.document_number,
        "publish_date": str(r.publish_date) if r.publish_date else None,
        "effective_date": str(r.effective_date) if r.effective_date else None,
        "category": r.category, "content": r.content, "status": r.status,
        "source_url": r.source_url,
    })


# ==================== Case Laws ====================

@router.get("/cases", response_model=APIResponse[dict])
async def search_case_laws(
    keyword: str = Query(default="", max_length=200),
    cause_of_action: Optional[str] = Query(default=None),
    court_level: Optional[str] = Query(default=None),
    province: Optional[str] = Query(default=None),
    year: Optional[int] = Query(default=None),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    db: AsyncSession = Depends(get_db),
):
    """Full-text search for case laws with multi-dimensional filters."""
    items, total = await knowledge_service.search_case_laws(
        db, keyword, cause_of_action, court_level, province, year, page, page_size
    )
    return APIResponse(data={
        "items": [
            {
                "id": c.id, "title": c.title, "court": c.court,
                "court_level": c.court_level, "case_number": c.case_number,
                "cause_of_action": c.cause_of_action,
                "judgment_date": str(c.judgment_date) if c.judgment_date else None,
                "province": c.province, "year": c.year,
                "is_guiding": c.is_guiding,
                "snippet": (c.content or "")[:200] + "...",
            }
            for c in items
        ],
        "total": total, "page": page, "page_size": page_size,
    })


@router.get("/cases/causes", response_model=APIResponse[list[str]])
async def get_causes(db: AsyncSession = Depends(get_db)):
    """Get all case causes of action for filter dropdown."""
    causes = await knowledge_service.get_cause_of_actions(db)
    return APIResponse(data=causes)


@router.get("/cases/{case_id}", response_model=APIResponse[dict])
async def get_case_detail(case_id: int, db: AsyncSession = Depends(get_db)):
    """Get full case law detail."""
    detail = await knowledge_service.get_case_law_detail(db, case_id)
    return APIResponse(data=detail)


# ==================== AI Semantic Search ====================

@router.post("/semantic-search", response_model=APIResponse[dict])
async def semantic_search(
    description: dict,
    db: AsyncSession = Depends(get_db),
):
    """AI semantic search: describe a case and find similar cases."""
    text = description.get("text", "")
    results = await knowledge_service.semantic_search_cases(db, text)
    return APIResponse(data={"results": results, "count": len(results)})


@router.post("/ai-chat", response_model=APIResponse[dict])
async def ai_chat(body: dict, db: AsyncSession = Depends(get_db)):
    """AI legal assistant — Dify AI + local case search + lawyer recommendation."""
    import httpx
    from app.config import get_settings
    settings = get_settings()

    question = body.get("question", "")
    if not question:
        return APIResponse(success=False, message="请输入问题")

    # 1. Local search: relevant cases & regulations
    cases, _ = await knowledge_service.search_case_laws(db, question, None, None, None, None, 1, 3)
    regs, _ = await knowledge_service.search_regulations(db, question, None, "CURRENT", 1, 2)

    case_items = [{"title": c.title, "court": c.court or "", "snippet": (c.content or "")[:150]} for c in cases]
    reg_items = [{"title": r.title, "authority": r.issuing_authority or ""} for r in regs]

    # 2. Lawyer recommendation based on keywords
    lawyer_keywords = {
        "劳动": "劳动仲裁", "合同": "合同纠纷", "离婚": "婚姻家事", "婚姻": "婚姻家事",
        "刑事": "刑事辩护", "犯罪": "刑事辩护", "公司": "公司法务", "股权": "公司法务",
        "知识产权": "知识产权", "专利": "知识产权", "商标": "知识产权",
        "交通": "交通事故", "事故": "交通事故", "医疗": "医疗纠纷",
        "房产": "房产纠纷", "房屋": "房产纠纷",
    }
    specialty = None
    for kw, sp in lawyer_keywords.items():
        if kw in question:
            specialty = sp
            break

    lawyers = []
    if specialty:
        from app.models.lawyer import LawyerProfile, VerifyStatus as Vs
        from sqlalchemy import select as s
        from sqlalchemy.orm import selectinload
        lr = await db.execute(
            s(LawyerProfile).options(selectinload(LawyerProfile.firm))
            .where(LawyerProfile.specialties.contains(specialty), LawyerProfile.verify_status == Vs.APPROVED)
            .limit(3)
        )
        for lp in lr.scalars().all():
            lawyers.append({
                "id": lp.id, "real_name": lp.real_name,
                "specialties": lp.specialties,
                "practice_years": lp.practice_years,
                "firm_name": lp.firm.name if lp.firm else None,
                "verify_status": lp.verify_status.value,
            })

    # 3. Dify AI response (uses separate key for chat)
    dify_reply = ""
    chat_key = settings.DIFY_LEGAL_ASSISTANT_API_KEY
    if chat_key:
        try:
            async with httpx.AsyncClient(timeout=60) as client:
                resp = await client.post(
                    f"{settings.DIFY_API_URL}/chat-messages",
                    headers={"Authorization": f"Bearer {chat_key}", "Content-Type": "application/json"},
                    json={"inputs": {}, "query": question, "response_mode": "blocking",
                          "user": body.get("user", "anonymous"), "conversation_id": body.get("conversation_id", "")},
                )
                if resp.status_code == 200:
                    data = resp.json()
                    dify_reply = data.get("answer", "") or data.get("data", {}).get("outputs", {}).get("text", "")
        except Exception:
            pass

    return APIResponse(data={
        "reply": dify_reply or build_fallback_reply(question),
        "source": "dify" if dify_reply else "local",
        "cases": case_items,
        "regulations": reg_items,
        "lawyers": lawyers,
    })


@router.get("/law-updates/check", response_model=APIResponse[dict])
async def check_law_updates(
    db: AsyncSession = Depends(get_db),
):
    """Check recent regulations against all active cases and notify affected lawyers."""
    from datetime import datetime, timedelta, timezone
    from app.models.knowledge import Regulation
    from app.models.case import Case, CaseStatus
    from app.models.lawyer import LawyerProfile
    from app.models.notification import Notification
    from sqlalchemy import select as s

    # Get regulations from last 7 days
    week_ago = datetime.now(timezone.utc) - timedelta(days=7)
    regs_result = await db.execute(
        s(Regulation).where(Regulation.created_at >= week_ago).limit(20)
    )
    recent_regs = regs_result.scalars().all()

    if not recent_regs:
        # Check all regulations for demo
        regs_result = await db.execute(s(Regulation).limit(5))
        recent_regs = regs_result.scalars().all()

    notified = 0
    for reg in recent_regs[:5]:
        # Find active cases with matching cause_of_action
        cases_result = await db.execute(
            s(Case).where(
                Case.status == CaseStatus.ACTIVE,
                Case.cause_of_action.ilike(f"%{reg.category}%") if reg.category else False,
            ).limit(10)
        )
        active_cases = cases_result.scalars().all()

        if not active_cases:
            # If no direct match, notify all lawyers with active cases
            cases_result = await db.execute(
                s(Case).where(Case.status == CaseStatus.ACTIVE).limit(10)
            )
            active_cases = cases_result.scalars().all()

        seen_lawyers = set()
        for case in active_cases:
            if case.lawyer_id in seen_lawyers:
                continue
            seen_lawyers.add(case.lawyer_id)

            # Get user_id from lawyer_profile
            lp = await db.get(LawyerProfile, case.lawyer_id)
            if lp:
                db.add(Notification(
                    user_id=lp.user_id,
                    type="LAW_UPDATE",
                    title=f"法规更新提醒：{reg.title}",
                    content=f"新法规「{reg.title}」（{reg.category}）已发布，可能影响您的案件「{case.case_name}」。请及时查阅。",
                    related_type="regulation",
                    related_id=reg.id,
                ))
                notified += 1

    await db.flush()
    return APIResponse(data={"notified_lawyers": notified}, message=f"已通知 {notified} 位律师")


def build_fallback_reply(question: str) -> str:
    """Build a basic reply when Dify is unavailable."""
    keywords = {
        "劳动": "根据《劳动合同法》相关规定，建议您收集劳动合同、工资单等证据，向当地劳动仲裁委员会申请仲裁。",
        "离婚": "根据《民法典》婚姻家庭编，离婚时夫妻共同财产应当平等分割。建议协商处理，协商不成可向法院提起诉讼。",
        "借贷": "根据《民法典》及相关司法解释，民间借贷纠纷应注意诉讼时效（3年），建议保留借条、转账记录等证据。",
        "事故": "交通事故赔偿包括医疗费、误工费、护理费等。建议先报警处理，保留事故认定书和医疗记录。",
    }
    for kw, reply in keywords.items():
        if kw in question:
            return f"根据相关法律法规：{reply}\n\n⚠️ 以上仅供参考，建议咨询专业律师获取针对性法律意见。"
    return "您的问题已收到。建议咨询专业律师获取针对性法律意见，或前往「找律师」页面预约咨询。"
