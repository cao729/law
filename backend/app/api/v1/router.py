"""Aggregate all v1 API routers."""
from fastapi import APIRouter

from app.api.v1.auth import router as auth_router
from app.api.v1.users import router as users_router
from app.api.v1.lawyers import router as lawyers_router
from app.api.v1.knowledge import router as knowledge_router
from app.api.v1.documents import router as documents_router
from app.api.v1.notifications import router as notifications_router
from app.api.v1.ws import router as ws_router
from app.api.v1.cases import router as cases_router
from app.api.v1.teams import router as teams_router
from app.api.v1.consultation import router as consultation_router
from app.api.v1.orders import router as orders_router
from app.api.v1.reviews import router as reviews_router
from app.api.v1.analytics import router as analytics_router
from app.api.v1.admin import router as admin_router
from app.api.v1.compliance import router as compliance_router

api_v1_router = APIRouter()

# Phase 1
api_v1_router.include_router(auth_router, prefix="/auth", tags=["Auth"])
api_v1_router.include_router(users_router, prefix="/users", tags=["Users"])

# Phase 2
api_v1_router.include_router(lawyers_router, prefix="/lawyers", tags=["Lawyers"])
api_v1_router.include_router(knowledge_router, prefix="/knowledge", tags=["Knowledge"])
api_v1_router.include_router(documents_router, prefix="/documents", tags=["Documents"])
api_v1_router.include_router(notifications_router, prefix="/notifications", tags=["Notifications"])

# Phase 3
api_v1_router.include_router(cases_router, prefix="/cases", tags=["Cases"])
api_v1_router.include_router(teams_router, prefix="/teams", tags=["Teams"])
api_v1_router.include_router(consultation_router, prefix="/consultation", tags=["Consultation"])
api_v1_router.include_router(orders_router, prefix="/orders", tags=["Orders"])
api_v1_router.include_router(reviews_router, prefix="/reviews", tags=["Reviews"])

# Phase 4
api_v1_router.include_router(analytics_router, prefix="/analytics", tags=["Analytics"])
api_v1_router.include_router(admin_router, prefix="/admin", tags=["Admin"])
api_v1_router.include_router(compliance_router, prefix="/compliance", tags=["Compliance"])

# WebSocket
api_v1_router.include_router(ws_router, tags=["WebSocket"])
