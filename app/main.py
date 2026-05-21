"""RailBiz AI Agent — 메인 실행 파일."""
import logging
import os
import sys
import time
import traceback
from datetime import datetime, date

import urllib3
import schedule

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

sys.path.insert(0, os.path.dirname(__file__))
from config import LOG_DIR, SCHEDULE_HOUR, SCHEDULE_MINUTE
from db.database import init_db

os.makedirs(LOG_DIR, exist_ok=True)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s — %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
    handlers=[
        logging.StreamHandler(sys.stdout),
        logging.FileHandler(
            os.path.join(LOG_DIR, f"railbiz_{datetime.now().strftime('%Y%m')}.log"),
            encoding="utf-8",
        ),
    ],
)

logger = logging.getLogger("railbiz.main")


def run_job():
    logger.info("=" * 60)
    logger.info("RailBiz AI Agent 작업 시작")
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
        summary = f"요약 생성 실패 — 수집 결과: 입찰 {len(announcements)}건 / 위원모집 {len(committees)}건 / 창업지원 {len(startups)}건"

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
    """오늘 이미 이메일 발송 성공 여부 확인."""
    try:
        from db.database import get_conn
        conn = get_conn()
        row = conn.execute(
            """SELECT COUNT(*) FROM email_logs
               WHERE status='success'
               AND date(sent_at)=date('now','localtime')"""
        ).fetchone()
        conn.close()
        return (row[0] > 0)
    except Exception:
        return False


def _should_catchup() -> bool:
    """오늘 7시가 지났는데 이메일이 안 갔으면 True."""
    now = datetime.now()
    scheduled_passed = (
        now.hour > SCHEDULE_HOUR
        or (now.hour == SCHEDULE_HOUR and now.minute >= SCHEDULE_MINUTE)
    )
    return scheduled_passed and not _today_email_sent()


def main():
    logger.info("RailBiz AI Agent 시작")
    logger.info("스케줄: 매일 %02d:%02d", SCHEDULE_HOUR, SCHEDULE_MINUTE)

    init_db()

    schedule.every().day.at(f"{SCHEDULE_HOUR:02d}:{SCHEDULE_MINUTE:02d}").do(run_job)

    # 즉시 실행 플래그
    if "--run-now" in sys.argv or os.environ.get("RUN_NOW", "").lower() in ("1", "true", "yes"):
        logger.info("즉시 실행 모드 (--run-now)")
        run_job()
    # Catch-up: 오늘 7시가 지났는데 이메일 미발송이면 바로 실행
    elif _should_catchup():
        logger.info("⚡ Catch-up 실행 — 오늘 %02d:%02d 이후 재시작됐으나 이메일 미발송 감지. 지금 바로 실행합니다.", SCHEDULE_HOUR, SCHEDULE_MINUTE)
        run_job()
    else:
        next_run = schedule.next_run()
        logger.info("다음 실행 예정: %s", next_run.strftime("%Y-%m-%d %H:%M") if next_run else "없음")

    logger.info("스케줄러 대기 중... (Ctrl+C로 종료)")
    while True:
        schedule.run_pending()
        time.sleep(30)


if __name__ == "__main__":
    main()
