"""나라장터(G2B) 입찰공고 크롤러."""
import logging
import os
import sys
import time

import requests
from bs4 import BeautifulSoup

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
from config import NARA_KEYWORDS, REQUEST_HEADERS, REQUEST_TIMEOUT
from db.database import insert_announcement

logger = logging.getLogger(__name__)

NARA_BASE = "https://www.g2b.go.kr"

SEARCH_URLS = [
    ("https://www.g2b.go.kr:8081/ep/tbid/tbBidList.do", {"bidSearchType": "1"}),
    ("https://www.g2b.go.kr/ep/tbid/tbBidList.do", {"bidSearchType": "1"}),
]

HEADERS_FULL = {
    **REQUEST_HEADERS,
    "Referer": "https://www.g2b.go.kr/",
    "Origin": "https://www.g2b.go.kr",
    "Cache-Control": "no-cache",
    "Pragma": "no-cache",
}


def _parse_results(html: str, keyword: str) -> list[dict]:
    items = []
    soup = BeautifulSoup(html, "lxml")

    tables = soup.find_all("table")
    target = None
    for t in tables:
        if t.find("a") and len(t.find_all("tr")) > 2:
            target = t
            break

    if not target:
        return items

    rows = target.select("tbody tr, tr")
    for row in rows:
        cols = row.find_all("td")
        if len(cols) < 3:
            continue
        try:
            title_el = row.find("a")
            title = title_el.get_text(strip=True) if title_el else cols[1].get_text(strip=True)
            if not title or len(title) < 4:
                continue

            link = ""
            if title_el and title_el.get("href"):
                href = title_el["href"]
                link = href if href.startswith("http") else NARA_BASE + href

            agency = cols[2].get_text(strip=True) if len(cols) > 2 else ""
            amount = cols[3].get_text(strip=True) if len(cols) > 3 else ""
            deadline = cols[4].get_text(strip=True) if len(cols) > 4 else ""

            items.append({
                "title": title,
                "agency": agency,
                "amount": amount,
                "deadline": deadline,
                "url": link or f"https://www.g2b.go.kr/search?q={requests.utils.quote(title)}",
                "keyword": keyword,
            })
        except Exception as e:
            logger.debug("행 파싱 오류: %s", e)

    return items


def search_nara(keyword: str) -> list[dict]:
    session = requests.Session()
    session.headers.update(HEADERS_FULL)

    try:
        session.get(NARA_BASE, timeout=REQUEST_TIMEOUT, verify=False)
    except Exception:
        pass

    for url, extra_params in SEARCH_URLS:
        params = {**extra_params, "searchString": keyword, "pageIndex": "1"}
        try:
            resp = session.get(url, params=params, timeout=REQUEST_TIMEOUT, verify=False)
            resp.raise_for_status()
            resp.encoding = "utf-8"
            items = _parse_results(resp.text, keyword)
            if items:
                logger.info("나라장터 '%s': %d건 수집", keyword, len(items))
                return items
        except requests.exceptions.ConnectionError as e:
            logger.debug("나라장터 연결 오류 (%s): %s", url, e)
        except Exception as e:
            logger.debug("나라장터 '%s' 검색 실패 (%s): %s", keyword, url, e)

    logger.warning("나라장터 '%s': 모든 URL 접속 실패 (서버 차단 가능성)", keyword)
    return _fallback_bizinfo(keyword)


def _fallback_bizinfo(keyword: str) -> list[dict]:
    """나라장터 접속 실패 시 기업마당 대체 검색."""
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
        soup = BeautifulSoup(resp.text, "lxml")
        items = []
        for row in soup.select("table tbody tr"):
            cols = row.find_all("td")
            if len(cols) < 2:
                continue
            title_el = row.find("a")
            if not title_el:
                continue
            title = title_el.get_text(strip=True)
            if keyword.replace(" ", "") not in title.replace(" ", ""):
                continue
            href = title_el.get("href", "")
            link = href if href.startswith("http") else "https://www.bizinfo.go.kr" + href
            items.append({
                "title": title,
                "agency": cols[0].get_text(strip=True) if cols else "",
                "amount": "",
                "deadline": cols[-1].get_text(strip=True) if cols else "",
                "url": link,
                "keyword": keyword,
            })
        if items:
            logger.info("기업마당 대체 '%s': %d건 수집", keyword, len(items))
        return items
    except Exception as e:
        logger.debug("기업마당 대체 검색 실패 '%s': %s", keyword, e)
        return []


def run() -> list[dict]:
    all_items = []
    for keyword in NARA_KEYWORDS:
        try:
            items = search_nara(keyword)
            new_count = 0
            for item in items:
                saved = insert_announcement(
                    title=item["title"],
                    agency=item["agency"],
                    amount=item["amount"],
                    deadline=item["deadline"],
                    url=item["url"],
                    keyword=item["keyword"],
                    source="nara",
                )
                if saved:
                    new_count += 1
            all_items.extend(items)
            logger.info("나라장터 '%s': 신규 %d건 저장", keyword, new_count)
            time.sleep(2)
        except Exception as e:
            logger.error("나라장터 크롤링 오류 ('%s'): %s", keyword, e)
    return all_items
