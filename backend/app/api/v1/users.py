"""User profile management endpoints."""
from fastapi import APIRouter, Depends, UploadFile, File
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user, get_db
from app.models.user import User
from app.schemas.common import APIResponse
from app.schemas.user import ChangePasswordRequest, UpdateUserRequest, UserProfileResponse
from app.core.security import hash_password, verify_password
from app.core.exceptions import BadRequestException

router = APIRouter()


@router.get("/profile", response_model=APIResponse[UserProfileResponse])
async def get_profile(current_user: User = Depends(get_current_user)):
    """Get current user's profile."""
    return APIResponse(data=UserProfileResponse.model_validate(current_user))


@router.put("/profile", response_model=APIResponse[UserProfileResponse])
async def update_profile(
    request: UpdateUserRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Update user profile fields (email, avatar)."""
    if request.email is not None:
        current_user.email = request.email
    if request.avatar_url is not None:
        current_user.avatar_url = request.avatar_url

    await db.flush()
    return APIResponse(
        data=UserProfileResponse.model_validate(current_user),
        message="更新成功",
    )


@router.put("/change-password", response_model=APIResponse[bool])
async def change_password(
    request: ChangePasswordRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """Change the current user's password."""
    if not verify_password(request.old_password, current_user.password_hash):
        raise BadRequestException("原密码错误")

    current_user.password_hash = hash_password(request.new_password)
    await db.flush()
    return APIResponse(data=True, message="密码修改成功")
