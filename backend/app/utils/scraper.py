"""通用网页爬虫引擎 — 反反爬、限速、重试、UA轮换、请求头伪装."""
import asyncio
import hashlib
import logging
import random
import time
from dataclasses import dataclass
from typing import Any, Callable, Optional

import httpx

logger = logging.getLogger(__name__)

# ── User-Agent 轮换池 ──────────────────────────────────
USER_AGENTS = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/125.0.0.0 Safari/537.36 Edg/125.0.0.0",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 14_5) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.4 Safari/605.1.15",
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:127.0) Gecko/20100101 Firefox/127.0",
]

# 公共请求头（模拟正常浏览器）
BASE_HEADERS = {
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8",
    "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
    "Accept-Encoding": "gzip, deflate",
    "Cache-Control": "no-cache",
    "Pragma": "no-cache",
    "Sec-Fetch-Dest": "document",
    "Sec-Fetch-Mode": "navigate",
    "Sec-Fetch-Site": "none",
    "Sec-Fetch-User": "?1",
    "Upgrade-Insecure-Requests": "1",
}


@dataclass
class ScraperConfig:
    """爬虫配置"""
    delay_min: float = 1.5        # 请求最小间隔（秒）
    delay_max: float = 3.0        # 请求最大间隔（秒）
    max_retries: int = 3           # 最大重试次数
    retry_delay: float = 5.0       # 重试间隔（秒）
    timeout: int = 30              # 请求超时（秒）
    concurrent_limit: int = 3      # 并发限制


class ScraperEngine:
    """通用爬虫引擎 — 限速、重试、反反爬"""

    def __init__(self, config: ScraperConfig | None = None):
        self.config = config or ScraperConfig()
        self._last_request_time = 0.0
        self._semaphore = asyncio.Semaphore(self.config.concurrent_limit)
        self._client: httpx.AsyncClient | None = None

    async def _get_client(self) -> httpx.AsyncClient:
        if self._client is None:
            self._client = httpx.AsyncClient(
                timeout=httpx.Timeout(self.config.timeout),
                follow_redirects=True,
                limits=httpx.Limits(max_connections=10),
            )
        return self._client

    def _build_headers(self, referer: str = "") -> dict:
        """构建随机请求头"""
        ua = random.choice(USER_AGENTS)
        headers = {**BASE_HEADERS, "User-Agent": ua}
        if referer:
            headers["Referer"] = referer
        return headers

    async def _rate_limit(self):
        """请求间隔控制"""
        now = time.time()
        elapsed = now - self._last_request_time
        min_delay = self.config.delay_min + random.uniform(0, self.config.delay_max - self.config.delay_min)
        if elapsed < min_delay:
            await asyncio.sleep(min_delay - elapsed)
        self._last_request_time = time.time()

    async def get(
        self,
        url: str,
        *,
        referer: str = "",
        params: dict | None = None,
        headers_extra: dict | None = None,
    ) -> httpx.Response:
        """GET 请求（带限速和重试）"""
        async with self._semaphore:
            await self._rate_limit()

            headers = self._build_headers(referer)
            if headers_extra:
                headers.update(headers_extra)

            client = await self._get_client()

            for attempt in range(self.config.max_retries):
                try:
                    resp = await client.get(url, headers=headers, params=params)
                    if resp.status_code == 429:
                        wait = self.config.retry_delay * (attempt + 1)
                        logger.warning(f"429 Rate limited, waiting {wait}s...")
                        await asyncio.sleep(wait)
                        continue
                    if resp.status_code >= 500:
                        await asyncio.sleep(self.config.retry_delay * (attempt + 1))
                        continue
                    resp.raise_for_status()
                    return resp
                except (httpx.TimeoutException, httpx.HTTPStatusError) as e:
                    if attempt == self.config.max_retries - 1:
                        raise
                    logger.warning(f"Request failed (attempt {attempt+1}): {url} — {e}")
                    await asyncio.sleep(self.config.retry_delay * (attempt + 1))

            raise RuntimeError(f"Max retries exceeded: {url}")

    async def post(
        self,
        url: str,
        *,
        json_data: dict | None = None,
        data: dict | None = None,
        referer: str = "",
        headers_extra: dict | None = None,
    ) -> httpx.Response:
        """POST 请求"""
        async with self._semaphore:
            await self._rate_limit()
            headers = self._build_headers(referer)
            headers["Content-Type"] = "application/json"
            if headers_extra:
                headers.update(headers_extra)

            client = await self._get_client()
            for attempt in range(self.config.max_retries):
                try:
                    resp = await client.post(url, headers=headers, json=json_data, data=data)
                    if resp.status_code == 429:
                        await asyncio.sleep(self.config.retry_delay * (attempt + 1))
                        continue
                    resp.raise_for_status()
                    return resp
                except httpx.TimeoutException:
                    if attempt == self.config.max_retries - 1: raise
                    await asyncio.sleep(self.config.retry_delay)

            raise RuntimeError(f"Max retries exceeded: {url}")

    async def close(self):
        if self._client:
            await self._client.aclose()
            self._client = None


# ── 全局单例 ───────────────────────────────────────────
_default_engine: ScraperEngine | None = None


def get_scraper() -> ScraperEngine:
    global _default_engine
    if _default_engine is None:
        _default_engine = ScraperEngine()
    return _default_engine
