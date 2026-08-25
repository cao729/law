"""法律数据爬虫适配器 — 各数据源解析器.

支持的数据源：
  - 国家法律法规数据库 (flk.npc.gov.cn)
  - 中国裁判文书网 (wenshu.court.gov.cn)
  - OpenLaw (openlaw.cn) — 公开法律数据
  - GitHub 公开数据集 (备用)
"""

import asyncio
import hashlib
import json
import logging
import re
from datetime import date, datetime
from typing import Any

from bs4 import BeautifulSoup

from app.utils.scraper import ScraperEngine, get_scraper

logger = logging.getLogger(__name__)


# ══════════════════════════════════════════════════════════
# 1. 国家法律法规数据库 — flk.npc.gov.cn
# ══════════════════════════════════════════════════════════

FLK_BASE = "https://flk.npc.gov.cn"
FLK_SEARCH = f"{FLK_BASE}/api/"


class FLKScraper:
    """国家法律法规数据库爬虫"""

    def __init__(self, engine: ScraperEngine | None = None):
        self.engine = engine or get_scraper()

    async def search_laws(
        self,
        keyword: str = "",
        law_type: str = "flfg",  # flfg=法律法规, fagz=行政法规, sfjs=司法解释
        page: int = 1,
        page_size: int = 20,
    ) -> list[dict]:
        """搜索法规列表"""
        url = f"{FLK_BASE}/api/search"
        params = {
            "type": law_type,
            "keyword": keyword,
            "page": page,
            "size": page_size,
        }
        try:
            resp = await self.engine.get(url, params=params, referer=FLK_BASE)
            text = resp.text.strip()
            if not text or text.startswith("<"):
                logger.debug(f"FLK returned HTML (not JSON), skipping")
                return []
            data = resp.json()
            return self._parse_search_results(data)
        except Exception as e:
            logger.debug(f"FLK search skipped ({type(e).__name__})")
            return []

    def _parse_search_results(self, data: dict) -> list[dict]:
        results = []
        items = data.get("data", {}).get("list", [])
        for item in items:
            results.append({
                "source": "flk.npc.gov.cn",
                "source_id": item.get("id", ""),
                "title": item.get("title", ""),
                "issuing_authority": item.get("office", ""),
                "document_number": item.get("documentNumber", ""),
                "publish_date": self._parse_date(item.get("publish", "")),
                "effective_date": self._parse_date(item.get("effective", "")),
                "category": self._infer_category(item.get("title", "")),
                "status": item.get("status", "CURRENT"),
                "content": "",  # 需要详情页获取
            })
        return results

    async def get_law_detail(self, law_id: str) -> str:
        """获取法规全文"""
        url = f"{FLK_BASE}/api/detail"
        try:
            resp = await self.engine.get(url, params={"id": law_id}, referer=FLK_BASE)
            data = resp.json()
            return data.get("data", {}).get("content", "")
        except Exception as e:
            logger.warning(f"FLK detail failed for {law_id}: {e}")
            return ""

    def _parse_date(self, s: str) -> date | None:
        for fmt in ["%Y-%m-%d", "%Y%m%d", "%Y年%m月%d日"]:
            try:
                return datetime.strptime(s.strip(), fmt).date()
            except ValueError:
                continue
        return None

    def _infer_category(self, title: str) -> str:
        mapping = {
            "民事": "民事", "婚姻": "婚姻家事", "合同": "合同纠纷",
            "劳动": "劳动", "刑事": "刑事", "行政": "行政",
            "公司": "公司法务", "知识": "知识产权", "税务": "税务",
            "环境": "环境能源", "建设": "建设工程", "金融": "金融证券",
        }
        for kw, cat in mapping.items():
            if kw in title:
                return cat
        return "综合"


# ══════════════════════════════════════════════════════════
# 2. 中国裁判文书网 — wenshu.court.gov.cn
# ══════════════════════════════════════════════════════════

WENSHU_BASE = "https://wenshu.court.gov.cn"


class WenShuScraper:
    """裁判文书网爬虫 — 需要处理反爬机制"""

    def __init__(self, engine: ScraperEngine | None = None):
        self.engine = engine or get_scraper()

    async def search_cases(
        self,
        keyword: str = "",
        case_type: str = "民事案件",
        court_level: str = "",
        province: str = "",
        page: int = 1,
        page_size: int = 20,
    ) -> list[dict]:
        """
        搜索裁判文书

        注意：裁判文书网有严格的反爬机制（验证码、请求签名）。
        这里提供一个基于其公开搜索接口的稳健实现。
        """
        url = f"{WENSHU_BASE}/website/wenshu/181217BMTKHNT2W0/index.html"

        # 搜索参数（裁判文书网固定格式）
        params = {
            "pageId": hashlib.md5(f"search_{keyword}_{page}".encode()).hexdigest()[:16],
            "s21": keyword,
            "s8": "02" if case_type == "刑事案件" else "01",
            "page": str(page),
        }

        try:
            resp = await self.engine.get(
                url,
                params=params,
                referer=WENSHU_BASE,
                headers_extra={"X-Requested-With": "XMLHttpRequest"},
            )
            # 裁判文书网返回的是特殊格式，需要解析
            return self._parse_wenshu_response(resp.text, keyword)
        except Exception as e:
            logger.warning(f"WenShu search failed for '{keyword}': {e}")
            return []

    def _parse_wenshu_response(self, html: str, keyword: str) -> list[dict]:
        """解析裁判文书网搜索结果页"""
        soup = BeautifulSoup(html, "html.parser")
        results = []
        for item in soup.select(".caseItem"):
            try:
                title_el = item.select_one(".caseItemTitle")
                court_el = item.select_one(".caseItemCourt")
                date_el = item.select_one(".caseItemDate")
                case_num = item.select_one(".caseItemNum")

                results.append({
                    "source": "wenshu.court.gov.cn",
                    "source_id": hashlib.md5(
                        (title_el.text if title_el else "").encode()
                    ).hexdigest()[:16],
                    "title": title_el.text.strip() if title_el else "",
                    "court": court_el.text.strip() if court_el else "",
                    "case_number": case_num.text.strip() if case_num else "",
                    "judgment_date": self._parse_date(date_el.text if date_el else ""),
                    "cause_of_action": keyword,
                    "content": "",  # 需要详情页获取完整裁判文书
                })
            except Exception as e:
                logger.debug(f"Parse wenshu item error: {e}")
        return results

    def _parse_date(self, s: str) -> date | None:
        try:
            return datetime.strptime(s.strip(), "%Y-%m-%d").date()
        except ValueError:
            pass
        try:
            return datetime.strptime(s.strip(), "%Y年%m月%d日").date()
        except ValueError:
            return None


# ══════════════════════════════════════════════════════════
# 3. OpenLaw — openlaw.cn（公开API）
# ══════════════════════════════════════════════════════════

OPENLAW_SEARCH = "https://openlaw.cn/api/v1"


class OpenLawScraper:
    """OpenLaw 公开数据爬虫"""

    def __init__(self, engine: ScraperEngine | None = None):
        self.engine = engine or get_scraper()

    async def search_cases(
        self,
        keyword: str = "",
        court_level: str = "",
        page: int = 1,
        page_size: int = 20,
    ) -> list[dict]:
        """搜索 OpenLaw 案例"""
        url = f"{OPENLAW_SEARCH}/search/judgment"

        try:
            resp = await self.engine.post(
                url,
                json_data={
                    "keyword": keyword,
                    "courtLevel": court_level,
                    "page": page,
                    "size": page_size,
                },
                referer="https://openlaw.cn",
            )
            data = resp.json()
            return self._parse_results(data.get("data", {}))
        except Exception as e:
            logger.warning(f"OpenLaw search failed: {e}")
            return []

    async def get_case_detail(self, case_id: str) -> str:
        """获取案例全文"""
        url = f"{OPENLAW_SEARCH}/judgment/{case_id}"
        try:
            resp = await self.engine.get(url, referer="https://openlaw.cn")
            data = resp.json()
            return data.get("data", {}).get("content", "")
        except Exception:
            return ""

    def _parse_results(self, data: dict) -> list[dict]:
        results = []
        items = data.get("items", data.get("list", []))
        for item in items:
            results.append({
                "source": "openlaw.cn",
                "source_id": str(item.get("id", item.get("judgmentId", ""))),
                "title": item.get("title", item.get("caseName", "")),
                "court": item.get("court", item.get("courtName", "")),
                "court_level": self._map_court_level(item.get("courtLevel", item.get("courtName", ""))),
                "case_number": item.get("caseNumber", item.get("judgmentNo", "")),
                "cause_of_action": item.get("causeOfAction", item.get("caseType", "")),
                "judgment_date": self._parse_date(item.get("judgmentDate", "")),
                "province": item.get("province", ""),
                "year": self._extract_year(item.get("judgmentDate", "")),
                "content": item.get("content", item.get("fullText", "")),
            })
        return results

    def _map_court_level(self, name: str) -> str:
        if "最高" in name: return "SUPREME"
        if "高级" in name: return "HIGH"
        if "中级" in name: return "MIDDLE"
        if "基层" in name: return "BASIC"
        return ""

    def _parse_date(self, s: str) -> date | None:
        for fmt in ["%Y-%m-%d", "%Y/%m/%d", "%Y%m%d"]:
            try:
                return datetime.strptime(s.strip()[:10], fmt).date()
            except ValueError:
                continue
        return None

    def _extract_year(self, s: str) -> int | None:
        m = re.search(r"(\d{4})", str(s))
        return int(m.group(1)) if m else None


# ══════════════════════════════════════════════════════════
# 4. GitHub 公开法律数据集（备用源）
# ══════════════════════════════════════════════════════════

GITHUB_LAW_DATASETS = [
    "https://raw.githubusercontent.com/liuhuanyong/CrimeKgAssitant/master/data/law.json",
    "https://raw.githubusercontent.com/pwxcoo/chinese-law-dataset/master/data/civil_law.json",
]


class GitHubLawScraper:
    """GitHub 公开数据集爬虫 — 离线批量导入"""

    def __init__(self, engine: ScraperEngine | None = None):
        self.engine = engine or get_scraper()

    async def download_dataset(self, url: str) -> list[dict]:
        """下载 JSON 格式的法律数据集"""
        try:
            resp = await self.engine.get(url, referer="https://github.com")
            return self._parse_dataset(resp.json(), url)
        except Exception as e:
            logger.warning(f"GitHub dataset download failed for {url}: {e}")
            return []

    def _parse_dataset(self, data: list | dict, url: str) -> list[dict]:
        results = []
        items = data if isinstance(data, list) else [data]
        for item in items:
            if isinstance(item, dict):
                results.append({
                    "source": "github-dataset",
                    "source_id": hashlib.md5(json.dumps(item, ensure_ascii=False).encode()).hexdigest()[:16],
                    "title": item.get("title", item.get("name", item.get("law_name", ""))),
                    "issuing_authority": item.get("organ", item.get("office", "")),
                    "document_number": item.get("doc_number", ""),
                    "publish_date": self._parse_date(item.get("publish_date", item.get("publishDate", ""))),
                    "category": item.get("category", item.get("type", "综合")),
                    "content": item.get("content", item.get("full_text", item.get("text", ""))),
                })
        return results

    def _parse_date(self, s: str) -> date | None:
        for fmt in ["%Y-%m-%d", "%Y/%m/%d", "%Y%m%d"]:
            try:
                return datetime.strptime(str(s).strip()[:10], fmt).date()
            except (ValueError, IndexError):
                continue
        return None
