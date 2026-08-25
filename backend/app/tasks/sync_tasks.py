"""Periodic data sync — legal data scraping, third-party sync, tag recalculation."""
import logging

from app.tasks.celery_app import celery_app

logger = logging.getLogger(__name__)


@celery_app.task(name="app.tasks.sync_tasks.sync_legal_data")
def sync_legal_data(source: str = "all", keywords: str = ""):
    """Periodic: scrape legal regulations and case laws from public sources.

    Args:
        source: "regulations" | "cases" | "all"
        keywords: Comma-separated keywords to limit scope (empty = all)
    """
    import asyncio

    async def _run():
        from app.core.database import AsyncSessionLocal
        from app.services.legal_data_sync import BulkLegalDataSyncer
        async with AsyncSessionLocal() as db:
            syncer = BulkLegalDataSyncer(db=db)
            kw_list = [k.strip() for k in keywords.split(",") if k.strip()] if keywords else None
            try:
                if source == "regulations":
                    result = await syncer.sync_all_regulations(db)
                elif source == "cases":
                    result = await syncer.sync_all_case_laws(db)
                else:
                    result = await syncer.sync_all(db)
                await db.commit()
                logger.info(f"Legal data sync complete: {result}")
                return result
            except Exception as e:
                await db.rollback()
                logger.error(f"Legal data sync failed: {e}", exc_info=True)
                raise

    loop = asyncio.new_event_loop()
    try:
        return loop.run_until_complete(_run())
    finally:
        loop.close()


@celery_app.task(name="app.tasks.sync_tasks.sync_third_party_data")
def sync_third_party_data():
    """Periodic: scrape lawyer data from third-party sites (裁判文书网, 无讼, etc.).

    Iterates over all lawyers who have third_party_links configured,
    scrapes their case counts and years of experience, and updates profiles.
    """
    import asyncio

    async def _run():
        from app.core.database import AsyncSessionLocal
        from app.models.lawyer import ThirdPartyLink, LawyerProfile
        from sqlalchemy import select

        async with AsyncSessionLocal() as db:
            result = await db.execute(
                select(ThirdPartyLink).join(
                    LawyerProfile, LawyerProfile.id == ThirdPartyLink.lawyer_id
                ).where(LawyerProfile.verify_status == "APPROVED")
            )
            links = result.scalars().all()
            logger.info(f"Found {len(links)} third-party links to sync")

            updated = 0
            for link in links:
                try:
                    # Attempt to scrape the URL for case count
                    from app.utils.scraper import get_scraper
                    engine = get_scraper()
                    resp = await engine.get(link.url)
                    html = resp.text if resp else ""
                    if html:
                        # Count case references (simple heuristic)
                        case_indicators = ["案号", "审理", "判决", "裁定", "民事", "刑事", "行政"]
                        count = sum(html.count(ind) for ind in case_indicators)
                        link.scraped_cases_count = min(count, 9999)
                        link.scraped_years = max(1, count // 20)  # Rough estimate
                        updated += 1
                        logger.info(f"  Synced {link.platform_type} link for lawyer {link.lawyer_id}: {link.scraped_cases_count} cases")
                except Exception as e:
                    logger.warning(f"  Failed to scrape {link.url}: {e}")

            await db.commit()
            logger.info(f"Third-party sync complete: {updated}/{len(links)} links updated")

    loop = asyncio.new_event_loop()
    try:
        loop.run_until_complete(_run())
    finally:
        loop.close()


@celery_app.task(name="app.tasks.sync_tasks.recalculate_lawyer_tags")
def recalculate_lawyer_tags():
    """Periodic: recalculate lawyer smart tags based on reviews and case data.

    Tags are computed from:
    - Review ratings (professional, speed, attitude)
    - Case volume and win rate signals
    - Consultation completion rate
    """
    import asyncio

    async def _run():
        from app.core.database import AsyncSessionLocal
        from app.models.lawyer import LawyerProfile
        from app.services.review_service import recalculate_tags
        from sqlalchemy import select

        async with AsyncSessionLocal() as db:
            result = await db.execute(
                select(LawyerProfile).where(LawyerProfile.verify_status == "APPROVED")
            )
            profiles = result.scalars().all()
            logger.info(f"Recalculating tags for {len(profiles)} lawyers")

            for profile in profiles:
                try:
                    await recalculate_tags(db, profile.id)
                except Exception as e:
                    logger.warning(f"Tag recalculation failed for lawyer {profile.id}: {e}")

            await db.commit()
            logger.info("Lawyer tag recalculation complete")

    loop = asyncio.new_event_loop()
    try:
        loop.run_until_complete(_run())
    finally:
        loop.close()
