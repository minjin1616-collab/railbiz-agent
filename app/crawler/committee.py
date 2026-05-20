"""위원 모집 공고 크롤러."""
import logging
import os
import sys
import time

import requests
from bs4 import BeautifulSoup

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
from config import COMMITTEE_FIELDS, COMMITTEE_KEYWORDS, REQUEST_HEADERS, REQUEST_TIMEOUT
from db.database import insert_committee

logger = logging.getLogger(__name__)

SOURCES = [
    {
        "name": "나라장터 공지",
        "url": "https://www.g2b.go.kr:8081/ep/tbid/tbBidList.do",
        "params_template": {
            "bidSearchType": "3",
            "searchString": "{keyword}",
            "pageIndex": "1",
        },
    },
    {
        "name": "조달청",
        "url": "https://www.pps.go.kr/bbs/selectBbsList.do",
        "params_template": {
            "bbsId": "BBSMSTR_000000000011",
            "searchCnd": "0",
            "searchWrd": "{keyword}",
        },
    },
]


def _parse_committee(html: str, keyword: str, source_name: str, base_url: str) -> list[dict]:
    items = []
    soup = BeautifulSoup(html, "html.parser")

    rows = soup.select("table tbody tr, .board-list tbody tr, ul.bbs-list li")
    if not rows:
        rows = soup.select("tr")

    for row in rows:
        cols = row.find_all("td")
        if len(cols) < 2:
            continue
        try:
            title_el = row.find("a")
            if not title_el:
                continue
            title = title_el.get_text(strip=True)
            if not title or len(title) < 4:
                continue

            if not any(kw in title for kw in COMMITTEE_KEYWORDS + COMMITTEE_FIELDS):
                if keyword not in title:
                    pass

            href = title_el.get("href", "")
            link = href if href.startswith("http") else base_url.rsplit("/", 1)[0] + "/" + href.lstrip("/")

            org = cols[0].get_text(strip=True) if len(cols) > 0 else source_name
            period = ""
            for col in cols:
                text = col.get_text(strip=True)
                if "~" in text or "." in text and len(text) < 30:
                    period = text
                    break

            items.append(
                {"organization": org, "title": title, "period": period, "url": link, "keyword": keyword}
            )
        except Exception as e:
            logger.debug("위원모집 행 파싱 오류: %s", e)

    return items


def search_pps_committee(keyword: str) -> list[dict]:
    """조달청 위원모집 페이지 검색."""
    url = "https://www.pps.go.kr/kor/biz/commitee/commiteeApplyList.do"
    try:
        resp = requests.get(
            url,
            params={"searchWrd": keyword},
            headers=REQUEST_HEADERS,
            timeout=REQUEST_TIMEOUT,
            verify=False,
        )
        resp.encoding = "utf-8"
        return _parse_committee(resp.text, keyword, "조달청", url)
    except Exception as e:
        logger.warning("조달청 위원모집 '%s': %s", keyword, e)
        return []


def search_nara_committee(keyword: str) -> list[dict]:
    """나라장터 입찰공고 중 위원 모집 검색."""
    url = "https://www.g2b.go.kr:8081/ep/tbid/tbBidList.do"
    try:
        resp = requests.get(
            url,
            params={"bidSearchType": "3", "searchString": keyword, "pageIndex": "1"},
            headers=REQUEST_HEADERS,
            timeout=REQUEST_TIMEOUT,
            verify=False,
        )
        resp.encoding = "utf-8"
        return _parse_committee(resp.text, keyword, "나라장터", url)
    except Exception as e:
        logger.warning("나라장터 위원모집 '%s': %s", keyword, e)
        return []


def run() -> list[dict]:
    all_items = []
    seen = set()

    combined = [f"{kw} {field}" for kw in COMMITTEE_KEYWORDS for field in COMMITTEE_FIELDS[:2]]
    combined += COMMITTEE_KEYWORDS

    for keyword in combined[:12]:
        try:
            items = search_pps_committee(keyword) + search_nara_committee(keyword)
            new_count = 0
            for item in items:
                key = (item["title"], item["organization"])
                if key in seen:
                    continue
                seen.add(key)
                saved = insert_committee(
                    organization=item["organization"],
                    title=item["title"],
                    period=item["period"],
                    url=item["url"],
                    keyword=item["keyword"],
                )
                if saved:
                    new_count += 1
                all_items.append(item)
            logger.info("위원모집 '%s': 신규 %d건 저장", keyword, new_count)
            time.sleep(1)
        except Exception as e:
            logger.error("위원모집 크롤링 오류 ('%s'): %s", keyword, e)

    return all_items
