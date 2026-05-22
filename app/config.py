import os

OPENAI_API_KEY = os.environ.get("OPENAI_API_KEY", "")
ANTHROPIC_API_KEY = os.environ.get("ANTHROPIC_API_KEY", "")
EMAIL_ADDRESS = os.environ.get("EMAIL_ADDRESS", "")
EMAIL_PASSWORD = os.environ.get("EMAIL_PASSWORD", "")
EMAIL_RECIPIENTS = os.environ.get("EMAIL_RECIPIENTS", EMAIL_ADDRESS)

SCHEDULE_HOUR = int(os.environ.get("SCHEDULE_HOUR", "7"))
SCHEDULE_MINUTE = int(os.environ.get("SCHEDULE_MINUTE", "0"))

DB_PATH = os.path.join(os.path.dirname(__file__), "data", "results.db")
LOG_DIR = os.path.join(os.path.dirname(__file__), "logs")

NARA_KEYWORDS = [
    "철도보호지구",
    "안전관리계획",
    "철도영향평가",
    "철도 기술용역",
    "철도 실시설계",
    "철도 R&D",
]

COMMITTEE_KEYWORDS = [
    "기술자문위원",
    "평가위원",
    "심의위원",
    "전문위원",
    "자문위원",
    "검토위원",
    "위원 모집",
    "위원 공모",
    "위원 위촉",
    "위원회 위원",
]

COMMITTEE_TECH_FIELDS = [
    "철도",
    "토목",
    "토목구조",
    "토목시공",
    "토질",
    "기초",
    "교통",
    "도시철도",
    "고속철도",
    "지하철",
    "도로",
    "구조물",
    "터널",
    "교량",
    "노반",
    "궤도",
    "신호",
]

COMMITTEE_FIELDS = ["철도", "토목", "건설", "교통", "구조", "시공", "토질"]

STARTUP_KEYWORDS = [
    "출판",
    "콘텐츠",
    "AI",
    "기술창업",
    "저작활동",
    "연구개발",
]

REQUEST_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/120.0.0.0 Safari/537.36"
    ),
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "ko-KR,ko;q=0.9,en-US;q=0.8,en;q=0.7",
    "Accept-Encoding": "gzip, deflate, br",
    "Connection": "keep-alive",
}

REQUEST_TIMEOUT = 15
