"""위원 모집 공고 크롤러.

수집 채널:
  1. 한국철도학회 게시판 (BBS1 구인구직 · BBS2 외부공고) — 지자체·공공기관 공고 집약
  2. 조달청 · 국가철도공단 · KAIA · KRRI · KOTI · KICT · NRF · KORAIL
  3. 나라장터 위원모집 검색

대상 분야: 철도, 토목, 토목구조, 토목시공, 토질 및 기초, 교통
"""
import logging
import os
import re
import sys
import time

import requests
from bs4 import BeautifulSoup

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
from config import (
    COMMITTEE_KEYWORDS,
    COMMITTEE_TECH_FIELDS,
    REQUEST_HEADERS,
    REQUEST_TIMEOUT,
)
from db.database import insert_committee

logger = logging.getLogger(__name__)

# ──────────────────────────────────────────────
# 접속 가능한 공공기관 게시판 목록
# ──────────────────────────────────────────────
COMMITTEE_SITES = [
    {
        "name": "국가철도공단",
        "url": "https://www.kr.or.kr/bbs/board.do",
        "params": {
            "menuCd": "DOM_000000106001000000",
            "searchType": "title",
            "searchText": "{keyword}",
        },
        "base": "https://www.kr.or.kr",
    },
    {
        "name": "국토교통과학기술진흥원",
        "url": "https://www.kaia.re.kr/portalWeb/bbs/selectBbsList.do",
        "params": {"bbsCd": "1003", "searchCnd": "SJ", "searchWrd": "{keyword}"},
        "base": "https://www.kaia.re.kr",
    },
    {
        "name": "한국철도기술연구원",
        "url": "https://www.krri.re.kr/html/kr/board/board_list.html",
        "params": {"menu_id": "103", "schStr": "{keyword}"},
        "base": "https://www.krri.re.kr",
    },
    {
        "name": "한국건설기술연구원",
        "url": "https://www.kict.re.kr/user/bbs/BD_selectBbsList.do",
        "params": {
            "q_bbsCode": "1014",
            "q_searchKeyTy": "sj___1002",
            "q_searchVal": "{keyword}",
        },
        "base": "https://www.kict.re.kr",
    },
    {
        "name": "한국연구재단",
        "url": "https://www.nrf.re.kr/biz/info/notice/list",
        "params": {"menu_no": "378", "search_keyword": "{keyword}"},
        "base": "https://www.nrf.re.kr",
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

# ──────────────────────────────────────────────
# 분야 필터 — 제목에 이 중 하나라도 있어야 수집
# ──────────────────────────────────────────────
MUST_CONTAIN_COMMITTEE = [
    "위원", "모집", "위촉", "공모", "선발",
    "자문", "심의", "평가", "검토", "점검",
]

MUST_CONTAIN_FIELD = COMMITTEE_TECH_FIELDS  # 철도, 토목, … imported from config

# 제목에 이 단어가 있으면 위원모집과 무관하므로 무조건 제외
EXCLUDE_WORDS = [
    "임원", "비상임이사", "이사 모집", "사무총장", "원장 모집", "대표이사",
    "파트너십", "공모전", "발명왕", "오픈대회", "마라톤",
    "발표회 안내", "토론회 안내", "정책토론회", "세미나 안내",
    "참가자 모집", "자원봉사",
]

_BRACKET_RE = re.compile(r"^\[.*?\]\s*")  # [기관명] 접두 제거용


def _strip_org_prefix(title: str) -> str:
    """제목 앞 '[기관명] ' 부분 제거 (기관명 내 '위원회' 오탐 방지)."""
    return _BRACKET_RE.sub("", title)


def _is_relevant(title: str, require_field: bool = True) -> bool:
    """제목이 위원모집 공고인지 판단.

    1. EXCLUDE_WORDS 포함 시 False.
    2. 기관명 제거 후 MUST_CONTAIN_COMMITTEE 단어 없으면 False.
    3. require_field=True 면 기술 분야 단어도 있어야 True.
    """
    if any(ex in title for ex in EXCLUDE_WORDS):
        return False
    body = _strip_org_prefix(title)
    has_committee = any(kw in body for kw in MUST_CONTAIN_COMMITTEE)
    if not has_committee:
        return False
    if not require_field:
        return True
    return any(f in body for f in MUST_CONTAIN_FIELD)


def _build_url(href: str, base: str, page_dir: str = "") -> str:
    """상대 URL을 절대 URL로 변환.
    page_dir: 현재 페이지의 디렉터리 경로 (상대 href 기준점).
    """
    if not href or href.lower().startswith("javascript") or href == "#":
        return ""
    if href.startswith("http"):
        return href
    if href.startswith("/"):
        return base.rstrip("/") + href
    if page_dir:
        return base.rstrip("/") + "/" + page_dir.strip("/") + "/" + href.lstrip("./")
    return base.rstrip("/") + "/" + href.lstrip("./")


# ══════════════════════════════════════════════
# 한국철도학회 BBS 크롤러 (BBS1 구인구직 + BBS2 외부공고)
# ══════════════════════════════════════════════
RAILWAY_SOCIETY_BASE = "https://railway.or.kr"
RAILWAY_BOARD_URL = "https://railway.or.kr/board/board.asp"


def _fetch_railway_board(bbs_cat: str, pages: int = 3) -> list[dict]:
    """한국철도학회 게시판 목록 파싱 (여러 페이지).

    이 게시판은 이미 철도/토목 전문가 채용·모집 공고만 올라오므로
    분야 필터(require_field) 없이 위원 관련 단어만 체크한다.
    """
    cat_name = {"BBS1": "구인구직", "BBS2": "외부공고"}.get(bbs_cat, bbs_cat)
    items = []
    for page in range(1, pages + 1):
        try:
            resp = requests.get(
                RAILWAY_BOARD_URL,
                params={"Action": "list", "B_CATE": bbs_cat, "gotoPage": page},
                headers=REQUEST_HEADERS,
                timeout=REQUEST_TIMEOUT,
                verify=False,
            )
            # railway.or.kr 은 EUC-KR — requests 자동 감지 사용
            soup = BeautifulSoup(resp.content, "lxml")
            rows = soup.find_all("tr")
            for row in rows:
                tds = row.find_all("td")
                a = row.find("a")
                if not a or len(tds) < 2:
                    continue
                href = a.get("href", "")
                # 페이지 네비게이션 링크 건너뜀
                if "Action=list" in href or href.lower().startswith("javascript"):
                    continue
                title = a.get_text(strip=True)
                if not title or len(title) < 5:
                    continue
                # 분야 필터 없이 위원 관련 단어만 검사 (게시판 맥락이 이미 철도/토목)
                if not _is_relevant(title, require_field=False):
                    continue
                # href 예: ./board.asp?b_code=5601&Action=content&... or Board.asp?...
                link = _build_url(href, RAILWAY_SOCIETY_BASE, page_dir="board")
                period = ""
                for td in tds:
                    text = td.get_text(strip=True)
                    if "~" in text and len(text) < 30:
                        period = text
                        break
                items.append(
                    {
                        "organization": f"한국철도학회({cat_name})",
                        "title": title,
                        "period": period,
                        "url": link,
                        "keyword": "철도/토목 위원모집",
                    }
                )
            time.sleep(0.5)
        except Exception as e:
            logger.debug("한국철도학회 %s p%d 오류: %s", bbs_cat, page, e)
    return items


def search_railway_society() -> list[dict]:
    items = []
    for cat in ("BBS1", "BBS2"):
        result = _fetch_railway_board(cat, pages=3)
        items.extend(result)
    if items:
        logger.info("한국철도학회: %d건 수집", len(items))
    return items


# ══════════════════════════════════════════════
# 일반 기관 게시판 크롤러
# ══════════════════════════════════════════════
def _parse_board(
    html: str, keyword: str, source_name: str, base_url: str
) -> list[dict]:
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
            if not title or len(title) < 5:
                continue
            if not _is_relevant(title):
                continue
            link = _build_url(title_el.get("href", ""), base_url)
            period = ""
            for col in cols:
                text = col.get_text(strip=True)
                if "~" in text and len(text) < 30:
                    period = text
                    break
            items.append(
                {
                    "organization": source_name,
                    "title": title,
                    "period": period,
                    "url": link,
                    "keyword": keyword,
                }
            )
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
            timeout=(3, REQUEST_TIMEOUT),  # (connect_timeout, read_timeout)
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
            timeout=(3, REQUEST_TIMEOUT),
            verify=False,
        )
        resp.encoding = "utf-8"
        items = _parse_board(resp.text, keyword, "나라장터", "https://www.g2b.go.kr")
        if items:
            logger.info("나라장터 위원모집 '%s': %d건 수집", keyword, len(items))
        return items
    except Exception as e:
        logger.debug("나라장터 위원모집 '%s': %s", keyword, e)
        return []


# ══════════════════════════════════════════════
# 메인 실행
# ══════════════════════════════════════════════
def run() -> list[dict]:
    import threading
    from concurrent.futures import ThreadPoolExecutor, as_completed

    all_items: list[dict] = []
    seen: set[tuple] = set()
    _lock = threading.Lock()

    def _save(item: dict) -> bool:
        key = (item["title"], item["organization"])
        with _lock:
            if key in seen:
                return False
            seen.add(key)
            insert_committee(
                organization=item["organization"],
                title=item["title"],
                period=item["period"],
                url=item["url"],
                keyword=item["keyword"],
            )
            all_items.append(item)
        return True

    # 1. 한국철도학회 게시판 (분야 필터 내장)
    try:
        for item in search_railway_society():
            _save(item)
    except Exception as e:
        logger.error("한국철도학회 크롤링 오류: %s", e)

    # 2. 공공기관 게시판 × 키워드 — 사이트를 병렬 처리해 속도 개선
    search_pairs = [
        (kw, field)
        for kw in COMMITTEE_KEYWORDS
        for field in COMMITTEE_TECH_FIELDS[:6]  # 상위 6개 분야
    ]
    search_terms = list(dict.fromkeys(
        [f"{kw} {f}" for kw, f in search_pairs] + list(COMMITTEE_KEYWORDS)
    ))[:20]

    # 모든 (term × site) 조합을 한 번에 병렬 실행, 최대 3분 상한
    MAX_WORKERS = 20
    SECTION_TIMEOUT = 180  # 3분

    def _fetch_one(term: str, site: dict) -> list[dict]:
        return search_site(site, term)

    def _fetch_nara(term: str) -> list[dict]:
        return search_nara_committee(term)

    tasks: list[tuple] = []
    for term in search_terms:
        for site in COMMITTEE_SITES:
            tasks.append(("site", term, site))
        tasks.append(("nara", term, None))

    with ThreadPoolExecutor(max_workers=MAX_WORKERS) as ex:
        futs = {}
        for kind, term, site in tasks:
            if kind == "site":
                futs[ex.submit(_fetch_one, term, site)] = (term, site)
            else:
                futs[ex.submit(_fetch_nara, term)] = (term, None)
        for fut in as_completed(futs, timeout=SECTION_TIMEOUT):
            try:
                for item in fut.result():
                    _save(item)
            except Exception:
                pass

    logger.info("위원모집 총 %d건 수집 완료", len(all_items))
    return all_items
