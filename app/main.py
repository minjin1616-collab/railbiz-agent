"""RailBiz AI Agent — 메인 실행 파일."""
import logging
import os
import sys
import time
import traceback
from datetime import datetime, date
from zoneinfo import ZoneInfo

import urllib3
import schedule

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

sys.path.insert(0, os.path.dirname(__file__))
from config import LOG_DIR, SCHEDULE_HOUR, SCHEDULE_MINUTE
from db.database import init_db

os.makedirs(LOG_DIR, exist_ok=True)

KST = ZoneInfo("Asia/Seoul")


def _kst_now() -> datetime:
    return datetime.now(KST)


def _kst_today() -> str:
    return _kst_now().strftime("%Y-%m-%d")


logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s — %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
    handlers=[
        logging.StreamHandler(sys.stdout),
        logging.FileHandler(
            os.path.join(LOG_DIR, f"railbiz_{_kst_now().strftime('%Y%m')}.log"),
            encoding="utf-8",
        ),
    ],
)

logger = logging.getLogger("railbiz.main")


def run_job():
    logger.info("=" * 60)
    logger.info("RailBiz AI Agent 작업 시작  [KST %s]", _kst_now().strftime("%Y-%m-%d %H:%M"))
    logger.info("=" * 60)

    announcements, committees, startups = [], [], []

    try:
        from crawler import nara
        logger.info("[1/3] 나라장터 크롤링 시작...")
        announcements = nara.run()
        logger.info("나라장터: %d건 수집", len(announcements))
    except Exception:
        logger.error("나라장터 크롤링 오류:\n%s", traceback.format_exc())

    try:
        from crawler import committee
        logger.info("[2/3] 위원 모집 공고 크롤링 시작...")
        committees = committee.run()
        logger.info("위원모집: %d건 수집", len(committees))
    except Exception:
        logger.error("위원모집 크롤링 오류:\n%s", traceback.format_exc())

    try:
        from crawler import startup
        logger.info("[3/3] 창업지원사업 크롤링 시작...")
        startups = startup.run()
        logger.info("창업지원: %d건 수집", len(startups))
    except Exception:
        logger.error("창업지원 크롤링 오류:\n%s", traceback.format_exc())

    try:
        from ai.summarize import summarize
        logger.info("AI 요약 생성 중...")
        summary = summarize(announcements, committees, startups)
        logger.info("요약 완료 (%d자)", len(summary))
    except Exception:
        logger.error("AI 요약 오류:\n%s", traceback.format_exc())
        summary = (
            f"요약 생성 실패 — 수집 결과: 입찰 {len(announcements)}건 / "
            f"위원모집 {len(committees)}건 / 창업지원 {len(startups)}건"
        )

    try:
        from mailer.send_email import send
        logger.info("이메일 발송 중...")
        ok = send(summary, announcements, committees, startups)
        if ok:
            logger.info("이메일 발송 성공")
        else:
            logger.warning("이메일 발송 실패 (로그 확인)")
    except Exception:
        logger.error("이메일 발송 오류:\n%s", traceback.format_exc())

    logger.info("=" * 60)
    logger.info(
        "작업 완료 — 입찰 %d건 / 위원모집 %d건 / 창업지원 %d건",
        len(announcements), len(committees), len(startups),
    )
    logger.info("=" * 60)


def _today_email_sent() -> bool:
    """오늘(KST 기준) 이메일 발송 성공 여부 확인."""
    try:
        from db.database import get_conn
        conn = get_conn()
        today_kst = _kst_today()
        row = conn.execute(
            "SELECT COUNT(*) FROM email_logs WHERE status='success' AND date(sent_at)=?",
            (today_kst,),
        ).fetchone()
        conn.close()
        return row[0] > 0
    except Exception:
        return False


def _should_catchup() -> bool:
    """KST 기준으로 오늘 07:00이 지났는데 이메일이 안 갔으면 True."""
    now_kst = _kst_now()
    scheduled_passed = (
        now_kst.hour > SCHEDULE_HOUR
        or (now_kst.hour == SCHEDULE_HOUR and now_kst.minute >= SCHEDULE_MINUTE)
    )
    return scheduled_passed and not _today_email_sent()


def _utc_schedule_time() -> str:
    """KST 07:00 → UTC 변환 (서버가 UTC이므로 -9시간)."""
    utc_hour = (SCHEDULE_HOUR - 9) % 24
    return f"{utc_hour:02d}:{SCHEDULE_MINUTE:02d}"


def main():
    now_kst = _kst_now()
    utc_sched = _utc_schedule_time()

    logger.info("RailBiz AI Agent 시작")
    logger.info("서버시간(UTC): %s | 한국시간(KST): %s",
                datetime.utcnow().strftime("%H:%M"), now_kst.strftime("%H:%M"))
    logger.info("발송 스케줄: 매일 KST %02d:%02d  (서버 UTC %s)", SCHEDULE_HOUR, SCHEDULE_MINUTE, utc_sched)

    init_db()

    schedule.every().day.at(utc_sched).do(run_job)

    if "--run-now" in sys.argv or os.environ.get("RUN_NOW", "").lower() in ("1", "true", "yes"):
        logger.info("즉시 실행 모드 (--run-now)")
        run_job()
    elif _should_catchup():
        logger.info(
            "⚡ Catch-up 실행 — KST %s 기준 %02d:%02d 이후 재시작됐으나 오늘 이메일 미발송. 지금 바로 실행합니다.",
            now_kst.strftime("%Y-%m-%d"), SCHEDULE_HOUR, SCHEDULE_MINUTE,
        )
        run_job()
    else:
        next_run_utc = schedule.next_run()
        if next_run_utc:
            from datetime import timezone, timedelta
            next_kst = next_run_utc.replace(tzinfo=timezone.utc).astimezone(KST)
            logger.info("다음 발송 예정: KST %s", next_kst.strftime("%Y-%m-%d %H:%M"))

    logger.info("스케줄러 대기 중... (Ctrl+C로 종료)")
    while True:
        schedule.run_pending()
        time.sleep(30)


if __name__ == "__main__":
    main()
