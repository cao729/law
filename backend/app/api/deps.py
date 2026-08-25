"""Shared FastAPI dependencies: auth, DB session, role checks."""
from typing import Optional

from fastapi import Depends, Header
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.database import get_db
from app.core.exceptions import ForbiddenException, UnauthorizedException
from app.core.redis import get_redis, redis_client
from app.core.security import decode_token
from app.models.user import User, UserRole

security_scheme = HTTPBearer(auto_error=False)


async def get_current_user(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(security_scheme),
    db: AsyncSession = Depends(get_db),
) -> User:
    """Validate access token and return the current User."""
    if credentials is None:
        raise UnauthorizedException("请先登录")

    token = credentials.credentials
    payload = decode_token(token)
    if payload is None:
        raise UnauthorizedException("Token 无效或已过期")

    if payload.get("type") != "access":
        raise UnauthorizedException("请使用 Access Token")

    # Check token blacklist in Redis
    jti = f"{payload.get('sub')}:{payload.get('iat')}"
    is_blacklisted = await redis_client.exists(f"blacklist:token:{jti}")
    if is_blacklisted:
        raise UnauthorizedException("Token 已被注销")

    user_id = int(payload.get("sub"))
    result = await db.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()
    if user is None or not user.is_active:
        raise UnauthorizedException("账户不存在或已被禁用")

    return user


async def get_current_lawyer(
    current_user: User = Depends(get_current_user),
) -> User:
    """Require the current user to have the LAWYER role."""
    if current_user.role not in (UserRole.LAWYER, UserRole.ADMIN):
        raise ForbiddenException("需要律师权限")
    return current_user


async def get_current_admin(
    current_user: User = Depends(get_current_user),
) -> User:
    """Require the current user to have the ADMIN role."""
    if current_user.role != UserRole.ADMIN:
        raise ForbiddenException("需要管理员权限")
    return current_user


async def get_current_lawyer_id(
    current_user: User = Depends(get_current_lawyer),
    db: AsyncSession = Depends(get_db),
) -> int:
    """Get the lawyer_profiles.id for the current lawyer user.

    Auto-creates a lawyer profile if one doesn't exist.
    Returns the profile ID (not user ID), which is the correct FK
    for Case.lawyer_id, Review.lawyer_id, etc.
    """
    from app.models.lawyer import LawyerProfile

    result = await db.execute(
        select(LawyerProfile).where(LawyerProfile.user_id == current_user.id)
    )
    profile = result.scalar_one_or_none()
    if profile is None:
        profile = LawyerProfile(user_id=current_user.id)
        db.add(profile)
        await db.flush()
    return profile.id


def require_subscription(min_tier: str = "BASIC"):
    """Dependency factory: require minimum subscription tier to access a feature.

    Usage: Depends(require_subscription("PRO"))
    """
    async def check_subscription(
        current_user: User = Depends(get_current_user),
        db: AsyncSession = Depends(get_db),
    ) -> User:
        from app.models.order import UserSubscription, SubscriptionPlan
        from sqlalchemy import select as s
        from datetime import datetime, timezone
        from app.core.exceptions import ForbiddenException

        tier_order = {"BASIC": 1, "PRO": 2, "ENTERPRISE": 3}
        required = tier_order.get(min_tier, 0)

        # Check lawyer_type first
        from app.models.lawyer import LawyerProfile
        lp_result = await db.execute(
            s(LawyerProfile.lawyer_type).where(LawyerProfile.user_id == current_user.id).limit(1)
        )
        lp_row = lp_result.one_or_none()
        is_firm_team = lp_row and lp_row[0] and (hasattr(lp_row[0], 'value') and lp_row[0].value == "FIRM_TEAM" or str(lp_row[0]) == "FIRM_TEAM") if lp_row else False

        sub_result = await db.execute(
            s(UserSubscription).where(
                UserSubscription.user_id == current_user.id,
                UserSubscription.is_active == True,
                UserSubscription.end_date > datetime.now(timezone.utc),
            ).limit(1)
        )
        sub = sub_result.scalar_one_or_none()

        # INDIVIDUAL lawyers can't use shared/enterprise plans
        if sub and not is_firm_team and sub.plan_id:
            plan = await db.get(SubscriptionPlan, sub.plan_id)
            if plan and plan.tier == "ENTERPRISE":
                sub = None  # Ignore own enterprise plan if not FIRM_TEAM

        # If no own subscription, check if same-firm colleague has one (only for FIRM_TEAM)
        if not sub and is_firm_team:
            lp_result2 = await db.execute(
                s(LawyerProfile.firm_id).where(LawyerProfile.user_id == current_user.id).limit(1)
            )
            firm_row = lp_result2.one_or_none()
            if firm_row and firm_row[0]:
                    col_result = await db.execute(
                        s(LawyerProfile.user_id).where(
                            LawyerProfile.firm_id == firm_row[0],
                            LawyerProfile.user_id != current_user.id,
                        )
                    )
                    colleague_ids = [r[0] for r in col_result]
                    if colleague_ids:
                        sub_result = await db.execute(
                            s(UserSubscription).where(
                                UserSubscription.user_id.in_(colleague_ids),
                                UserSubscription.is_active == True,
                                UserSubscription.end_date > datetime.now(timezone.utc),
                            ).order_by(UserSubscription.created_at.desc()).limit(1)
                        )
                        sub = sub_result.scalar_one_or_none()

        if not sub:
            raise ForbiddenException(f"此功能需要订阅套餐（{min_tier}及以上），请先购买套餐或请律所同事购买")

        plan = await db.get(SubscriptionPlan, sub.plan_id) if sub.plan_id else None
        user_tier = tier_order.get(plan.tier if plan else "BASIC", 1)
        if user_tier < required:
            raise ForbiddenException(f"当前套餐不支持此功能，请升级到{min_tier}及以上套餐")

        return current_user
    return check_subscription


async def get_optional_user(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(security_scheme),
    db: AsyncSession = Depends(get_db),
) -> Optional[User]:
    """Optionally resolve the current user — used for public endpoints."""
    if credentials is None:
        return None
    try:
        return await get_current_user(credentials, db)
    except UnauthorizedException:
        return None
