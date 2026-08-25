"""Application configuration loaded from environment variables."""
from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


ROOT_DIR = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(ROOT_DIR / ".env"),
        env_file_encoding="utf-8",
    )

    # Application
    APP_NAME: str = "律智云 LawCloud API"
    APP_VERSION: str = "0.1.0"
    DEBUG: bool = True
    ENVIRONMENT: str = "development"

    # Database
    DB_HOST: str = "localhost"
    DB_PORT: int = 3306
    DB_USER: str = "lawcloud"
    DB_PASSWORD: str = ""
    DB_NAME: str = "lawcloud"
    DB_POOL_SIZE: int = 20
    DB_MAX_OVERFLOW: int = 40

    @property
    def DATABASE_URL(self) -> str:
        return (
            f"mysql+asyncmy://{self.DB_USER}:{self.DB_PASSWORD}"
            f"@{self.DB_HOST}:{self.DB_PORT}/{self.DB_NAME}"
        )

    @property
    def DATABASE_URL_SYNC(self) -> str:
        return (
            f"mysql+pymysql://{self.DB_USER}:{self.DB_PASSWORD}"
            f"@{self.DB_HOST}:{self.DB_PORT}/{self.DB_NAME}"
        )

    # Redis
    REDIS_HOST: str = "192.168.95.101"
    REDIS_PORT: int = 6379
    REDIS_DB: int = 0
    REDIS_PASSWORD: str = ""

    @property
    def REDIS_URL(self) -> str:
        if self.REDIS_PASSWORD:
            return f"redis://:{self.REDIS_PASSWORD}@{self.REDIS_HOST}:{self.REDIS_PORT}/{self.REDIS_DB}"
        return f"redis://{self.REDIS_HOST}:{self.REDIS_PORT}/{self.REDIS_DB}"

    # JWT
    JWT_SECRET_KEY: str = ""
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 15
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7

    # RabbitMQ
    RABBITMQ_HOST: str = "localhost"
    RABBITMQ_PORT: int = 5672
    RABBITMQ_USER: str = "guest"
    RABBITMQ_PASSWORD: str = "guest"

    @property
    def RABBITMQ_URL(self) -> str:
        return f"amqp://{self.RABBITMQ_USER}:{self.RABBITMQ_PASSWORD}@{self.RABBITMQ_HOST}:{self.RABBITMQ_PORT}//"

    # Celery
    CELERY_BROKER_URL: str = ""
    CELERY_RESULT_BACKEND: str = ""

    # Elasticsearch
    ES_HOST: str = "localhost"
    ES_PORT: int = 9200

    @property
    def ES_URL(self) -> str:
        return f"http://{self.ES_HOST}:{self.ES_PORT}"

    # SMS (Alibaba Cloud Dypnsapi)
    SMS_ACCESS_KEY_ID: str = ""
    SMS_ACCESS_KEY_SECRET: str = ""
    SMS_SIGN_NAME: str = "速通互联验证码"
    SMS_TEMPLATE_CODE: str = "100001"
    SMS_ENDPOINT: str = "dypnsapi.aliyuncs.com"

    # Payment
    WECHAT_PAY_APP_ID: str = ""
    WECHAT_PAY_MCH_ID: str = ""
    WECHAT_PAY_API_KEY: str = ""
    WECHAT_PAY_API_V3_KEY: str = ""
    WECHAT_PAY_NOTIFY_URL: str = ""

    ALIPAY_APP_ID: str = ""
    ALIPAY_PRIVATE_KEY: str = ""
    ALIPAY_PUBLIC_KEY: str = ""
    ALIPAY_APP_PUBLIC_KEY: str = ""
    ALIPAY_GATEWAY: str = "https://openapi-sandbox.dl.alipaydev.com/gateway.do"
    ALIPAY_NOTIFY_URL: str = ""
    ALIPAY_RETURN_URL: str = ""
    PUBLIC_BASE_URL: str = ""

    # Object Storage (Alibaba OSS)
    OSS_ENDPOINT: str = ""
    OSS_ACCESS_KEY_ID: str = ""
    OSS_ACCESS_KEY_SECRET: str = ""
    OSS_BUCKET_NAME: str = "lawcloud"

    # Dify AI
    DIFY_API_BASE_URL: str = "https://api.dify.ai/v1"
    DIFY_LEGAL_ASSISTANT_KEY: str = ""
    DIFY_DOC_WORKBENCH_KEY: str = ""
    DIFY_CASE_DATASET_KEY: str = ""
    DIFY_CASE_DATASET_ID: str = ""

    @property
    def DIFY_API_URL(self) -> str:
        base_url = self.DIFY_API_BASE_URL.rstrip("/")
        if base_url.endswith("/v1"):
            return base_url
        return f"{base_url}/v1"

    @property
    def DIFY_LEGAL_ASSISTANT_API_KEY(self) -> str:
        return self.DIFY_LEGAL_ASSISTANT_KEY

    @property
    def DIFY_DOC_WORKBENCH_API_KEY(self) -> str:
        return self.DIFY_DOC_WORKBENCH_KEY

    @property
    def DIFY_CASE_DATASET_API_KEY(self) -> str:
        return self.DIFY_CASE_DATASET_KEY

    @property
    def DIFY_CASE_DATASET_RESOLVED_ID(self) -> str:
        return self.DIFY_CASE_DATASET_ID

    # Demo mode — 演示模式（自动通过律师认证、跳过实名验证等）
    DEMO_MODE: bool = True

    # CORS
    CORS_ORIGINS: list[str] = ["http://localhost:5173", "http://localhost:3000"]

    # OCR
    OCR_API_URL: str = ""
    OCR_API_KEY: str = ""

@lru_cache()
def get_settings() -> Settings:
    return Settings()
