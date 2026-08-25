#!/usr/bin/env python
"""同步法律数据到 Dify 知识库.

使用方法：

  # 1. 先在 Dify 创建知识库，获取 dataset_id
  # 2. 在 .env 中配置 DIFY_CASE_DATASET_KEY=dataset-xxxx
  # 3. 运行同步

  python -m app.cli.sync_to_dify --dataset-id <你的知识库ID>

  # 试运行（只同步 5 条）
  python -m app.cli.sync_to_dify --dataset-id <ID> --limit 5

  # 查看已上传文档数
  python -m app.cli.sync_to_dify --dataset-id <ID> --list
"""

import argparse
import asyncio
import logging
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger("dify-sync")


async def main():
    parser = argparse.ArgumentParser(description="律智云 → Dify 知识库同步工具")
    parser.add_argument("--dataset-id", required=True, help="Dify 知识库 ID（在 Dify 控制台 URL 中查看）")
    parser.add_argument("--api-key", help="Dify API Key（也可在 .env 中配置 DIFY_CASE_DATASET_KEY）")
    parser.add_argument("--limit", type=int, default=None, help="限制每种类型的上传数量（用于试运行）")
    parser.add_argument("--list", action="store_true", help="列出已上传的文档数")
    args = parser.parse_args()

    from app.utils.dify_sync import DifyKnowledgeSync, sync_all_to_dify

    if args.list:
        sync = DifyKnowledgeSync(dataset_id=args.dataset_id, api_key=args.api_key)
        try:
            docs = await sync.list_documents(limit=100)
            if isinstance(docs, dict):
                data = docs.get("data", [])
                total = docs.get("total", len(data) if isinstance(data, list) else "?")
            else:
                total = len(docs) if isinstance(docs, list) else "?"
            logger.info(f"知识库现有文档: {total} 条")
        finally:
            await sync.close()
        return

    # 全量同步
    result = await sync_all_to_dify(
        dataset_id=args.dataset_id,
        api_key=args.api_key,
        limit_per_type=args.limit,
    )
    logger.info(f"最终结果: {result}")


if __name__ == "__main__":
    asyncio.run(main())
