"""Legal knowledge base service — full-text search, semantic search, and ES integration."""
import logging
import time
from typing import Any

from elasticsearch import AsyncElasticsearch
from sqlalchemy import select, func, or_
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.core.exceptions import NotFoundException
from app.models.knowledge import CaseLaw, Regulation

logger = logging.getLogger(__name__)
settings = get_settings()

# Cached Elasticsearch client
_es_client: AsyncElasticsearch | None = None
_es_init_attempted: bool = False

# Cache the last ping result to avoid pinging ES on every request
_last_ping_at: float = 0.0
_es_available: bool = False
_PING_TTL: float = 60.0  # seconds


def _get_es_client() -> AsyncElasticsearch | None:
    """Get or create the Elasticsearch async client."""
    global _es_client, _es_init_attempted
    if _es_init_attempted:
        return _es_client
    _es_init_attempted = True
    try:
        _es_client = AsyncElasticsearch(
            hosts=[f"http://{settings.ES_HOST}:{settings.ES_PORT}"],
            verify_certs=False,
        )
        logger.info("Elasticsearch client created for %s:%s", settings.ES_HOST, settings.ES_PORT)
    except Exception as e:
        logger.warning("Elasticsearch not available: %s. Falling back to MySQL search.", e)
        _es_client = None
    return _es_client


async def _es_ping() -> bool:
    """Check if Elasticsearch is reachable, with a TTL cache."""
    global _last_ping_at, _es_available

    now = time.monotonic()
    if now - _last_ping_at < _PING_TTL:
        return _es_available

    es = _get_es_client()
    if es is None:
        _es_available = False
        _last_ping_at = now
        return False

    try:
        _es_available = await es.ping()
    except Exception:
        _es_available = False

    _last_ping_at = now
    return _es_available


# ==================== Full-Text Search ====================


async def search_regulations(
    db: AsyncSession,
    keyword: str = "",
    category: str | None = None,
    authority: str | None = None,
    status: str = "CURRENT",
    page: int = 1,
    page_size: int = 20,
) -> tuple[list[Regulation], int]:
    """Full-text search for regulations with filters. Uses ES when available, falls back to MySQL."""

    # ---------- Elasticsearch path ----------
    if keyword and await _es_ping():
        try:
            es = _get_es_client()

            must_clauses: list[dict] = [
                {
                    "multi_match": {
                        "query": keyword,
                        "fields": ["title^3", "content", "issuing_authority^2"],
                        "type": "best_fields",
                        "operator": "or",
                    }
                }
            ]

            filter_clauses: list[dict] = []
            if category:
                filter_clauses.append({"term": {"category": category}})
            if authority:
                filter_clauses.append({"term": {"issuing_authority": authority}})
            if status:
                filter_clauses.append({"term": {"status": status}})

            body: dict[str, Any] = {
                "query": {
                    "bool": {
                        "must": must_clauses,
                        "filter": filter_clauses,
                    }
                },
                "highlight": {
                    "fields": {
                        "title": {
                            "number_of_fragments": 0,
                            "pre_tags": ["<em>"],
                            "post_tags": ["</em>"],
                        },
                        "content": {
                            "fragment_size": 200,
                            "number_of_fragments": 3,
                            "pre_tags": ["<em>"],
                            "post_tags": ["</em>"],
                        },
                        "issuing_authority": {
                            "number_of_fragments": 0,
                            "pre_tags": ["<em>"],
                            "post_tags": ["</em>"],
                        },
                    }
                },
                "from": (page - 1) * page_size,
                "size": page_size,
            }

            resp = await es.search(index="regulations", body=body)
            total = resp["hits"]["total"]["value"]
            es_hits = resp["hits"]["hits"]

            if not es_hits:
                return [], 0

            # Fetch ORM objects by ES result IDs, preserving ES order
            ids = [int(h["_id"]) for h in es_hits]
            highlights_map = {int(h["_id"]): h.get("highlight", {}) for h in es_hits}

            result = await db.execute(
                select(Regulation).where(Regulation.id.in_(ids))
            )
            items_map: dict[int, Regulation] = {r.id: r for r in result.scalars().all()}

            # Reorder to match ES score order
            items = [items_map[i] for i in ids if i in items_map]

            # Attach highlights as a transient attribute for API layer use
            for r in items:
                setattr(r, "_highlight", highlights_map.get(r.id, {}))

            logger.info(
                "ES regulations search: keyword=%r, total=%d, returned=%d",
                keyword,
                total,
                len(items),
            )
            return items, total

        except Exception as e:
            logger.error(f"ES regulations search failed: {e}. Falling back to MySQL.")

    # ---------- MySQL fallback ----------
    query = select(Regulation)

    if keyword:
        pattern = f"%{keyword}%"
        query = query.where(
            or_(
                Regulation.title.like(pattern),
                Regulation.content.like(pattern),
                Regulation.issuing_authority.like(pattern),
            )
        )
    if category:
        query = query.where(Regulation.category == category)
    if authority:
        query = query.where(Regulation.issuing_authority == authority)
    if status:
        query = query.where(Regulation.status == status)

    # Count
    count_query = select(func.count()).select_from(query.subquery())
    total = (await db.execute(count_query)).scalar() or 0

    # Paginate
    query = query.order_by(Regulation.publish_date.desc())
    query = query.offset((page - 1) * page_size).limit(page_size)
    result = await db.execute(query)
    items = result.scalars().all()

    return list(items), total


async def search_case_laws(
    db: AsyncSession,
    keyword: str = "",
    cause_of_action: str | None = None,
    court_level: str | None = None,
    province: str | None = None,
    year: int | None = None,
    page: int = 1,
    page_size: int = 20,
) -> tuple[list[CaseLaw], int]:
    """Full-text search for case laws with multi-dimensional filters. Uses ES when available."""

    # ---------- Elasticsearch path ----------
    if keyword and await _es_ping():
        try:
            es = _get_es_client()

            must_clauses: list[dict] = [
                {
                    "multi_match": {
                        "query": keyword,
                        "fields": [
                            "title^3",
                            "content",
                            "court^2",
                            "cause_of_action^2",
                            "case_number",
                        ],
                        "type": "best_fields",
                        "operator": "or",
                    }
                }
            ]

            filter_clauses: list[dict] = []
            if cause_of_action:
                filter_clauses.append({"term": {"cause_of_action": cause_of_action}})
            if court_level:
                filter_clauses.append({"term": {"court_level": court_level}})
            if province:
                filter_clauses.append({"term": {"province": province}})
            if year:
                filter_clauses.append({"term": {"year": year}})

            body: dict[str, Any] = {
                "query": {
                    "bool": {
                        "must": must_clauses,
                        "filter": filter_clauses,
                    }
                },
                "highlight": {
                    "fields": {
                        "title": {
                            "number_of_fragments": 0,
                            "pre_tags": ["<em>"],
                            "post_tags": ["</em>"],
                        },
                        "content": {
                            "fragment_size": 200,
                            "number_of_fragments": 3,
                            "pre_tags": ["<em>"],
                            "post_tags": ["</em>"],
                        },
                        "court": {
                            "number_of_fragments": 0,
                            "pre_tags": ["<em>"],
                            "post_tags": ["</em>"],
                        },
                        "cause_of_action": {
                            "number_of_fragments": 0,
                            "pre_tags": ["<em>"],
                            "post_tags": ["</em>"],
                        },
                    }
                },
                "from": (page - 1) * page_size,
                "size": page_size,
            }

            resp = await es.search(index="case_laws", body=body)
            total = resp["hits"]["total"]["value"]
            es_hits = resp["hits"]["hits"]

            if not es_hits:
                return [], 0

            # Fetch ORM objects by ES result IDs, preserving ES order
            ids = [int(h["_id"]) for h in es_hits]
            highlights_map = {int(h["_id"]): h.get("highlight", {}) for h in es_hits}

            result = await db.execute(
                select(CaseLaw).where(CaseLaw.id.in_(ids))
            )
            items_map: dict[int, CaseLaw] = {c.id: c for c in result.scalars().all()}

            # Reorder to match ES score order
            items = [items_map[i] for i in ids if i in items_map]

            # Attach highlights as a transient attribute for API layer use
            for c in items:
                setattr(c, "_highlight", highlights_map.get(c.id, {}))

            logger.info(
                "ES case laws search: keyword=%r, total=%d, returned=%d",
                keyword,
                total,
                len(items),
            )
            return items, total

        except Exception as e:
            logger.error(f"ES case laws search failed: {e}. Falling back to MySQL.")

    # ---------- MySQL fallback ----------
    query = select(CaseLaw)

    if keyword:
        pattern = f"%{keyword}%"
        query = query.where(
            or_(
                CaseLaw.title.like(pattern),
                CaseLaw.content.like(pattern),
                CaseLaw.court.like(pattern),
                CaseLaw.cause_of_action.like(pattern),
                CaseLaw.case_number.like(pattern),
            )
        )
    if cause_of_action:
        query = query.where(CaseLaw.cause_of_action == cause_of_action)
    if court_level:
        query = query.where(CaseLaw.court_level == court_level)
    if province:
        query = query.where(CaseLaw.province == province)
    if year:
        query = query.where(CaseLaw.year == year)

    # Count
    count_query = select(func.count()).select_from(query.subquery())
    total = (await db.execute(count_query)).scalar() or 0

    # Paginate
    query = query.order_by(CaseLaw.judgment_date.desc())
    query = query.offset((page - 1) * page_size).limit(page_size)
    result = await db.execute(query)
    items = result.scalars().all()

    return list(items), total


# ==================== AI Semantic Search ====================


async def semantic_search_cases(
    db: AsyncSession,
    description: str,
    limit: int = 10,
) -> list[dict]:
    """AI semantic search: describe a case and find similar cases.

    Uses ES multi_match with high fuzziness as an approximation of semantic
    similarity (vector embeddings not yet integrated). Falls back to MySQL
    LIKE search when ES is unavailable.
    """
    if not (10 <= len(description) <= 2000):
        from app.core.exceptions import BadRequestException
        raise BadRequestException("案情描述长度应在10~2000字之间")

    # ── Dify Embedding 向量检索 ──
    from app.config import get_settings
    settings = get_settings()
    ds_key = settings.DIFY_CASE_DATASET_API_KEY
    ds_id = settings.DIFY_CASE_DATASET_RESOLVED_ID
    if ds_key and ds_id:
        try:
            import httpx
            async with httpx.AsyncClient(timeout=30) as client:
                resp = await client.post(
                    f"{settings.DIFY_API_URL}/datasets/{ds_id}/retrieve",
                    headers={"Authorization": f"Bearer {ds_key}"},
                    json={"query": description, "retrieval_model": {"search_method": "semantic_search", "top_k": limit}},
                )
                if resp.status_code == 200:
                    data = resp.json()
                    records = data.get("records", []) or data.get("data", {}).get("records", [])
                    if records:
                        results = []
                        for rec in records[:limit]:
                            results.append({
                                "title": rec.get("doc_name", "") or rec.get("document_name", ""),
                                "snippet": (rec.get("content", "") or rec.get("segment", {}).get("content", ""))[:300],
                                "score": rec.get("score", 0),
                                "source": "dify-embedding",
                            })
                        if results:
                            return results
        except Exception:
            pass

    # ── 本地关键词匹配回退 ──
    import re

    # Extract Chinese keywords (2-4 character phrases), safe subset
    raw_kw = re.findall(r'[一-鿿]{2,4}', description)
    stops = {"原告","被告","法院","判决","本案","可以","对于","以及","或者","没有","什么","这个","那个","因为","所以","如果","虽然","但是","而且","之后","之前","已经","是否","如何","应当","需要","进行","一种","一个","其中","其他","上述","相关","问题","情况","处理","解决","规定","根据","按照","通过","经过"}
    keywords = list(dict.fromkeys([k for k in raw_kw if k not in stops]))[:15]

    if not keywords:
        return []

    # Build scored query using SQLAlchemy parameterized queries (no raw string interpolation)
    from sqlalchemy import case, or_ as sa_or, text

    score_parts = []
    filters = []
    for kw in keywords:
        pattern = f"%{kw}%"
        score_parts.append(case((CaseLaw.title.like(pattern, escape='\\'), 3), else_=0))
        score_parts.append(case((CaseLaw.cause_of_action.like(pattern, escape='\\'), 3), else_=0))
        score_parts.append(case((CaseLaw.content.like(pattern, escape='\\'), 1), else_=0))
        filters.append(CaseLaw.title.like(pattern, escape='\\'))
        filters.append(CaseLaw.cause_of_action.like(pattern, escape='\\'))
        filters.append(CaseLaw.content.like(pattern, escape='\\'))

    score_expr = score_parts[0]
    for sp in score_parts[1:]:
        score_expr = score_expr + sp

    query = select(
        CaseLaw.id,
        CaseLaw.title,
        CaseLaw.court,
        CaseLaw.case_number,
        CaseLaw.cause_of_action,
        CaseLaw.judgment_date,
        CaseLaw.content,
        score_expr.label("score"),
    ).where(sa_or(*filters)).order_by(text("score desc"), CaseLaw.judgment_date.desc()).limit(limit)

    result = await db.execute(query)
    rows = result.all()

    return [
        {
            "id": r.id,
            "score": round(float(r.score or 0), 1),
            "title": r.title,
            "court": r.court or "",
            "judgment_date": str(r.judgment_date) if r.judgment_date else "",
            "cause_of_action": r.cause_of_action or "",
            "case_number": r.case_number or "",
            "snippet": (r.content or "")[:300],
        }
        for r in rows
    ]


# ==================== Data Source ====================


async def get_regulation_categories(db: AsyncSession) -> list[str]:
    """Get distinct regulation categories from MySQL."""
    result = await db.execute(select(Regulation.category).distinct())
    return [r for r, in result if r]


async def get_cause_of_actions(db: AsyncSession) -> list[str]:
    """Get distinct case causes of action from MySQL for filter dropdowns."""
    result = await db.execute(select(CaseLaw.cause_of_action).distinct())
    return [r for r, in result if r]


async def get_regulation_detail(db: AsyncSession, regulation_id: int) -> dict:
    """Get full regulation detail by ID."""
    r = await db.get(Regulation, regulation_id)
    if r is None:
        raise NotFoundException("法规不存在")

    return {
        "id": r.id,
        "title": r.title,
        "issuing_authority": r.issuing_authority,
        "document_number": r.document_number,
        "publish_date": str(r.publish_date) if r.publish_date else None,
        "effective_date": str(r.effective_date) if r.effective_date else None,
        "category": r.category,
        "content": r.content,
        "status": r.status,
        "source_url": r.source_url,
    }


async def get_case_law_detail(db: AsyncSession, case_id: int) -> dict:
    """Get full case law detail by ID."""
    case = await db.get(CaseLaw, case_id)
    if case is None:
        raise NotFoundException("案例不存在")

    return {
        "id": case.id,
        "title": case.title,
        "court": case.court,
        "court_level": case.court_level,
        "case_number": case.case_number,
        "cause_of_action": case.cause_of_action,
        "judgment_date": str(case.judgment_date) if case.judgment_date else None,
        "content": case.content,
        "province": case.province,
        "year": case.year,
        "case_type": case.case_type,
        "is_guiding": case.is_guiding,
        "source_url": case.source_url,
    }
