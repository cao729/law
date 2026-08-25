"""Rating and reputation API."""
from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession
from app.api.deps import get_current_user, get_db
from app.models.user import User
from app.schemas.common import APIResponse
from app.services import review_service

router = APIRouter()


@router.post("/", response_model=APIResponse[dict])
async def create_review(body: dict, current_user: User = Depends(get_current_user),
                        db: AsyncSession = Depends(get_db)):
    r = await review_service.create_review(db, current_user.id, **body)
    return APIResponse(data={"id": r.id}, message="评价成功")


@router.get("/lawyers/{lawyer_id}", response_model=APIResponse[dict])
async def get_lawyer_reviews(lawyer_id: int, page: int = 1, page_size: int = 20,
                             db: AsyncSession = Depends(get_db)):
    reviews, stats = await review_service.get_lawyer_reviews(db, lawyer_id, page, page_size)
    return APIResponse(data={"reviews": reviews, "stats": stats})


@router.get("/lawyers/{lawyer_id}/tags", response_model=APIResponse[list])
async def get_lawyer_tags(lawyer_id: int, db: AsyncSession = Depends(get_db)):
    tags = await review_service.get_lawyer_tags(db, lawyer_id)
    if not tags:
        # Auto-generate tags if none exist
        await review_service.recalculate_tags(db, lawyer_id)
        await db.flush()
        tags = await review_service.get_lawyer_tags(db, lawyer_id)
    return APIResponse(data=[{"tag_name": t.tag_name, "category": t.tag_category, "score": t.score} for t in tags])
