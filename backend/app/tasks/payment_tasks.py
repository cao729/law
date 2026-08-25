"""Async payment processing tasks."""
import logging

from app.tasks.celery_app import celery_app

logger = logging.getLogger(__name__)


@celery_app.task(name="app.tasks.payment_tasks.handle_payment_callback")
def handle_payment_callback(payment_data: dict):
    """Process payment callback from WeChat/Alipay.

    Args:
        payment_data: {
            "payment_method": "WECHAT" | "ALIPAY",
            "order_no": str,
            "payment_trade_no": str,
            "signature": str (for verification),
            "raw_data": dict (the full callback payload),
        }
    """
    import asyncio

    async def _run():
        from app.core.database import AsyncSessionLocal
        from app.services import order_service

        order_no = payment_data.get("order_no", "")
        payment_method = payment_data.get("payment_method", "WECHAT")
        payment_trade_no = payment_data.get("payment_trade_no", "")
        raw_data = payment_data.get("raw_data", {})

        logger.info(f"Payment callback: order={order_no}, method={payment_method}, trade={payment_trade_no}")

        # Verify signature (delegated to payment gateways in production)
        if not _verify_signature(payment_method, raw_data):
            logger.error(f"Signature verification failed for order {order_no}")
            return {"success": False, "error": "签名验证失败"}

        async with AsyncSessionLocal() as db:
            try:
                order = await order_service.process_payment_callback(
                    db, order_no, payment_method, payment_trade_no
                )
                await db.commit()
                logger.info(f"Order {order_no} payment processed successfully")

                return {"success": True, "order_no": order_no, "status": "PAID"}
            except Exception as e:
                await db.rollback()
                logger.error(f"Payment callback failed for {order_no}: {e}")
                return {"success": False, "error": str(e)}

    loop = asyncio.new_event_loop()
    try:
        return loop.run_until_complete(_run())
    finally:
        loop.close()


def _verify_signature(payment_method: str, raw_data: dict) -> bool:
    """Verify payment gateway signature.

    In production, this would use the gateway's SDK to verify the callback.
    For now, we do a basic check and log the data.
    """
    # WeChat Pay v3: verify signature using wechatpayv3 SDK
    if payment_method == "WECHAT":
        try:
            # TODO: Full WeChat Pay v3 signature verification
            # For now, check that required fields exist
            if raw_data.get("out_trade_no"):
                return True
            logger.warning("WeChat callback missing out_trade_no")
            return False
        except Exception as e:
            logger.error(f"WeChat signature verification error: {e}")
            return False

    # Alipay: verify using Alipay SDK
    if payment_method == "ALIPAY":
        try:
            # TODO: Full Alipay signature verification
            if raw_data.get("out_trade_no"):
                return True
            logger.warning("Alipay callback missing out_trade_no")
            return False
        except Exception as e:
            logger.error(f"Alipay signature verification error: {e}")
            return False

    logger.warning(f"Unknown payment method: {payment_method}")
    return False


@celery_app.task(name="app.tasks.payment_tasks.cancel_expired_orders")
def cancel_expired_orders():
    """Periodic task: cancel orders that have been pending for over 30 minutes.

    This runs every 60 seconds via Celery Beat.
    Expired orders have their status changed to EXPIRED.
    For consultation bookings, also releases the time slot.
    """
    import asyncio

    async def _run():
        from app.core.database import AsyncSessionLocal
        from app.services import order_service

        async with AsyncSessionLocal() as db:
            try:
                count = await order_service.cancel_expired_orders(db)
                await db.commit()
                if count > 0:
                    logger.info(f"Cancelled {count} expired orders")
            except Exception as e:
                await db.rollback()
                logger.error(f"Cancel expired orders failed: {e}")

    loop = asyncio.new_event_loop()
    try:
        loop.run_until_complete(_run())
    finally:
        loop.close()
