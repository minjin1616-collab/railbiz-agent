"""창업지원사업 크롤러 (K-Startup, 중소벤처기업부 등)."""
import logging
import os
import sys
import time

import requests
from bs4 import BeautifulSoup

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
from config import REQUEST_HEADERS, REQUEST_TIMEOUT, STARTUP_KEYWORDS
from db.database import insert_startup

logger = logging.getLogger(__name__)

KSTARTUP_URL = "https://www.k-startup.go.kr/web/contents/bizpbanc-ongoing.do"
MSS_URL = "https://www.mss.go.kr/site/smba/ex/bbs/List.do"


def _parse_kstartup(html: str, keyword: str) -> list[dict]:
    items = []
    soup = BeautifulSoup(html, "html.parser")

    cards = soup.select(".program-list li, .biz-list li, .card-list li, .list-wrap li")
    if not cards:
        cards = soup.select("table tbody tr")

    for card in cards:
        try:
            title_el = card.find("a") or card.find("strong") or card.find("b")
            if not title_el:
                continue
            title = title_el.get_text(strip=True)
            if not title or len(title) < 3:
                continue

            href = title_el.get("href", "") if title_el.name == "a" else ""
            link = (
                href
                if href.startswith("http")
                else "https://www.k-startup.go.kr" + href
                if href
                else KSTARTUP_URL
            )

            text = card.get_text(" ", strip=True)
            amount = ""
            period = ""

            for part in text.split():
                if "억" in part or "만원" in part or "천만" in part:
                    amount = part
                if "~" in part and ("." in part or "-" in part):
                    period = part

            items.append(
                {"name": title, "amount": amount, "period": period, "url": link, "keyword": keyword}
            )
        except Exception as e:
            logger.debug("K-Startup 파싱 오류: %s", e)

    return items


def search_kstartup(keyword: str) -> list[dict]:
    try:
        resp = requests.get(
            KSTARTUP_URL,
            params={"schTxt": keyword, "pageIndex": "1"},
            headers=REQUEST_HEADERS,
            timeout=REQUEST_TIMEOUT,
            verify=False,
        )
        resp.encoding = "utf-8"
        items = _parse_kstartup(resp.text, keyword)
        logger.info("K-Startup '%s': %d건 수집", keyword, len(items))
        return items
    except Exception as e:
        logger.warning("K-Startup '%s': %s", keyword, e)
        return []


def search_bizinfo(keyword: str) -> list[dict]:
    """기업마당(bizinfo) 정부지원사업 검색."""
    url = "https://www.bizinfo.go.kr/web/lay1/bbs/S1T122C128/AS/74/list.do"
    try:
        resp = requests.get(
            url,
            params={"searchKeyword": keyword, "pageIndex": "1"},
            headers=REQUEST_HEADERS,
            timeout=REQUEST_TIMEOUT,
            verify=False,
        )
        resp.encoding = "utf-8"
        soup = BeautifulSoup(resp.text, "html.parser")
        items = []

        rows = soup.select("table tbody tr")
        for row in rows:
            cols = row.find_all("td")
            if len(cols) < 3:
                continue
            try:
                title_el = row.find("a")
                if not title_el:
                    continue
                title = title_el.get_text(strip=True)
                if not title:
                    continue
                href = title_el.get("href", "")
                link = href if href.startswith("http") else "https://www.bizinfo.go.kr" + href
                period = cols[-1].get_text(strip=True) if cols else ""
                items.append(
                    {"name": title, "amount": "", "period": period, "url": link, "keyword": keyword}
                )
            except Exception as e:
                logger.debug("bizinfo 행 파싱 오류: %s", e)

        logger.info("기업마당 '%s': %d건 수집", keyword, len(items))
        return items
    except Exception as e:
        logger.warning("기업마당 '%s': %s", keyword, e)
        return []


def run() -> list[dict]:
    all_items = []
    seen = set()

    for keyword in STARTUP_KEYWORDS:
        try:
            items = search_kstartup(keyword) + search_bizinfo(keyword)
            new_count = 0
            for item in items:
                key = item["name"]
                if key in seen:
                    continue
                seen.add(key)
                saved = insert_startup(
                    name=item["name"],
                    amount=item["amount"],
                    period=item["period"],
                    url=item["url"],
                    keyword=item["keyword"],
                )
                if saved:
                    new_count += 1
                all_items.append(item)
            logger.info("창업지원 '%s': 신규 %d건 저장", keyword, new_count)
            time.sleep(1)
        except Exception as e:
            logger.error("창업지원 크롤링 오류 ('%s'): %s", keyword, e)

    return all_items
