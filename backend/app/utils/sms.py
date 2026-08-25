"""Alibaba Cloud SMS verification code service using Dypnsapi (SendSmsVerifyCode)."""
import logging

from alibabacloud_dypnsapi20170525.client import Client as DypnsapiClient
from alibabacloud_dypnsapi20170525 import models as dypnsapi_models
from alibabacloud_tea_openapi import models as open_api_models
from alibabacloud_tea_util import models as util_models

from app.config import get_settings

logger = logging.getLogger(__name__)


def _create_client() -> DypnsapiClient:
    """Create a Dypnsapi client using AccessKey credentials."""
    config = get_settings()
    api_config = open_api_models.Config(
        access_key_id=config.SMS_ACCESS_KEY_ID,
        access_key_secret=config.SMS_ACCESS_KEY_SECRET,
    )
    api_config.endpoint = config.SMS_ENDPOINT
    return DypnsapiClient(api_config)


async def send_sms_verify_code(phone: str, code: str) -> dict:
    """Send verification code via Alibaba Cloud Dypnsapi.

    The template_param must match the template's variable format.
    For template "100001" with sign "速通互联验证码", the param is
    {"code":"##code##","min":"5"} where ##code## is replaced with the actual code.

    Returns:
        dict: {"success": True/False, "message": "...", "request_id": "..."}
    """
    try:
        config = get_settings()
        client = _create_client()
        req = dypnsapi_models.SendSmsVerifyCodeRequest(
            sign_name=config.SMS_SIGN_NAME,
            template_code=config.SMS_TEMPLATE_CODE,
            phone_number=phone,
            template_param=f'{{"code":"{code}","min":"5"}}',
        )
        runtime = util_models.RuntimeOptions()

        resp = client.send_sms_verify_code_with_options(req, runtime)

        # resp.body is a SendSmsVerifyCodeResponseBody
        body = resp.body
        request_id = getattr(body, "request_id", None) or getattr(resp, "headers", {}).get("x-acs-request-id")
        if body.code == "OK":
            logger.info(f"SMS sent to {phone}, request_id={request_id}")
            return {"success": True, "message": "发送成功", "request_id": request_id}
        else:
            logger.warning(f"SMS failed for {phone}: code={body.code}, message={body.message}")
            return {"success": False, "message": body.message or "发送失败", "request_id": request_id}

    except Exception as e:
        logger.error(f"SMS exception for {phone}: {e}")
        # Fallback for development: if API fails, still generate a code
        # (the caller is responsible for storing the code in Redis)
        return {"success": False, "message": f"阿里云接口异常: {e}", "request_id": None}
