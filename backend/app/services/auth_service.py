"""Authentication service: registration, login, logout, token refresh."""
import logging
import random
from datetime import timedelta
from typing import Optional

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.core.exceptions import BadRequestException, ConflictException, UnauthorizedException
from app.core.redis import redis_client
from app.core.security import (
    create_access_token,
    create_refresh_token,
    decode_token,
    get_token_jti,
    hash_password,
    verify_password,
)
from app.models.user import User, UserRole

settings = get_settings()
logger = logging.getLogger(__name__)


async def send_sms_code(phone: str) -> bool:
    """Send SMS verification code via Alibaba Cloud Dypnsapi.

    Rate-limited: one request per 60 seconds per phone number.
    Code is valid for 5 minutes, stored in Redis.
    """
    # Rate limit check (60s cooldown)
    rate_key = f"sms:ratelimit:{phone}"
    if await redis_client.exists(rate_key):
        raise BadRequestException("验证码发送过于频繁，请60秒后再试")

    # Generate 6-digit code
    code = "".join([str(random.randint(0, 9)) for _ in range(6)])

    # Send via Alibaba Cloud SMS
    from app.utils.sms import send_sms_verify_code

    result = await send_sms_verify_code(phone, code)

    if not result["success"]:
        logger.warning(
            f"SMS API failed for {phone}: {result['message']}. "
            f"Falling back to dev mode — code: {code}"
        )
        if settings.SMS_ACCESS_KEY_ID and settings.SMS_ACCESS_KEY_SECRET:
            raise BadRequestException(f"短信发送失败：{result['message']}")

    # Always store code in Redis (5 min expiry) — works in both prod and dev
    code_key = f"sms:code:{phone}"
    await redis_client.setex(code_key, 300, code)

    # Set rate limit (60s)
    await redis_client.setex(rate_key, 60, "1")

    logger.info(f"SMS code for {phone}: {code}")

    return True


async def register_user(
    db: AsyncSession,
    phone: str,
    sms_code: str,
    password: str,
    role: str = "USER",
) -> User:
    """Register a new user with phone + SMS verification."""
    # Verify SMS code
    code_key = f"sms:code:{phone}"
    stored_code = await redis_client.get(code_key)
    if stored_code is None:
        raise BadRequestException("验证码已过期或未发送")
    if stored_code != sms_code:
        raise BadRequestException("验证码错误")

    # Check if phone already registered
    result = await db.execute(select(User).where(User.phone == phone))
    existing = result.scalar_one_or_none()
    if existing is not None:
        raise ConflictException("该手机号已注册")

    # Create user
    user = User(
        phone=phone,
        password_hash=hash_password(password),
        role=UserRole[role],
    )
    db.add(user)
    await db.flush()

    # Auto-create lawyer profile for lawyer users
    if role == "LAWYER":
        from app.models.lawyer import LawyerProfile, VerifyStatus
        from app.config import get_settings
        settings = get_settings()
        verify = VerifyStatus.APPROVED if settings.DEMO_MODE else VerifyStatus.PENDING
        db.add(LawyerProfile(user_id=user.id, verify_status=verify))

    # Clean up SMS code
    await redis_client.delete(code_key)

    return user


async def login_with_password(
    db: AsyncSession,
    phone: str,
    password: str,
) -> tuple[str, str, User]:
    """Login with phone + password. Returns (access_token, refresh_token, user)."""
    result = await db.execute(select(User).where(User.phone == phone))
    user = result.scalar_one_or_none()

    if user is None or not verify_password(password, user.password_hash):
        raise UnauthorizedException("手机号或密码错误")

    if not user.is_active:
        raise UnauthorizedException("账户已被禁用")

    # Generate tokens
    extra_claims = {"role": user.role.value}
    access_token = create_access_token(
        subject=user.id,
        extra_claims=extra_claims,
    )
    refresh_token, _ = create_refresh_token(
        subject=user.id,
        extra_claims=extra_claims,
    )

    return access_token, refresh_token, user


async def refresh_access_token(
    db: AsyncSession,
    refresh_token_str: str,
) -> tuple[str, str]:
    """Use a refresh token to get a new access + refresh token pair."""
    payload = decode_token(refresh_token_str)
    if payload is None or payload.get("type") != "refresh":
        raise UnauthorizedException("Refresh Token 无效或已过期")

    # Check if refresh token is blacklisted
    jti = f"{payload.get('sub')}:{payload.get('iat')}"
    if await redis_client.exists(f"blacklist:refresh:{jti}"):
        raise UnauthorizedException("Refresh Token 已被注销，请重新登录")

    user_id = int(payload.get("sub"))
    result = await db.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()
    if user is None or not user.is_active:
        raise UnauthorizedException("账户不存在或已被禁用")

    # Blacklist the old refresh token (rotation)
    ttl = 7 * 24 * 3600
    await redis_client.setex(f"blacklist:refresh:{jti}", ttl, "1")

    # Issue new tokens
    extra_claims = {"role": user.role.value}
    new_access = create_access_token(subject=user.id, extra_claims=extra_claims)
    new_refresh, _ = create_refresh_token(subject=user.id, extra_claims=extra_claims)

    return new_access, new_refresh


async def logout(token: str) -> None:
    """Logout: blacklist the access token."""
    payload = decode_token(token)
    if payload is None:
        return  # Invalid token — nothing to do

    jti = get_token_jti(token)
    if jti is None:
        return

    # Calculate remaining TTL
    exp = payload.get("exp", 0)
    import time
    now = int(time.time())
    ttl = max(exp - now, 1)

    await redis_client.setex(f"blacklist:token:{jti}", ttl, "1")
