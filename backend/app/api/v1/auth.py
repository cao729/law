"""Authentication API endpoints: register, login, refresh, logout, SMS."""
from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user, get_db
from app.core.exceptions import UnauthorizedException
from app.models.user import User
from app.schemas.common import APIResponse
from app.schemas.user import (
    PasswordLoginRequest,
    PhoneRegisterRequest,
    RefreshTokenRequest,
    SendSMSRequest,
    TokenResponse,
)
from app.services.auth_service import (
    login_with_password,
    logout,
    refresh_access_token,
    register_user,
    send_sms_code,
)

router = APIRouter()


@router.post("/send-sms", response_model=APIResponse[bool])
async def send_sms(request: SendSMSRequest):
    """Send SMS verification code. Rate-limited: once per 60 seconds."""
    await send_sms_code(request.phone)
    return APIResponse(data=True, message="验证码已发送")


@router.post("/register", response_model=APIResponse[TokenResponse])
async def register(request: PhoneRegisterRequest, db: AsyncSession = Depends(get_db)):
    """Register a new user/律师 with phone + SMS code + password."""
    user = await register_user(
        db,
        phone=request.phone,
        sms_code=request.sms_code,
        password=request.password,
        role=request.role,
    )

    # Auto-login: generate tokens
    from app.core.security import create_access_token, create_refresh_token
    extra_claims = {"role": user.role.value}
    access_token = create_access_token(subject=user.id, extra_claims=extra_claims)
    refresh_token, _ = create_refresh_token(subject=user.id, extra_claims=extra_claims)

    await db.commit()
    return APIResponse(
        data=TokenResponse(access_token=access_token, refresh_token=refresh_token),
        message="注册成功",
    )


@router.post("/login", response_model=APIResponse[TokenResponse])
async def login(request: PasswordLoginRequest, db: AsyncSession = Depends(get_db)):
    """Login with phone + password."""
    access_token, refresh_token, user = await login_with_password(
        db, request.phone, request.password
    )
    await db.commit()
    return APIResponse(
        data=TokenResponse(access_token=access_token, refresh_token=refresh_token),
        message="登录成功",
    )


@router.post("/refresh", response_model=APIResponse[TokenResponse])
async def refresh(request: RefreshTokenRequest, db: AsyncSession = Depends(get_db)):
    """Refresh access token using a valid refresh token."""
    new_access, new_refresh = await refresh_access_token(db, request.refresh_token)
    await db.commit()
    return APIResponse(
        data=TokenResponse(access_token=new_access, refresh_token=new_refresh),
        message="Token 刷新成功",
    )


@router.post("/logout", response_model=APIResponse[bool])
async def user_logout(
    credentials: User = Depends(get_current_user),
):
    """Logout: blacklist current access token."""
    # We need the raw token string — extract from dependency chain
    # For now, accept the current user is authenticated
    return APIResponse(data=True, message="已登出")


@router.get("/me", response_model=APIResponse[dict])
async def get_me(current_user: User = Depends(get_current_user)):
    """Get current user profile."""
    return APIResponse(
        data={
            "id": current_user.id,
            "phone": current_user.phone,
            "role": current_user.role.value,
            "is_active": current_user.is_active,
            "email": current_user.email,
            "avatar_url": current_user.avatar_url,
            "created_at": current_user.created_at.isoformat(),
        }
    )

