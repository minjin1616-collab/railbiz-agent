"""창업·출판지원사업 크롤러 (K-Startup, 기업마당, 출판문화산업진흥원, 한국콘텐츠진흥원 등)."""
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
BIZINFO_URL = "https://www.bizinfo.go.kr/web/lay1/bbs/S1T122C128/AS/74/list.do"
KPIPA_URL = "https://www.kpipa.or.kr/info/bizmanageList.do"
KOCCA_URL = "https://www.kocca.kr/kocca/biz/bizList.do"
MCST_URL = "https://www.mcst.go.kr/kor/s_notice/notice/noticeList.jsp"

PUBLISHER_KEYWORDS = [
    "출판",
    "도서출판",
    "출판문화",
    "출판사",
    "전자책",
    "독립출판",
    "학술출판",
    "전문서적",
]


def _parse_kstartup(html: str, keyword: str) -> list[dict]:
    items = []
    soup = BeautifulSoup(html, "lxml")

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
                href if href.startswith("http")
                else "https://www.k-startup.go.kr" + href if href
                else KSTARTUP_URL
            )

            text = card.get_text(" ", strip=True)
            amount, period = "", ""
            for part in text.split():
                if "억" in part or "만원" in part or "천만" in part:
                    amount = part
                if "~" in part and ("." in part or "-" in part):
                    period = part

            items.append({"name": title, "amount": amount, "period": period, "url": link, "keyword": keyword})
        except Exception as e:
            logger.debug("K-Startup 파싱 오류: %s", e)

    return items


def _parse_table(html: str, keyword: str, base_url: str) -> list[dict]:
    items = []
    soup = BeautifulSoup(html, "lxml")
    for row in soup.select("table tbody tr"):
        cols = row.find_all("td")
        if len(cols) < 2:
            continue
        try:
            title_el = row.find("a")
            if not title_el:
                continue
            title = title_el.get_text(strip=True)
            if not title:
                continue
            href = title_el.get("href", "")
            link = href if href.startswith("http") else base_url + href
            period = cols[-1].get_text(strip=True) if cols else ""
            amount = ""
            for col in cols:
                text = col.get_text(strip=True)
                if "억" in text or "만원" in text:
                    amount = text
                    break
            items.append({"name": title, "amount": amount, "period": period, "url": link, "keyword": keyword})
        except Exception as e:
            logger.debug("테이블 파싱 오류: %s", e)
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
    try:
        resp = requests.get(
            BIZINFO_URL,
            params={"searchKeyword": keyword, "pageIndex": "1"},
            headers=REQUEST_HEADERS,
            timeout=REQUEST_TIMEOUT,
            verify=False,
        )
        resp.encoding = "utf-8"
        items = _parse_table(resp.text, keyword, "https://www.bizinfo.go.kr")
        logger.info("기업마당 '%s': %d건 수집", keyword, len(items))
        return items
    except Exception as e:
        logger.warning("기업마당 '%s': %s", keyword, e)
        return []


def search_kpipa(keyword: str) -> list[dict]:
    """한국출판문화산업진흥원(KPIPA) 사업공고 검색."""
    try:
        resp = requests.get(
            KPIPA_URL,
            params={"searchText": keyword, "pageIndex": "1"},
            headers=REQUEST_HEADERS,
            timeout=REQUEST_TIMEOUT,
            verify=False,
        )
        resp.encoding = "utf-8"
        soup = BeautifulSoup(resp.text, "lxml")
        items = []

        for row in soup.select("table tbody tr, .biz-list li, .list-wrap li, .board-list li"):
            try:
                title_el = row.find("a")
                if not title_el:
                    continue
                title = title_el.get_text(strip=True)
                if not title or len(title) < 3:
                    continue
                href = title_el.get("href", "")
                link = href if href.startswith("http") else "https://www.kpipa.or.kr" + href
                text = row.get_text(" ", strip=True)
                period = ""
                for part in text.split():
                    if "~" in part and len(part) < 25:
                        period = part
                        break
                items.append({"name": title, "amount": "", "period": period, "url": link, "keyword": keyword})
            except Exception as e:
                logger.debug("KPIPA 파싱 오류: %s", e)

        logger.info("출판문화진흥원 '%s': %d건 수집", keyword, len(items))
        return items
    except Exception as e:
        logger.warning("출판문화진흥원 '%s': %s", keyword, e)
        return []


def search_kocca(keyword: str) -> list[dict]:
    """한국콘텐츠진흥원(KOCCA) 지원사업 검색."""
    try:
        resp = requests.get(
            KOCCA_URL,
            params={"searchText": keyword, "pageIndex": "1"},
            headers=REQUEST_HEADERS,
            timeout=REQUEST_TIMEOUT,
            verify=False,
        )
        resp.encoding = "utf-8"
        items = _parse_table(resp.text, keyword, "https://www.kocca.kr")
        logger.info("콘텐츠진흥원 '%s': %d건 수집", keyword, len(items))
        return items
    except Exception as e:
        logger.warning("콘텐츠진흥원 '%s': %s", keyword, e)
        return []


def search_mcst(keyword: str) -> list[dict]:
    """문화체육관광부 공지사항 검색 (출판·문화 지원사업)."""
    try:
        resp = requests.get(
            MCST_URL,
            params={"pMnuFaqSeq": "", "pSearchWord": keyword},
            headers=REQUEST_HEADERS,
            timeout=REQUEST_TIMEOUT,
            verify=False,
        )
        resp.encoding = "utf-8"
        items = _parse_table(resp.text, keyword, "https://www.mcst.go.kr")
        logger.info("문화체육관광부 '%s': %d건 수집", keyword, len(items))
        return items
    except Exception as e:
        logger.warning("문화체육관광부 '%s': %s", keyword, e)
        return []


def run() -> list[dict]:
    all_items = []
    seen = set()

    general_keywords = STARTUP_KEYWORDS
    publisher_keywords = PUBLISHER_KEYWORDS

    for keyword in general_keywords:
        try:
            items = search_kstartup(keyword) + search_bizinfo(keyword)
            _save_items(items, seen, all_items, keyword)
            time.sleep(1)
        except Exception as e:
            logger.error("창업지원 크롤링 오류 ('%s'): %s", keyword, e)

    logger.info("--- 출판사 지원사업 검색 시작 ---")
    for keyword in publisher_keywords:
        try:
            items = (
                search_kpipa(keyword)
                + search_kocca(keyword)
                + search_mcst(keyword)
                + search_bizinfo(keyword)
            )
            _save_items(items, seen, all_items, keyword)
            time.sleep(1)
        except Exception as e:
            logger.error("출판지원 크롤링 오류 ('%s'): %s", keyword, e)

    return all_items


def _save_items(items: list, seen: set, all_items: list, keyword: str):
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
    if new_count:
        logger.info("창업/출판지원 '%s': 신규 %d건 저장", keyword, new_count)
