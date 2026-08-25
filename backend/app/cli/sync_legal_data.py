#!/usr/bin/env python
"""法律数据同步命令行工具.

用法：
  # 全量同步（从线上爬取 + GitHub数据集）
  python -m app.cli.sync_legal_data --source all

  # 只同步法规
  python -m app.cli.sync_legal_data --source regulations --keyword "民法典,刑法"

  # 只同步案例，限制每个关键词爬取数量
  python -m app.cli.sync_legal_data --source cases --limit 5

  # 离线模式：只从本地SQL文件导入示例数据
  python -m app.cli.sync_legal_data --source seed

  # 初始化 ES 索引
  python -m app.cli.sync_legal_data --init-es
"""

import argparse
import asyncio
import logging
import os
import sys

# Add backend to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(name)s: %(message)s")
logger = logging.getLogger("legal-sync")


async def main():
    parser = argparse.ArgumentParser(description="律智云 — 法律数据同步工具")
    parser.add_argument("--source", choices=["all", "regulations", "cases", "seed", "init-es"],
                        default="all", help="同步数据源 (默认: all)")
    parser.add_argument("--keyword", type=str, default="",
                        help="指定关键词，多个用逗号分隔")
    parser.add_argument("--limit", type=int, default=10,
                        help="每个关键词爬取数量上限 (默认: 10)")
    parser.add_argument("--es-host", type=str, default="localhost:9200",
                        help="ES 地址 (默认: localhost:9200)")
    parser.add_argument("--seed-only", action="store_true",
                        help="仅导入本地示例数据（不爬网）")
    args = parser.parse_args()

    # ── 初始化 ES 索引 ──────────────────────────────────
    if args.source == "init-es":
        await init_es_indices(args.es_host)
        return

    # ── 获取数据库会话 ──────────────────────────────────
    from app.core.database import AsyncSessionLocal
    from app.services.legal_data_sync import BulkLegalDataSyncer

    async with AsyncSessionLocal() as db:
        keywords = [k.strip() for k in args.keyword.split(",") if k.strip()] if args.keyword else None

        try:
            if args.source == "seed":
                from app.cli.seed_data_large import seed_large
                await seed_large(db)
                await db.commit()
                # Also sync seed data to ES
                try:
                    syncer = BulkLegalDataSyncer(db=db)
                    await syncer._sync_all_to_es(db)
                except Exception:
                    pass
                result = {"seeded": "ok"}
                return result
            else:
                # Use BulkLegalDataSyncer for exhaustive crawling
                syncer = BulkLegalDataSyncer(db=db)

                if args.source == "regulations":
                    result = await syncer.sync_all_regulations(db)
                elif args.source == "cases":
                    result = await syncer.sync_all_case_laws(db)
                else:  # all
                    result = await syncer.sync_all(db)

            logger.info(f"Sync complete: {result}")
            await db.commit()

        except Exception as e:
            logger.error(f"Sync failed: {e}", exc_info=True)
            await db.rollback()


async def seed_sample_data(db):
    """导入本地示例数据（SQL 方式）"""
    from app.models.knowledge import Regulation, CaseLaw
    from sqlalchemy import select, func

    # 检查是否已有数据
    cnt = await db.execute(select(func.count(Regulation.id)))
    if cnt.scalar() > 0:
        logger.info(f"Database already has {cnt.scalar()} regulations, skipping seed")
        return

    # 法规种子数据
    regulations = [
        Regulation(title="中华人民共和国民法典", issuing_authority="全国人民代表大会",
                   document_number="主席令第45号", publish_date=date(2020, 5, 28),
                   effective_date=date(2021, 1, 1), category="民事",
                   content=get_civil_code_content(), status="CURRENT"),
        Regulation(title="中华人民共和国劳动合同法", issuing_authority="全国人民代表大会常务委员会",
                   document_number="主席令第65号", publish_date=date(2007, 6, 29),
                   effective_date=date(2008, 1, 1), category="劳动",
                   content=get_labor_law_content(), status="CURRENT"),
        Regulation(title="最高人民法院关于适用《中华人民共和国民法典》婚姻家庭编的解释（一）",
                   issuing_authority="最高人民法院", document_number="法释〔2020〕22号",
                   publish_date=date(2020, 12, 29), effective_date=date(2021, 1, 1),
                   category="婚姻家事", content=get_marriage_interpretation(), status="CURRENT"),
    ]
    for r in regulations:
        db.add(r)

    # 案例种子数据
    cases = [
        CaseLaw(title="张三与某某房地产开发有限公司商品房买卖合同纠纷案",
                court="北京市第三中级人民法院", court_level="MIDDLE",
                case_number="(2023)京03民终12345号", cause_of_action="合同纠纷",
                judgment_date=date(2023, 6, 15), content=get_case_content_1(),
                province="北京", year=2023, case_type="民事", is_guiding=False),
        CaseLaw(title="李某某与王某某离婚纠纷案",
                court="上海市第一中级人民法院", court_level="MIDDLE",
                case_number="(2024)沪01民终23456号", cause_of_action="婚姻家事",
                judgment_date=date(2024, 3, 20), content=get_case_content_2(),
                province="上海", year=2024, case_type="民事", is_guiding=False),
        CaseLaw(title="深圳市某某科技有限公司与刘某劳动合同纠纷案",
                court="广东省深圳市中级人民法院", court_level="MIDDLE",
                case_number="(2024)粤03民终34567号", cause_of_action="劳动仲裁",
                judgment_date=date(2024, 1, 20), content=get_case_content_3(),
                province="广东", year=2024, case_type="民事", is_guiding=False),
    ]
    for c in cases:
        db.add(c)

    await db.flush()
    logger.info(f"Seeded {len(regulations)} regulations + {len(cases)} case laws")

    # 同步到 ES（如果可用）
    try:
        from app.utils.es_sync import sync_regulations_to_es, sync_case_laws_to_es, get_es_client
        es = await get_es_client()
        try:
            regs = await db.execute(select(Regulation))
            await sync_regulations_to_es(list(regs.scalars().all()), es=es)
            cases = await db.execute(select(CaseLaw))
            await sync_case_laws_to_es(list(cases.scalars().all()), es=es)
        finally:
            await es.close()
    except Exception as e:
        logger.warning(f"ES sync skipped: {e}")


async def init_es_indices(es_host: str = "localhost:9200"):
    """初始化 Elasticsearch 索引映射"""
    try:
        from elasticsearch import AsyncElasticsearch
        es = AsyncElasticsearch(f"http://{es_host}")

        # Regulations index
        if not await es.indices.exists(index="regulations"):
            await es.indices.create(index="regulations", body={
                "mappings": {
                    "properties": {
                        "title": {"type": "text", "analyzer": "ik_max_word"},
                        "content": {"type": "text", "analyzer": "ik_max_word"},
                        "issuing_authority": {"type": "keyword"},
                        "category": {"type": "keyword"},
                        "publish_date": {"type": "date"},
                        "status": {"type": "keyword"},
                    }
                }
            })
            logger.info("Created ES index: regulations")

        # Case laws index
        if not await es.indices.exists(index="case_laws"):
            await es.indices.create(index="case_laws", body={
                "mappings": {
                    "properties": {
                        "title": {"type": "text", "analyzer": "ik_max_word"},
                        "content": {"type": "text", "analyzer": "ik_max_word"},
                        "court": {"type": "keyword"},
                        "court_level": {"type": "keyword"},
                        "case_number": {"type": "keyword"},
                        "cause_of_action": {"type": "keyword"},
                        "judgment_date": {"type": "date"},
                        "province": {"type": "keyword"},
                        "year": {"type": "integer"},
                    }
                }
            })
            logger.info("Created ES index: case_laws")

        await es.close()
        logger.info("ES indices initialized successfully")
    except Exception as e:
        logger.error(f"ES init failed: {e}")
        logger.info("Skipping ES setup — falling back to MySQL-only search")


from datetime import date  # noqa: E402


def get_civil_code_content():
    return """第一条 为了保护民事主体的合法权益，调整民事关系，维护社会和经济秩序，适应中国特色社会主义发展要求，弘扬社会主义核心价值观，根据宪法，制定本法。

第二条 民法调整平等主体的自然人、法人和非法人组织之间的人身关系和财产关系。

第三条 民事主体的人身权利、财产权利以及其他合法权益受法律保护，任何组织或者个人不得侵犯。

第四条 民事主体在民事活动中的法律地位一律平等。

第五条 民事主体从事民事活动，应当遵循自愿原则，按照自己的意思设立、变更、终止民事法律关系。

第五百七十七条 当事人一方不履行合同义务或者履行合同义务不符合约定的，应当承担继续履行、采取补救措施或者赔偿损失等违约责任。

第一千零七十九条 夫妻一方要求离婚的，可以由有关组织进行调解或者直接向人民法院提起离婚诉讼。人民法院审理离婚案件，应当进行调解；如果感情确已破裂，调解无效的，应当准予离婚。

第一千零八十七条 离婚时，夫妻的共同财产由双方协议处理；协议不成的，由人民法院根据财产的具体情况，按照照顾子女、女方和无过错方权益的原则判决。"""


def get_labor_law_content():
    return """第一条 为了完善劳动合同制度，明确劳动合同双方当事人的权利和义务，保护劳动者的合法权益，构建和发展和谐稳定的劳动关系，制定本法。

第二条 中华人民共和国境内的企业、个体经济组织、民办非企业单位等组织与劳动者建立劳动关系，订立、履行、变更、解除或者终止劳动合同，适用本法。

第四十六条 有下列情形之一的，用人单位应当向劳动者支付经济补偿：（一）劳动者依照本法第三十八条规定解除劳动合同的；（二）用人单位依照本法第三十六条规定向劳动者提出解除劳动合同并与劳动者协商一致解除劳动合同的；（三）用人单位依照本法第四十条规定解除劳动合同的；（四）用人单位依照本法第四十一条第一款规定解除劳动合同的；（五）除用人单位维持或者提高劳动合同约定条件续订劳动合同，劳动者不同意续订的情形外，依照本法第四十四条第一项规定终止固定期限劳动合同的；（六）依照本法第四十四条第四项、第五项规定终止劳动合同的；（七）法律、行政法规规定的其他情形。

第四十七条 经济补偿按劳动者在本单位工作的年限，每满一年支付一个月工资的标准向劳动者支付。六个月以上不满一年的，按一年计算；不满六个月的，向劳动者支付半个月工资的经济补偿。"""


def get_marriage_interpretation():
    return """为正确审理婚姻家庭纠纷案件，根据《中华人民共和国民法典》《中华人民共和国民事诉讼法》等相关法律规定，结合审判实践，制定本解释。

第一条 持续性、经常性的家庭暴力，可以认定为民法典第一千零四十二条、第一千零七十九条、第一千零九十一条所称的"虐待"。

第五条 当事人请求返还按照习俗给付的彩礼的，如果查明属于以下情形，人民法院应当予以支持：（一）双方未办理结婚登记手续；（二）双方办理结婚登记手续但确未共同生活；（三）婚前给付并导致给付人生活困难。适用前款第二项、第三项的规定，应当以双方离婚为条件。"""


def get_case_content_1():
    return """原告张三与被告某某房地产公司签订《商品房买卖合同》，约定购买位于北京市朝阳区某楼盘房屋一套。合同签订后，原告依约支付了全部购房款，但被告未按约定时间交付房屋。原告多次催告无果后诉至法院，请求判令被告交付房屋并支付逾期交房违约金。

法院经审理认为：双方签订的《商品房买卖合同》合法有效，双方均应按照约定履行义务。被告未按合同约定时间交付房屋，已构成违约。依据《中华人民共和国民法典》第五百七十七条、第五百八十四条的规定，判决如下：

一、被告于本判决生效之日起三十日内向原告交付合同约定的房屋；
二、被告于本判决生效之日起十日内向原告支付逾期交房违约金156,000元；
三、驳回原告的其他诉讼请求。

案件受理费3,420元，由被告承担。本判决为终审判决。"""


def get_case_content_2():
    return """上诉人李某某与被上诉人王某某于2015年登记结婚，婚后育有一子。双方因性格不合、家庭琐事等原因经常发生争吵，自2022年起分居至今。李某某诉请离婚并要求分割夫妻共同财产。

法院经审理认为：
一、双方因感情不和分居已满两年，经调解无效，符合《民法典》第一千零七十九条规定的准予离婚情形，夫妻感情确已破裂，准予离婚。
二、关于财产分割，双方名下的房产、存款等共计约800万元属于夫妻共同财产，按照照顾子女和女方权益的原则予以分割。
三、婚生子由王某某抚养，李某某每月支付抚养费3000元至子女年满十八周岁。
四、李某某每月可探视子女两次，具体时间由双方协商。

案件受理费15,000元，双方各负担一半。"""


def get_case_content_3():
    return """刘某于2020年3月入职深圳某科技公司，担任软件工程师，月薪25000元。2023年8月，公司以"业务调整"为由解除与刘某的劳动合同，但未支付经济补偿金。刘某遂申请劳动仲裁，仲裁裁决公司支付经济补偿金87500元。公司不服，向法院提起诉讼。

法院认为：
一、公司单方解除劳动合同，属于《劳动合同法》第四十条第三项规定的"劳动合同订立时所依据的客观情况发生重大变化，致使劳动合同无法履行"的情形，依法应支付经济补偿。
二、刘某在公司工作满3年5个月，根据《劳动合同法》第四十七条，应按4个月工资标准计算经济补偿，即25000×4=100000元。仲裁裁决计算有误，本院予以纠正。
三、公司以"业务调整"为由解除合同但未提前三十日书面通知，还应额外支付一个月工资的代通知金25000元。

判决如下：
一、公司于判决生效之日起十日内支付刘某经济补偿金100000元；
二、公司于判决生效之日起十日内支付刘某代通知金25000元；
三、驳回公司的诉讼请求。"""


if __name__ == "__main__":
    asyncio.run(main())
