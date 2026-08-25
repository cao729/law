"""Order & billing API — subscriptions, payment, balance, transactions."""
import logging
from datetime import datetime, timedelta, timezone
from typing import Optional
from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import PlainTextResponse
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from app.api.deps import get_current_user, get_current_admin, get_db
from app.models.user import User
from app.schemas.common import APIResponse
from app.services import order_service

logger = logging.getLogger(__name__)
router = APIRouter()


async def _order_plan_info(db: AsyncSession, order) -> dict:
    """Return subscription plan info attached to a subscription order."""
    if not order or getattr(order.order_type, "value", order.order_type) != "SUBSCRIPTION" or not order.extra_data:
        return {}

    import json
    from app.models.order import SubscriptionPlan

    extra = json.loads(order.extra_data) if isinstance(order.extra_data, str) else (order.extra_data or {})
    plan_id = extra.get("plan_id")
    if not plan_id:
        return {}

    plan = await db.get(SubscriptionPlan, plan_id)
    if not plan:
        return {}

    return {
        "plan_id": plan.id,
        "plan_name": plan.name,
        "plan_tier": plan.tier,
        "duration_days": plan.duration_days,
        "doc_gen_limit": plan.doc_gen_limit,
        "case_limit": plan.case_limit,
        "member_limit": plan.member_limit,
    }


@router.get("/plans", response_model=APIResponse[list])
async def list_plans(include_inactive: bool = False, db: AsyncSession = Depends(get_db)):
    plans = await order_service.list_plans(db, include_inactive=include_inactive)
    import json
    return APIResponse(data=[{"id": p.id, "name": p.name, "tier": p.tier, "price": str(p.price),
                               "original_price": str(p.original_price) if p.original_price else None,
                               "doc_gen_limit": p.doc_gen_limit, "case_limit": p.case_limit,
                               "member_limit": p.member_limit, "duration_days": p.duration_days,
                               "is_active": p.is_active, "description": p.description,
                               "features": json.loads(p.features) if isinstance(p.features, str) else (p.features or [])}
                              for p in plans])


@router.post("/plans", response_model=APIResponse[dict])
async def create_plan(body: dict, current_user: User = Depends(get_current_admin),
                       db: AsyncSession = Depends(get_db)):
    """Admin: create a new subscription plan."""
    from decimal import Decimal
    plan = await order_service.create_plan(
        db,
        name=body["name"],
        tier=body.get("tier", "BASIC"),
        price=Decimal(str(body["price"])),
        original_price=Decimal(str(body["original_price"])) if body.get("original_price") else None,
        doc_gen_limit=body.get("doc_gen_limit", 20),
        case_limit=body.get("case_limit", 50),
        member_limit=body.get("member_limit", 3),
        duration_days=body.get("duration_days", 365),
        description=body.get("description", ""),
    )
    return APIResponse(data={"id": plan.id, "name": plan.name}, message="套餐已创建")


@router.post("/subscribe", response_model=APIResponse[dict])
async def subscribe(body: dict, current_user: User = Depends(get_current_user),
                    db: AsyncSession = Depends(get_db)):
    order = await order_service.subscribe_to_plan(
        db, current_user.id, body["plan_id"], body.get("payment_method", "WECHAT")
    )
    return APIResponse(data={"order_no": order.order_no, "amount": str(order.amount),
                              "status": order.status.value, "expire_at": order.expire_at.isoformat()},
                       message="订单已创建，请完成支付")


@router.post("/recharge", response_model=APIResponse[dict])
async def recharge(body: dict, current_user: User = Depends(get_current_user),
                   db: AsyncSession = Depends(get_db)):
    from decimal import Decimal
    order = await order_service.recharge_balance(
        db, current_user.id, Decimal(str(body["amount"])), body.get("payment_method", "WECHAT")
    )
    return APIResponse(data={"order_no": order.order_no, "amount": str(order.amount)})


@router.get("/subscription", response_model=APIResponse[dict])
async def get_subscription(current_user: User = Depends(get_current_user),
                            db: AsyncSession = Depends(get_db)):
    """Get current user's active subscription with usage."""
    from app.models.order import SubscriptionPlan
    sub = await order_service.get_active_subscription(db, current_user.id)
    # Check lawyer type — INDIVIDUAL can't use enterprise shared plans
    from app.models.lawyer import LawyerProfile
    lp_r = await db.execute(
        select(LawyerProfile.lawyer_type).where(LawyerProfile.user_id == current_user.id).limit(1)
    )
    lp_row = lp_r.one_or_none()
    is_firm = lp_row and lp_row[0] and (hasattr(lp_row[0], 'value') and lp_row[0].value == "FIRM_TEAM" or str(lp_row[0]) == "FIRM_TEAM") if lp_row else False

    if sub and not is_firm and sub.plan_id:
        plan = await db.get(SubscriptionPlan, sub.plan_id) if hasattr(sub, 'plan_id') else None
        if plan and plan.tier == "ENTERPRISE":
            sub = None

    if not sub:
        from app.models.lawyer import LawyerProfile
        from sqlalchemy import select as s
        from datetime import datetime, timezone
        lp_result = await db.execute(
            s(LawyerProfile.firm_id, LawyerProfile.lawyer_type).where(
                LawyerProfile.user_id == current_user.id
            ).limit(1)
        )
        row = lp_result.one_or_none()
        if row and row[0] and row[1] and (hasattr(row[1], 'value') and row[1].value == "FIRM_TEAM" or str(row[1]) == "FIRM_TEAM"):
            firm_id = row[0]
            col_result = await db.execute(
                s(LawyerProfile.user_id).where(
                    LawyerProfile.firm_id == firm_id, LawyerProfile.user_id != current_user.id
                )
            )
            colleague_ids = [r[0] for r in col_result]
            if colleague_ids:
                from app.models.order import UserSubscription as US
                sub_result = await db.execute(
                    s(US).where(
                        US.user_id.in_(colleague_ids), US.is_active == True,
                        US.end_date > datetime.now(timezone.utc)
                    ).order_by(US.created_at.desc()).limit(1)
                )
                sub = sub_result.scalar_one_or_none()

    if sub and sub.plan_id:
        plan = await db.get(SubscriptionPlan, sub.plan_id)
        return APIResponse(data={
            "plan_id": plan.id if plan else sub.plan_id,
            "plan_name": plan.name if plan else "未知套餐",
            "plan_tier": plan.tier if plan else "BASIC",
            "doc_gen_limit": plan.doc_gen_limit if plan else 0,
            "doc_gen_used": sub.doc_gen_used,
            "case_limit": plan.case_limit if plan else 0,
            "case_used": sub.case_used,
            "member_limit": plan.member_limit if plan else 1,
            "duration_days": plan.duration_days if plan else 0,
            "end_date": sub.end_date.isoformat() if sub.end_date else None,
            "has_subscription": True,
        })
    return APIResponse(data={"has_subscription": False, "message": "无活跃套餐，按次扣费 ¥10/次"})


@router.get("/balance", response_model=APIResponse[dict])
async def get_balance(current_user: User = Depends(get_current_user),
                      db: AsyncSession = Depends(get_db)):
    balance = await order_service.get_user_balance(db, current_user.id)
    return APIResponse(data={"balance": str(balance)})


@router.get("/invoice/{order_no}", response_model=None)
async def download_invoice(order_no: str, current_user: User = Depends(get_current_user),
                            db: AsyncSession = Depends(get_db)):
    """Download a simple invoice for an order."""
    from app.models.order import Order
    from sqlalchemy import select as s
    from fastapi.responses import StreamingResponse
    import io
    from datetime import datetime

    result = await db.execute(s(Order).where(Order.order_no == order_no, Order.user_id == current_user.id))
    order = result.scalar_one_or_none()
    if not order:
        return APIResponse(success=False, message="订单不存在")

    text = f"""
========== 律智云 LawCloud 电子凭证 ==========

订单号：{order.order_no}
商品：{order.subject}
金额：¥{order.amount}
支付方式：{order.payment_method.value if order.payment_method else '未支付'}
支付时间：{order.paid_at.strftime('%Y-%m-%d %H:%M:%S') if order.paid_at else '未支付'}
状态：{order.status.value}
开具时间：{datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M:%S')}

本凭证由律智云平台自动生成
============================================
"""
    buf = io.BytesIO(text.encode("utf-8"))
    return StreamingResponse(buf, media_type="text/plain",
                             headers={"Content-Disposition": f"attachment; filename=invoice_{order_no}.txt"})


@router.get("/transactions", response_model=APIResponse[dict])
async def list_transactions(page: int = 1, page_size: int = 20,
                            current_user: User = Depends(get_current_user),
                            db: AsyncSession = Depends(get_db)):
    items, total = await order_service.list_transactions(db, current_user.id, page, page_size)
    return APIResponse(data={
        "items": [{"id": t.id, "amount": str(t.amount), "type": t.type.value,
                    "balance_after": str(t.balance_after), "description": t.description,
                    "created_at": t.created_at.isoformat()} for t in items],
        "total": total,
    })


@router.post("/pay", response_model=APIResponse[dict])
async def create_payment(body: dict, current_user: User = Depends(get_current_user),
                          db: AsyncSession = Depends(get_db)):
    """Create an order and return the payment URL."""
    from decimal import Decimal

    payment_method = str(body.get("payment_method", "WECHAT")).upper()
    order_type = body.get("type", "RECHARGE")  # RECHARGE or SUBSCRIPTION

    if order_type == "SUBSCRIPTION":
        order = await order_service.subscribe_to_plan(
            db, current_user.id, body["plan_id"], payment_method
        )
    else:
        amount = Decimal(str(body["amount"]))
        order = await order_service.recharge_balance(
            db, current_user.id, amount, payment_method
        )

    await db.flush()

    pay_url = ""
    if payment_method == "ALIPAY":
        from app.utils.alipay import create_page_pay_url
        pay_url = create_page_pay_url(
            out_trade_no=order.order_no,
            total_amount=str(order.amount),
            subject=order.subject,
        )
    # WeChat: placeholder — would generate QR code URL via wechatpayv3

    return APIResponse(data={
        "order_no": order.order_no,
        "amount": str(order.amount),
        "pay_url": pay_url,
        "payment_method": payment_method,
    }, message="订单已创建")


@router.post("/alipay/notify", response_model=None)
async def alipay_notify(request: Request, db: AsyncSession = Depends(get_db)):
    """Alipay async payment notification callback."""
    from decimal import Decimal
    from app.utils.alipay import verify_notify_sign

    content_type = request.headers.get("content-type", "")
    if "application/json" in content_type:
        body = await request.json()
    else:
        form = await request.form()
        body = dict(form)

    if not verify_notify_sign(body):
        logger.warning("Alipay notify signature verification failed: %s", body.get("out_trade_no"))
        return PlainTextResponse("failure", status_code=400)

    trade_status = body.get("trade_status", "")
    if trade_status in ("TRADE_SUCCESS", "TRADE_FINISHED"):
        paid_amount = Decimal(str(body["total_amount"])) if body.get("total_amount") else None
        try:
            await order_service.process_payment_callback(
                db,
                order_no=body.get("out_trade_no", ""),
                payment_method="ALIPAY",
                payment_trade_no=body.get("trade_no", ""),
                paid_amount=paid_amount,
            )
        except Exception as e:
            await db.rollback()
            logger.exception("Alipay notify processing failed: %s", e)
            return PlainTextResponse("failure", status_code=500)

        return PlainTextResponse("success")

    logger.info(f"Alipay notify: trade_status={trade_status}")
    return PlainTextResponse("success")


@router.post("/check/{order_no}", response_model=APIResponse[dict])
async def check_payment(order_no: str, current_user: User = Depends(get_current_user),
                          db: AsyncSession = Depends(get_db)):
    """Manual: check order payment status and update if paid via Alipay query API."""
    from app.models.order import Order, OrderStatus
    from sqlalchemy import select as s

    result = await db.execute(s(Order).where(Order.order_no == order_no, Order.user_id == current_user.id))
    order = result.scalar_one_or_none()
    if not order:
        return APIResponse(success=False, message="订单不存在")
    if order.status != OrderStatus.PENDING:
        plan_info = await _order_plan_info(db, order)
        return APIResponse(data={"status": order.status.value, **plan_info}, message="订单已处理")

    # 查询支付宝交易状态
    try:
        from app.utils.alipay import query_trade_status
        trade_result = await query_trade_status(order_no)
        trade_status = trade_result.get("trade_status", "")
        if trade_status not in ("TRADE_SUCCESS", "TRADE_FINISHED"):
            return APIResponse(success=False, message=f"支付宝交易未完成 (状态: {trade_status})")
    except Exception as e:
        logger.warning(f"Alipay query failed for {order_no}: {e}")
        return APIResponse(success=False, message="无法查询支付宝交易状态，请确认是否已完成支付")

    from decimal import Decimal

    paid_amount = Decimal(str(trade_result["total_amount"])) if trade_result.get("total_amount") else None
    paid_order = await order_service.process_payment_callback(
        db,
        order_no=order_no,
        payment_method="ALIPAY",
        payment_trade_no=trade_result.get("trade_no", order_no),
        paid_amount=paid_amount,
    )

    logger.info(f"Order {order_no} confirmed as PAID via Alipay query")
    plan_info = await _order_plan_info(db, paid_order)
    message = f"支付已确认，已开通 {plan_info['plan_name']}" if plan_info.get("plan_name") else "支付已确认"
    return APIResponse(data={"status": "PAID", **plan_info}, message=message)
