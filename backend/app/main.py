"""FastAPI application factory — LawCloud API."""
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.api.v1.router import api_v1_router
from app.config import get_settings
from app.core.exceptions import AppException, app_exception_handler

settings = get_settings()
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application startup and shutdown events."""
    # Startup
    # 自动创建数据库表（仅首次运行时建表，已有表则跳过）
    from app.models import Base
    from app.core.database import engine
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    from app.core.redis import redis_client
    try:
        await redis_client.ping()
        app.state.redis_available = True
    except Exception as exc:
        app.state.redis_available = False
        logger.warning("Redis unavailable during startup: %s", exc)
    yield
    # Shutdown
    await redis_client.close()


def create_app() -> FastAPI:
    """Create and configure the FastAPI application."""
    app = FastAPI(
        title=settings.APP_NAME,
        version=settings.APP_VERSION,
        debug=settings.DEBUG,
        lifespan=lifespan,
    )

    # CORS
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.CORS_ORIGINS,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    # Exception handlers
    app.add_exception_handler(AppException, app_exception_handler)

    # Health check
    @app.get("/health", tags=["System"])
    async def health_check():
        return JSONResponse(
            content={"status": "healthy", "service": settings.APP_NAME}
        )

    # API routes
    app.include_router(api_v1_router, prefix="/api/v1")

    # File upload endpoint (dev mode — local storage)
    import os
    import uuid
    from fastapi import UploadFile, File, Depends
    from app.api.deps import get_current_user

    UPLOAD_DIR = os.path.join(os.path.dirname(__file__), "..", "uploads")
    os.makedirs(UPLOAD_DIR, exist_ok=True)

    @app.post("/api/v1/upload", tags=["Files"])
    async def upload_file(
        file: UploadFile = File(...),
        current_user=Depends(get_current_user),
    ):
        ext = os.path.splitext(file.filename or "file")[1] or ".bin"
        filename = f"{uuid.uuid4().hex}{ext}"
        filepath = os.path.join(UPLOAD_DIR, filename)
        content = await file.read()
        with open(filepath, "wb") as f:
            f.write(content)
        url = f"/uploads/{filename}"
        return {
            "success": True,
            "data": {
                "url": url,
                "name": file.filename,
                "size": len(content),
                "type": file.content_type,
            },
            "message": "上传成功",
        }

    # Serve uploaded files
    from fastapi.staticfiles import StaticFiles
    app.mount("/uploads", StaticFiles(directory=UPLOAD_DIR), name="uploads")

    return app


app = create_app()


# if __name__ == "__main__":
#     import uvicorn
#     uvicorn.run(
#         "app.main:app",
#         host="0.0.0.0",
#         port=8000,
#         reload=settings.DEBUG,
#     )
