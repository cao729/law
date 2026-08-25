"""Sync MySQL legal data to Elasticsearch indexes.

Provides utilities to create ES indexes with Chinese-friendly mappings and
bulk-import regulations and case laws from the MySQL database into ES.

Usage:
    python -m app.utils.es_sync          # standalone: create indexes + sync all
    await sync_all_to_es(db_session)      # programmatic: sync all data
"""
import asyncio
import logging

from elasticsearch import AsyncElasticsearch, helpers
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
from sqlalchemy.orm import sessionmaker

from app.config import get_settings
from app.models.knowledge import CaseLaw, Regulation

logger = logging.getLogger(__name__)
settings = get_settings()

# ---------------------------------------------------------------------------
# Elasticsearch client
# ---------------------------------------------------------------------------


async def get_es_client() -> AsyncElasticsearch:
    """Get an async Elasticsearch client."""
    return AsyncElasticsearch(
        hosts=[f"http://{settings.ES_HOST}:{settings.ES_PORT}"],
        verify_certs=False,
    )


# ---------------------------------------------------------------------------
# Index definitions
# ---------------------------------------------------------------------------

REGULATIONS_MAPPING = {
    "settings": {
        "number_of_shards": 1,
        "number_of_replicas": 0,
        "refresh_interval": "1s",
    },
    "mappings": {
        "properties": {
            "id": {"type": "integer"},
            "title": {
                "type": "text",
                "analyzer": "standard",
                "fields": {
                    "keyword": {"type": "keyword", "ignore_above": 512},
                },
            },
            "issuing_authority": {
                "type": "text",
                "analyzer": "standard",
                "fields": {
                    "keyword": {"type": "keyword", "ignore_above": 256},
                },
            },
            "document_number": {
                "type": "keyword",
                "ignore_above": 128,
            },
            "publish_date": {"type": "date"},
            "effective_date": {"type": "date"},
            "category": {
                "type": "keyword",
                "ignore_above": 64,
            },
            "content": {
                "type": "text",
                "analyzer": "ik_max_word",
                "search_analyzer": "ik_smart",
                "fields": {
                    "keyword": {"type": "keyword", "ignore_above": 256},
                },
            },
            "status": {
                "type": "keyword",
                "ignore_above": 32,
            },
            "source_url": {
                "type": "keyword",
                "ignore_above": 512,
            },
            "created_at": {"type": "date"},
            "updated_at": {"type": "date"},
        }
    },
}
"""Mapping using IK Chinese word-segmentation analyzer for the content field.
If the IK plugin is not installed in the target ES cluster, index creation
will fail — the ``create_indexes`` helper falls back to ``standard`` in that
case.
"""

REGULATIONS_MAPPING_FALLBACK = {
    "settings": dict(REGULATIONS_MAPPING["settings"]),
    "mappings": {
        "properties": {
            **{
                k: v
                for k, v in REGULATIONS_MAPPING["mappings"]["properties"].items()
            },
            "content": {
                "type": "text",
                "analyzer": "standard",
                "fields": {
                    "keyword": {"type": "keyword", "ignore_above": 256},
                },
            },
        }
    },
}

CASE_LAWS_MAPPING = {
    "settings": {
        "number_of_shards": 1,
        "number_of_replicas": 0,
        "refresh_interval": "1s",
    },
    "mappings": {
        "properties": {
            "id": {"type": "integer"},
            "title": {
                "type": "text",
                "analyzer": "standard",
                "fields": {
                    "keyword": {"type": "keyword", "ignore_above": 512},
                },
            },
            "court": {
                "type": "text",
                "analyzer": "standard",
                "fields": {
                    "keyword": {"type": "keyword", "ignore_above": 128},
                },
            },
            "court_level": {
                "type": "keyword",
                "ignore_above": 32,
            },
            "case_number": {
                "type": "keyword",
                "ignore_above": 128,
            },
            "cause_of_action": {
                "type": "text",
                "analyzer": "standard",
                "fields": {
                    "keyword": {"type": "keyword", "ignore_above": 128},
                },
            },
            "judgment_date": {"type": "date"},
            "content": {
                "type": "text",
                "analyzer": "ik_max_word",
                "search_analyzer": "ik_smart",
                "fields": {
                    "keyword": {"type": "keyword", "ignore_above": 256},
                },
            },
            "province": {
                "type": "keyword",
                "ignore_above": 64,
            },
            "year": {"type": "integer"},
            "case_type": {
                "type": "keyword",
                "ignore_above": 64,
            },
            "is_guiding": {"type": "boolean"},
            "source_url": {
                "type": "keyword",
                "ignore_above": 512,
            },
            "embedding_id": {
                "type": "keyword",
                "ignore_above": 64,
            },
            "created_at": {"type": "date"},
            "updated_at": {"type": "date"},
        }
    },
}

CASE_LAWS_MAPPING_FALLBACK = {
    "settings": dict(CASE_LAWS_MAPPING["settings"]),
    "mappings": {
        "properties": {
            **{
                k: v
                for k, v in CASE_LAWS_MAPPING["mappings"]["properties"].items()
            },
            "content": {
                "type": "text",
                "analyzer": "standard",
                "fields": {
                    "keyword": {"type": "keyword", "ignore_above": 256},
                },
            },
        }
    },
}


# ---------------------------------------------------------------------------
# Index management
# ---------------------------------------------------------------------------


async def _create_index(
    es: AsyncElasticsearch,
    index_name: str,
    primary_mapping: dict,
    fallback_mapping: dict,
) -> None:
    """Create an ES index, falling back to ``standard`` analyzer if IK is unavailable."""
    exists = await es.indices.exists(index=index_name)
    if exists:
        logger.info("ES index %r already exists, deleting and recreating...", index_name)
        await es.indices.delete(index=index_name)

    try:
        await es.indices.create(index=index_name, body=primary_mapping)
        logger.info("ES index %r created with IK analyzer mapping.", index_name)
    except Exception:
        logger.warning(
            "IK analyzer not available for index %r — falling back to standard analyzer.",
            index_name,
        )
        await es.indices.create(index=index_name, body=fallback_mapping)
        logger.info("ES index %r created with standard analyzer mapping.", index_name)


async def create_indexes() -> None:
    """Create both ES indexes with proper mappings for Chinese text.

    Tries the IK Chinese word-segmentation analyzer first; falls back to the
    built-in ``standard`` analyzer when the IK plugin is not installed.
    """
    es = await get_es_client()
    try:
        await _create_index(es, "regulations", REGULATIONS_MAPPING, REGULATIONS_MAPPING_FALLBACK)
        await _create_index(es, "case_laws", CASE_LAWS_MAPPING, CASE_LAWS_MAPPING_FALLBACK)
    finally:
        await es.close()


# ---------------------------------------------------------------------------
# Document generators (helpers.bulk format)
# ---------------------------------------------------------------------------


def _regulation_docs(regulations: list[Regulation]) -> list[dict]:
    """Convert Regulation ORM objects to ES bulk-action dicts."""
    actions = []
    for r in regulations:
        actions.append({
            "_index": "regulations",
            "_id": str(r.id),
            "_source": {
                "id": r.id,
                "title": r.title,
                "issuing_authority": r.issuing_authority,
                "document_number": r.document_number,
                "publish_date": (
                    r.publish_date.isoformat() if r.publish_date else None
                ),
                "effective_date": (
                    r.effective_date.isoformat() if r.effective_date else None
                ),
                "category": r.category,
                "content": r.content,
                "status": r.status,
                "source_url": r.source_url,
                "created_at": (
                    r.created_at.isoformat() if r.created_at else None
                ),
                "updated_at": (
                    r.updated_at.isoformat() if r.updated_at else None
                ),
            },
        })
    return actions


def _case_law_docs(case_laws: list[CaseLaw]) -> list[dict]:
    """Convert CaseLaw ORM objects to ES bulk-action dicts."""
    actions = []
    for c in case_laws:
        actions.append({
            "_index": "case_laws",
            "_id": str(c.id),
            "_source": {
                "id": c.id,
                "title": c.title,
                "court": c.court,
                "court_level": c.court_level,
                "case_number": c.case_number,
                "cause_of_action": c.cause_of_action,
                "judgment_date": (
                    c.judgment_date.isoformat() if c.judgment_date else None
                ),
                "content": c.content,
                "province": c.province,
                "year": c.year,
                "case_type": c.case_type,
                "is_guiding": c.is_guiding,
                "source_url": c.source_url,
                "embedding_id": c.embedding_id,
                "created_at": (
                    c.created_at.isoformat() if c.created_at else None
                ),
                "updated_at": (
                    c.updated_at.isoformat() if c.updated_at else None
                ),
            },
        })
    return actions


# ---------------------------------------------------------------------------
# Bulk sync helpers
# ---------------------------------------------------------------------------


async def sync_regulations_to_es(
    regulations: list[Regulation],
    es: AsyncElasticsearch | None = None,
) -> int:
    """Bulk sync a batch of regulations to Elasticsearch.

    Returns the number of successfully indexed documents.
    """
    if not regulations:
        return 0

    close_on_exit = False
    if es is None:
        es = await get_es_client()
        close_on_exit = True

    try:
        actions = _regulation_docs(regulations)
        success, errors = await helpers.async_bulk(es, actions, raise_on_error=False)

        if errors:
            logger.warning("Regulations sync: %d errors during bulk indexing.", len(errors))
            for err in errors[:5]:  # log first 5 only
                logger.warning("  ES bulk error: %s", err)

        logger.info("Synced %d regulations to ES (success=%d, errors=%d).",
                     len(regulations), success, len(errors))
        return success
    finally:
        if close_on_exit:
            await es.close()


async def sync_case_laws_to_es(
    case_laws: list[CaseLaw],
    es: AsyncElasticsearch | None = None,
) -> int:
    """Bulk sync a batch of case laws to Elasticsearch.

    Returns the number of successfully indexed documents.
    """
    if not case_laws:
        return 0

    close_on_exit = False
    if es is None:
        es = await get_es_client()
        close_on_exit = True

    try:
        actions = _case_law_docs(case_laws)
        success, errors = await helpers.async_bulk(es, actions, raise_on_error=False)

        if errors:
            logger.warning("Case laws sync: %d errors during bulk indexing.", len(errors))
            for err in errors[:5]:
                logger.warning("  ES bulk error: %s", err)

        logger.info("Synced %d case laws to ES (success=%d, errors=%d).",
                     len(case_laws), success, len(errors))
        return success
    finally:
        if close_on_exit:
            await es.close()


# ---------------------------------------------------------------------------
# Full sync from MySQL
# ---------------------------------------------------------------------------


async def sync_all_to_es(db_session: AsyncSession) -> dict:
    """Read all regulations and case laws from MySQL and sync to Elasticsearch.

    This is the main entry point for initial or full re-indexing.
    Returns a dict with counts of synced documents.
    """
    # Create/fresh indexes
    await create_indexes()

    es = await get_es_client()
    try:
        # --- Regulations ---
        result = await db_session.execute(select(Regulation))
        regulations = result.scalars().all()
        reg_count = await sync_regulations_to_es(list(regulations), es=es)

        # --- Case laws ---
        result = await db_session.execute(select(CaseLaw))
        case_laws = result.scalars().all()
        case_count = await sync_case_laws_to_es(list(case_laws), es=es)

        logger.info(
            "Full ES sync complete: %d regulations, %d case laws.",
            reg_count,
            case_count,
        )
        return {"regulations": reg_count, "case_laws": case_count}
    finally:
        await es.close()


# ---------------------------------------------------------------------------
# Standalone CLI
# ---------------------------------------------------------------------------


async def _main() -> None:
    """Run sync as a standalone script."""
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    )

    engine = create_async_engine(settings.DATABASE_URL, echo=False)
    async_session = sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)

    async with async_session() as session:
        result = await sync_all_to_es(session)
        print(f"Sync complete: {result}")

    await engine.dispose()


if __name__ == "__main__":
    asyncio.run(_main())
