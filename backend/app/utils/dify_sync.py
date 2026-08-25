"""MySQL 法律数据 → Dify 知识库 同步引擎.

使用 Dify Knowledge Base API (Datasets API) 批量导入文档.

前提：
  1. 已在 Dify 创建知识库，获取 dataset_id
  2. 已获取 Dify API Key（应用或知识库的 API Key）
  3. 在 .env 中配置 DIFY_CASE_DATASET_KEY

API 文档：https://docs.dify.ai/api-reference/knowledge-base
"""

import asyncio
import logging
from typing import Any

import httpx

from app.config import get_settings

logger = logging.getLogger(__name__)
settings = get_settings()


class DifyKnowledgeSync:
    """Dify 知识库同步器"""

    def __init__(self, dataset_id: str, api_key: str | None = None):
        self.dataset_id = dataset_id
        self.api_key = api_key or settings.DIFY_CASE_DATASET_API_KEY
        self.base_url = settings.DIFY_API_URL

        if not self.api_key:
            raise ValueError("DIFY_CASE_DATASET_KEY 未配置，请在 .env 中设置")

        self._client = httpx.AsyncClient(
            base_url=self.base_url,
            headers={
                "Authorization": f"Bearer {self.api_key}",
                "Content-Type": "application/json",
            },
            timeout=httpx.Timeout(120),
        )

    async def close(self):
        await self._client.aclose()

    # ── 知识库信息 ────────────────────────────────────

    async def get_dataset_info(self) -> dict:
        """获取知识库基本信息"""
        resp = await self._client.get(f"/datasets/{self.dataset_id}")
        resp.raise_for_status()
        return resp.json()

    async def list_documents(self, page: int = 1, limit: int = 50) -> dict:
        """列出知识库中文档"""
        resp = await self._client.get(
            f"/datasets/{self.dataset_id}/documents",
            params={"page": page, "limit": limit},
        )
        resp.raise_for_status()
        return resp.json()

    # ── 文档上传 ──────────────────────────────────────

    async def create_document_by_text(
        self,
        name: str,
        text: str,
        doc_type: str = "personal_document",
        indexing_technique: str = "economy",
    ) -> dict:
        """通过文本内容创建文档（适合中小型文档）

        Args:
            name: 文档名称（在 Dify 中显示）
            text: 文档全文
            doc_type: 文档类型（通常为 personal_document）
            indexing_technique: 索引方式 high_quality | economy
        """
        payload = {
            "name": name,
            "text": text,
            "doc_type": doc_type,
            "indexing_technique": "economy",
            "process_rule": {"mode": "automatic"},
        }

        resp = await self._client.post(
            f"/datasets/{self.dataset_id}/document/create-by-text",
            json=payload,
        )
        resp.raise_for_status()
        result = resp.json()
        logger.info(f"  ✅ 已上传: {name[:50]}... (id={result.get('document', {}).get('id', '?')})")
        return result

    async def batch_create_documents(
        self,
        documents: list[dict],
        delay: float = 1.0,
    ) -> dict:
        """批量创建文档 — 逐个上传并间隔延迟

        Args:
            documents: [{"name": ..., "text": ...}, ...]
            delay: 每个文档之间的延迟（秒），避免触发频率限制

        Returns:
            {"total": N, "success": N, "failed": N, "errors": [...]}
        """
        total = len(documents)
        success = 0
        failed = 0
        errors = []

        for i, doc in enumerate(documents):
            try:
                await self.create_document_by_text(
                    name=doc["name"],
                    text=doc["text"],
                    doc_type=doc.get("doc_type", "personal_document"),
                )
                success += 1
                logger.info(f"  [{i+1}/{total}] {doc['name'][:40]}... ✅")
            except Exception as e:
                failed += 1
                err_msg = f"{doc['name'][:40]}...: {e}"
                errors.append(err_msg)
                logger.warning(f"  [{i+1}/{total}] {err_msg}")

            await asyncio.sleep(delay)

        return {"total": total, "success": success, "failed": failed, "errors": errors}

    # ── 文档状态追踪 ──────────────────────────────────

    async def get_document_status(self, document_id: str) -> dict:
        """获取文档索引状态"""
        resp = await self._client.get(
            f"/datasets/{self.dataset_id}/documents/{document_id}"
        )
        resp.raise_for_status()
        return resp.json()

    async def wait_for_indexing(self, document_ids: list[str], timeout: int = 600) -> bool:
        """等待文档索引完成"""
        import time
        start = time.time()
        while time.time() - start < timeout:
            all_done = True
            for doc_id in document_ids:
                status = await self.get_document_status(doc_id)
                state = status.get("document", {}).get("indexing_status", "unknown")
                if state not in ("completed", "error"):
                    all_done = False
                    break
            if all_done:
                return True
            await asyncio.sleep(5)
        return False


# ══════════════════════════════════════════════════════════
# 从 MySQL 读取数据并同步
# ══════════════════════════════════════════════════════════


async def sync_regulations_to_dify(
    sync: DifyKnowledgeSync,
    limit: int | None = None,
) -> dict:
    """将 regulations 表同步到 Dify 知识库"""
    from sqlalchemy import select
    from app.core.database import AsyncSessionLocal
    from app.models.knowledge import Regulation

    logger.info("📋 开始同步法规到 Dify...")

    async with AsyncSessionLocal() as db:
        result = await db.execute(
            select(Regulation).order_by(Regulation.id).limit(limit)
        )
        regulations = result.scalars().all()

    documents = []
    for r in regulations:
        # 结构化命名：方便 Dify 中检索
        name = f"[法规] {r.title}"
        if r.document_number:
            name += f" ({r.document_number})"

        # 构建结构化文本
        text_parts = [
            f"# {r.title}",
            f"发布机关：{r.issuing_authority or '未知'}",
            f"文号：{r.document_number or '无'}",
            f"发布日期：{r.publish_date}" if r.publish_date else "",
            f"生效日期：{r.effective_date}" if r.effective_date else "",
            f"分类：{r.category or '综合'}",
            f"状态：{r.status or 'CURRENT'}",
            "",
            r.content or "",
        ]
        documents.append({
            "name": name,
            "text": "\n".join(text_parts),
            "doc_type": "personal_document",
        })

    logger.info(f"  共 {len(documents)} 条法规待上传")
    result = await sync.batch_create_documents(documents, delay=0.5)
    return result


async def sync_case_laws_to_dify(
    sync: DifyKnowledgeSync,
    limit: int | None = None,
) -> dict:
    """将 case_laws 表同步到 Dify 知识库"""
    from sqlalchemy import select
    from app.core.database import AsyncSessionLocal
    from app.models.knowledge import CaseLaw

    logger.info("⚖️  开始同步案例到 Dify...")

    async with AsyncSessionLocal() as db:
        result = await db.execute(
            select(CaseLaw).order_by(CaseLaw.id).limit(limit)
        )
        cases = result.scalars().all()

    documents = []
    for c in cases:
        name = f"[案例] {c.title}"
        if c.case_number:
            name += f" ({c.case_number})"

        text_parts = [
            f"# {c.title}",
            f"审理法院：{c.court or '未知'}",
            f"法院层级：{c.court_level or ''}",
            f"案号：{c.case_number or '无'}",
            f"案由：{c.cause_of_action or ''}",
            f"裁判日期：{c.judgment_date}" if c.judgment_date else "",
            f"省份：{c.province or ''}",
            f"年份：{c.year}" if c.year else "",
            f"案件类型：{c.case_type or '民事'}",
            "",
            c.content or "",
        ]
        documents.append({
            "name": name,
            "text": "\n".join(text_parts),
            "doc_type": "personal_document",
        })

    logger.info(f"  共 {len(documents)} 条案例待上传")
    result = await sync.batch_create_documents(documents, delay=0.5)
    return result


async def sync_all_to_dify(
    dataset_id: str,
    api_key: str | None = None,
    limit_per_type: int | None = None,
) -> dict:
    """全量同步 MySQL 法律数据到 Dify 知识库"""
    sync = DifyKnowledgeSync(dataset_id=dataset_id, api_key=api_key)

    try:
        # 验证连接
        info = await sync.get_dataset_info()
        ds_name = info.get("dataset", info.get("name", dataset_id))
        logger.info(f"✅ 已连接 Dify 知识库: {ds_name} (ID: {dataset_id})")

        # 同步法规
        reg_result = await sync_regulations_to_dify(sync, limit=limit_per_type)
        await asyncio.sleep(2)

        # 同步案例
        case_result = await sync_case_laws_to_dify(sync, limit=limit_per_type)

        total = {
            "regulations": reg_result,
            "case_laws": case_result,
            "total_success": reg_result["success"] + case_result["success"],
            "total_failed": reg_result["failed"] + case_result["failed"],
        }

        logger.info(f"🎉 同步完成! 成功={total['total_success']}, 失败={total['total_failed']}")
        return total
    finally:
        await sync.close()
