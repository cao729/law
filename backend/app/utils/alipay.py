"""Alipay 沙箱支付工具 — 生成支付链接、验签、回调处理.

支付宝沙箱环境: https://openapi.alipaydev.com/gateway.do
"""

import base64
import logging
import json
import time
from urllib.parse import quote_plus

from app.config import get_settings

logger = logging.getLogger(__name__)


def _gateway() -> str:
    settings = get_settings()
    return settings.ALIPAY_GATEWAY or "https://openapi-sandbox.dl.alipaydev.com/gateway.do"


def _settings():
    return get_settings()


def _base_url() -> str:
    settings = _settings()
    base_url = settings.PUBLIC_BASE_URL.strip()
    if base_url:
        return base_url.rstrip("/")

    for origin in settings.CORS_ORIGINS:
        if origin.startswith("http://") or origin.startswith("https://"):
            return origin.rstrip("/")
    return ""


def get_notify_url() -> str:
    settings = _settings()
    if settings.ALIPAY_NOTIFY_URL:
        return settings.ALIPAY_NOTIFY_URL
    base_url = _base_url()
    return f"{base_url}/api/v1/orders/alipay/notify" if base_url else ""


def get_return_url() -> str:
    settings = _settings()
    if settings.ALIPAY_RETURN_URL:
        return settings.ALIPAY_RETURN_URL
    base_url = _base_url()
    return f"{base_url}/payment/result" if base_url else ""


def _build_sign_string(params: dict) -> str:
    """构建待签名字符串（按 key 字母顺序）."""
    sorted_keys = sorted(params.keys())
    pairs = [
        f"{k}={params[k]}"
        for k in sorted_keys
        if k != "sign" and params[k] not in (None, "")
    ]
    return "&".join(pairs)


def _load_private_key(key_str: str):
    """加载私钥，自动尝试 PKCS#1 和 PKCS#8 格式."""
    from cryptography.hazmat.primitives import serialization
    from cryptography.hazmat.backends import default_backend

    key_str = key_str.strip()
    if not key_str.startswith("-----BEGIN "):
        # Try PKCS#8 first, then PKCS#1
        for label in ("PRIVATE KEY", "RSA PRIVATE KEY"):
            lines = [f"-----BEGIN {label}-----"]
            for i in range(0, len(key_str), 64):
                lines.append(key_str[i:i+64])
            lines.append(f"-----END {label}-----")
            pem = "\n".join(lines)
            try:
                return serialization.load_pem_private_key(
                    pem.encode(), password=None, backend=default_backend()
                )
            except Exception:
                continue
        raise ValueError("Cannot load private key in either PKCS#8 or PKCS#1 format")
    return serialization.load_pem_private_key(
        key_str.encode(), password=None, backend=default_backend()
    )


def _load_public_key(key_str: str):
    """加载公钥，自动补全 PEM 头尾."""
    from cryptography.hazmat.primitives import serialization
    from cryptography.hazmat.backends import default_backend

    key_str = key_str.strip()
    if not key_str.startswith("-----BEGIN "):
        lines = ["-----BEGIN PUBLIC KEY-----"]
        for i in range(0, len(key_str), 64):
            lines.append(key_str[i:i+64])
        lines.append("-----END PUBLIC KEY-----")
        pem = "\n".join(lines)
        return serialization.load_pem_public_key(pem.encode(), backend=default_backend())
    return serialization.load_pem_public_key(key_str.encode(), backend=default_backend())


def _rsa_sign(sign_string: str) -> str:
    """使用应用私钥 RSA-SHA256 签名."""
    try:
        from cryptography.hazmat.primitives import hashes
        from cryptography.hazmat.primitives.asymmetric import padding

        settings = _settings()
        private_key = _load_private_key(settings.ALIPAY_PRIVATE_KEY)
        signature = private_key.sign(
            sign_string.encode(),
            padding.PKCS1v15(),
            hashes.SHA256(),
        )
        return base64.b64encode(signature).decode()
    except ImportError:
        logger.error("cryptography not installed, cannot sign Alipay request")
        raise
    except Exception as e:
        logger.error(f"Alipay sign error: {e}")
        raise


def create_page_pay_url(
    out_trade_no: str,
    total_amount: str,
    subject: str,
    body: str = "",
    return_url: str = "",
) -> str:
    """生成支付宝电脑网站支付 URL（沙箱）.

    Args:
        out_trade_no: 商户订单号
        total_amount: 金额（元），如 "199.00"
        subject: 商品名称
        body: 商品描述
        return_url: 支付完成后跳转的前端页面
    """
    settings = _settings()
    if not all([settings.ALIPAY_APP_ID, settings.ALIPAY_PRIVATE_KEY, settings.ALIPAY_PUBLIC_KEY]):
        raise ValueError("Alipay 未配置（APP_ID / PRIVATE_KEY / PUBLIC_KEY）")

    notify_url = get_notify_url()
    return_url = return_url or get_return_url()

    biz_content = {
        "out_trade_no": out_trade_no,
        "total_amount": total_amount,
        "subject": subject,
        "body": body,
        "product_code": "FAST_INSTANT_TRADE_PAY",
    }

    import json
    params = {
        "app_id": settings.ALIPAY_APP_ID,
        "method": "alipay.trade.page.pay",
        "format": "JSON",
        "charset": "utf-8",
        "sign_type": "RSA2",
        "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
        "version": "1.0",
        "notify_url": notify_url,
        "return_url": return_url,
        "biz_content": json.dumps(biz_content, ensure_ascii=False, separators=(",", ":")),
    }

    sign_string = _build_sign_string(params)
    params["sign"] = _rsa_sign(sign_string)

    # Build final URL
    query_parts = [f"{k}={quote_plus(str(v))}" for k, v in params.items()]
    return f"{_gateway()}?{'&'.join(query_parts)}"


def create_qr_pay_url(
    out_trade_no: str,
    total_amount: str,
    subject: str,
) -> str:
    """生成支付宝扫码支付 URL（沙箱）."""
    settings = _settings()
    if not all([settings.ALIPAY_APP_ID, settings.ALIPAY_PRIVATE_KEY, settings.ALIPAY_PUBLIC_KEY]):
        raise ValueError("Alipay 未配置")

    biz_content = {
        "out_trade_no": out_trade_no,
        "total_amount": total_amount,
        "subject": subject,
    }

    import json
    params = {
        "app_id": settings.ALIPAY_APP_ID,
        "method": "alipay.trade.precreate",
        "format": "JSON",
        "charset": "utf-8",
        "sign_type": "RSA2",
        "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
        "version": "1.0",
        "notify_url": get_notify_url(),
        "biz_content": json.dumps(biz_content, ensure_ascii=False, separators=(",", ":")),
    }

    sign_string = _build_sign_string(params)
    params["sign"] = _rsa_sign(sign_string)

    query_parts = [f"{k}={quote_plus(str(v))}" for k, v in params.items()]
    return f"{_gateway()}?{'&'.join(query_parts)}"


def verify_notify_sign(params: dict) -> bool:
    """验证支付宝异步通知的签名."""
    settings = _settings()
    received_sign = params.get("sign", "")
    sign_type = params.get("sign_type", "RSA2")
    if sign_type != "RSA2":
        logger.warning(f"Unsupported Alipay sign_type: {sign_type}")
        return False

    sign_string = _build_sign_string(params)

    try:
        from cryptography.hazmat.primitives import hashes
        from cryptography.hazmat.primitives.asymmetric import padding

        public_key = _load_public_key(settings.ALIPAY_PUBLIC_KEY)
        signature = base64.b64decode(received_sign)
        public_key.verify(
            signature,
            sign_string.encode(),
            padding.PKCS1v15(),
            hashes.SHA256(),
        )
        return True
    except Exception as e:
        logger.error(f"Alipay signature verify error: {e}")
        return False


async def query_trade_status(out_trade_no: str) -> dict:
    """查询支付宝交易状态 (alipay.trade.query).

    Args:
        out_trade_no: 商户订单号

    Returns:
        {"trade_status": "WAIT_BUYER_PAY" | "TRADE_SUCCESS" | "TRADE_FINISHED" | "TRADE_CLOSED", ...}
        失败时返回 {"trade_status": "UNKNOWN"}
    """
    import httpx

    settings = _settings()
    if not all([settings.ALIPAY_APP_ID, settings.ALIPAY_PRIVATE_KEY]):
        raise ValueError("Alipay 未配置")

    biz_content = json.dumps({"out_trade_no": out_trade_no}, separators=(",", ":"))
    params = {
        "app_id": settings.ALIPAY_APP_ID,
        "method": "alipay.trade.query",
        "format": "JSON",
        "charset": "utf-8",
        "sign_type": "RSA2",
        "timestamp": time.strftime("%Y-%m-%d %H:%M:%S"),
        "version": "1.0",
        "biz_content": biz_content,
    }

    sign_string = _build_sign_string(params)
    params["sign"] = _rsa_sign(sign_string)

    async with httpx.AsyncClient(timeout=15) as client:
        try:
            resp = await client.post(_gateway(), data=params)
            resp_data = resp.json()
            response = resp_data.get("alipay_trade_query_response", {})
            trade_status = response.get("trade_status", "UNKNOWN")
            logger.info(f"Alipay trade query for {out_trade_no}: {trade_status}")
            return response
        except Exception as e:
            logger.error(f"Alipay trade query error for {out_trade_no}: {e}")
            return {"trade_status": "UNKNOWN"}
