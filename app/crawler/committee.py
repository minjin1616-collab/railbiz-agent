"""위원 모집 공고 크롤러 — 조달청, 나라장터, 주요 위원회 기관 홈페이지."""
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

COMMITTEE_SITES = [
    {
        "name": "한국교통연구원",
        "url": "https://www.koti.re.kr/user/bbs/BD_selectBbsList.do",
        "params": {"q_bbsCode": "1009", "q_searchKeyTy": "sj___1002", "q_searchVal": "{keyword}"},
        "base": "https://www.koti.re.kr",
    },
    {
        "name": "한국철도기술연구원",
        "url": "https://www.krri.re.kr/html/kr/board/board_list.html",
        "params": {"menu_id": "103", "schStr": "{keyword}"},
        "base": "https://www.krri.re.kr",
    },
    {
        "name": "국가철도공단",
        "url": "https://www.kr.or.kr/bbs/board.do",
        "params": {"menuCd": "DOM_000000106001000000", "searchType": "title", "searchText": "{keyword}"},
        "base": "https://www.kr.or.kr",
    },
    {
        "name": "국토교통과학기술진흥원",
        "url": "https://www.kaia.re.kr/portalWeb/bbs/selectBbsList.do",
        "params": {"bbsCd": "1003", "searchCnd": "SJ", "searchWrd": "{keyword}"},
        "base": "https://www.kaia.re.kr",
    },
    {
        "name": "한국건설기술연구원",
        "url": "https://www.kict.re.kr/user/bbs/BD_selectBbsList.do",
        "params": {"q_bbsCode": "1014", "q_searchKeyTy": "sj___1002", "q_searchVal": "{keyword}"},
        "base": "https://www.kict.re.kr",
    },
    {
        "name": "한국연구재단",
        "url": "https://www.nrf.re.kr/biz/info/notice/list",
        "params": {"menu_no": "378", "biz_no": "", "search_keyword": "{keyword}"},
        "base": "https://www.nrf.re.kr",
    },
    {
        "name": "서울교통공사",
        "url": "https://www.seoulmetro.co.kr/kr/board.do",
        "params": {"menuIdx": "551", "searchType": "TITLE", "keyword": "{keyword}"},
        "base": "https://www.seoulmetro.co.kr",
    },
    {
        "name": "한국철도공사",
        "url": "https://www.korail.com/site/main/notice/noticeList",
        "params": {"searchType": "title", "searchWord": "{keyword}"},
        "base": "https://www.korail.com",
    },
    {
        "name": "조달청",
        "url": "https://www.pps.go.kr/kor/biz/commitee/commiteeApplyList.do",
        "params": {"searchWrd": "{keyword}"},
        "base": "https://www.pps.go.kr",
    },
]

FILTER_KEYWORDS = COMMITTEE_KEYWORDS + COMMITTEE_FIELDS + [
    "위원", "모집", "선발", "공모", "위촉"
]


def _parse_board(html: str, keyword: str, source_name: str, base_url: str) -> list[dict]:
    items = []
    soup = BeautifulSoup(html, "lxml")

    rows = soup.select("table tbody tr")
    if not rows:
        rows = soup.select(".board-list li, .bbs-list li, .list-wrap li, ul.list li")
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

            if not any(kw in title for kw in FILTER_KEYWORDS):
                continue

            href = title_el.get("href", "")
            if href.startswith("http"):
                link = href
            elif href.startswith("/"):
                link = base_url + href
            elif href:
                link = base_url + "/" + href
            else:
                link = ""

            org = source_name
            period = ""
            for col in cols:
                text = col.get_text(strip=True)
                if ("~" in text or ("." in text and len(text) < 25)):
                    period = text
                    break

            items.append({
                "organization": org,
                "title": title,
                "period": period,
                "url": link,
                "keyword": keyword,
            })
        except Exception as e:
            logger.debug("%s 파싱 오류: %s", source_name, e)

    return items


def search_site(site: dict, keyword: str) -> list[dict]:
    params = {k: v.replace("{keyword}", keyword) for k, v in site["params"].items()}
    try:
        resp = requests.get(
            site["url"],
            params=params,
            headers=REQUEST_HEADERS,
            timeout=REQUEST_TIMEOUT,
            verify=False,
        )
        resp.encoding = "utf-8"
        items = _parse_board(resp.text, keyword, site["name"], site["base"])
        if items:
            logger.info("%s '%s': %d건 수집", site["name"], keyword, len(items))
        return items
    except Exception as e:
        logger.debug("%s '%s' 접속 실패: %s", site["name"], keyword, e)
        return []


def search_nara_committee(keyword: str) -> list[dict]:
    url = "https://www.g2b.go.kr:8081/ep/tbid/tbBidList.do"
    try:
        resp = requests.get(
            url,
            params={"bidSearchType": "3", "searchString": keyword, "pageIndex": "1"},
            headers={**REQUEST_HEADERS, "Referer": "https://www.g2b.go.kr/"},
            timeout=REQUEST_TIMEOUT,
            verify=False,
        )
        resp.encoding = "utf-8"
        return _parse_board(resp.text, keyword, "나라장터", "https://www.g2b.go.kr")
    except Exception as e:
        logger.debug("나라장터 위원모집 '%s': %s", keyword, e)
        return []


def run() -> list[dict]:
    all_items = []
    seen = set()

    search_keywords = COMMITTEE_KEYWORDS + [
        f"{kw} {field}" for kw in ["기술자문위원", "평가위원", "심의위원"] for field in COMMITTEE_FIELDS[:2]
    ]
    search_keywords = list(dict.fromkeys(search_keywords))

    for keyword in search_keywords[:15]:
        try:
            items = []
            for site in COMMITTEE_SITES:
                items += search_site(site, keyword)
                time.sleep(0.3)
            items += search_nara_committee(keyword)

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

            if new_count:
                logger.info("위원모집 '%s': 신규 %d건 저장", keyword, new_count)
            time.sleep(1)
        except Exception as e:
            logger.error("위원모집 크롤링 오류 ('%s'): %s", keyword, e)

    return all_items
