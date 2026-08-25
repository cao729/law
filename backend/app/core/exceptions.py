"""Global exception handlers and custom exceptions."""
from fastapi import HTTPException, Request
from fastapi.responses import JSONResponse
from loguru import logger


class AppException(HTTPException):
    """Base application exception with error code."""

    def __init__(self, status_code: int, detail: str, error_code: str = "UNKNOWN"):
        self.error_code = error_code
        super().__init__(status_code=status_code, detail=detail)


class NotFoundException(AppException):
    def __init__(self, detail: str = "资源未找到"):
        super().__init__(status_code=404, detail=detail, error_code="NOT_FOUND")


class UnauthorizedException(AppException):
    def __init__(self, detail: str = "未授权访问"):
        super().__init__(status_code=401, detail=detail, error_code="UNAUTHORIZED")


class ForbiddenException(AppException):
    def __init__(self, detail: str = "权限不足"):
        super().__init__(status_code=403, detail=detail, error_code="FORBIDDEN")


class BadRequestException(AppException):
    def __init__(self, detail: str = "请求参数错误"):
        super().__init__(status_code=400, detail=detail, error_code="BAD_REQUEST")


class ConflictException(AppException):
    def __init__(self, detail: str = "资源冲突"):
        super().__init__(status_code=409, detail=detail, error_code="CONFLICT")


class PaymentException(AppException):
    def __init__(self, detail: str = "支付处理失败"):
        super().__init__(status_code=402, detail=detail, error_code="PAYMENT_ERROR")


async def app_exception_handler(request: Request, exc: AppException) -> JSONResponse:
    logger.warning(f"AppException: {exc.error_code} - {exc.detail}")
    return JSONResponse(
        status_code=exc.status_code,
        content={
            "success": False,
            "error_code": exc.error_code,
            "detail": exc.detail,
        },
    )
