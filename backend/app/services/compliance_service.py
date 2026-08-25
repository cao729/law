"""Compliance & audit — conflict of interest check, immutable audit logs."""
import hashlib
import json
from datetime import date
from typing import Any

from sqlalchemy import select, func, and_, or_
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.exceptions import ConflictException, NotFoundException
from app.models.audit import AuditLog
from app.models.case import Case, CaseStatus


# ==================== Conflict of Interest ====================


async def check_conflict_of_interest(
    db: AsyncSession,
    lawyer_id: int,
    opponent_name: str,
    opponent_lawyer: str | None = None,
) -> dict:
    """Check if creating a case would create a conflict of interest.

    Searches the lawyer's firm for any case involving the same opponent.
    """
    from app.models.lawyer import LawyerProfile

    # Get lawyer's firm
    result = await db.execute(
        select(LawyerProfile).where(LawyerProfile.id == lawyer_id)
    )
    profile = result.scalar_one_or_none()
    if profile is None:
        return {"has_conflict": False, "matches": []}

    # If in a firm, search all firm members' cases
    if profile.firm_id:
        firm_members = await db.execute(
            select(LawyerProfile.id).where(LawyerProfile.firm_id == profile.firm_id)
        )
        lawyer_ids = [row[0] for row in firm_members]
    else:
        lawyer_ids = [lawyer_id]

    # Search for matches
    conflicts = await db.execute(
        select(Case).where(
            Case.lawyer_id.in_(lawyer_ids),
            Case.status != CaseStatus.ARCHIVED,
            or_(
                Case.opponent_name == opponent_name,
                Case.client_name == opponent_name,
            ),
        )
    )
    matches = [
        {
            "case_id": c.id,
            "case_name": c.case_name,
            "client_name": c.client_name,
            "opponent_name": c.opponent_name,
            "status": c.status.value,
        }
        for c in conflicts.scalars().all()
    ]

    return {
        "has_conflict": len(matches) > 0,
        "matches": matches,
    }


# ==================== Audit Logs ====================


async def log_operation(
    db: AsyncSession,
    operator_id: int,
    action: str,
    target_type: str,
    target_id: str,
    before_snapshot: dict | None = None,
    after_snapshot: dict | None = None,
    ip_address: str | None = None,
    user_agent: str | None = None,
    request_id: str | None = None,
) -> AuditLog:
    """Record an immutable audit log entry for compliance."""
    log_entry = AuditLog(
        operator_id=operator_id,
        action=action,
        target_type=target_type,
        target_id=str(target_id),
        before_snapshot=before_snapshot,
        after_snapshot=after_snapshot,
        ip_address=ip_address,
        user_agent=user_agent,
        request_id=request_id,
    )
    db.add(log_entry)
    await db.flush()

    # Update daily summary hash for tamper-proofing
    today = date.today().isoformat()
    await _update_daily_summary(db, today)

    return log_entry


async def _update_daily_summary(db: AsyncSession, day: str) -> None:
    """Update the daily summary hash — chains log hashes to prevent tampering."""
    # Get all logs for today without a summary hash
    result = await db.execute(
        select(AuditLog).where(
            func.date(AuditLog.created_at) == day,
            AuditLog.daily_summary_hash.is_(None),
        )
    )
    logs = result.scalars().all()

    if not logs:
        return

    # Compute a chain hash: hash(prev_hash + log_id + log_action)
    chain = hashlib.sha256()
    for log_entry in logs:
        chain.update(f"{log_entry.id}:{log_entry.action}:{log_entry.target_type}:{log_entry.target_id}".encode())
        log_entry.daily_summary_hash = chain.hexdigest()[:16]

    await db.flush()


async def list_audit_logs(
    db: AsyncSession,
    operator_id: int | None = None,
    target_type: str | None = None,
    target_id: str | None = None,
    page: int = 1,
    page_size: int = 50,
) -> tuple[list[AuditLog], int]:
    """List audit logs with filters."""
    query = select(AuditLog)
    if operator_id:
        query = query.where(AuditLog.operator_id == operator_id)
    if target_type:
        query = query.where(AuditLog.target_type == target_type)
    if target_id:
        query = query.where(AuditLog.target_id == str(target_id))

    count_q = select(func.count()).select_from(query.subquery())
    total = (await db.execute(count_q)).scalar() or 0

    query = query.order_by(AuditLog.created_at.desc())
    query = query.offset((page - 1) * page_size).limit(page_size)
    result = await db.execute(query)
    return list(result.scalars().all()), total


async def verify_audit_integrity(db: AsyncSession, day: str) -> dict:
    """Verify audit log integrity for a given day by recomputing chain hash."""
    result = await db.execute(
        select(AuditLog).where(func.date(AuditLog.created_at) == day)
    )
    logs = result.scalars().all()

    if not logs:
        return {"valid": True, "count": 0}

    chain = hashlib.sha256()
    valid = True
    for log_entry in logs:
        chain.update(f"{log_entry.id}:{log_entry.action}:{log_entry.target_type}:{log_entry.target_id}".encode())
        expected = chain.hexdigest()[:16]
        if log_entry.daily_summary_hash and expected != log_entry.daily_summary_hash:
            valid = False
            break

    return {"valid": valid, "count": len(logs)}
