"""이메일 발송 모듈 — Gmail SMTP."""
import logging
import os
import smtplib
import sys
from datetime import datetime
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from zoneinfo import ZoneInfo

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
from config import EMAIL_ADDRESS, EMAIL_PASSWORD, EMAIL_RECIPIENTS
from db.database import log_email  # noqa: E402

logger = logging.getLogger(__name__)

TEMPLATE_PATH = os.path.join(os.path.dirname(os.path.dirname(__file__)), "templates", "email_template.html")


def _load_template() -> str:
    try:
        with open(TEMPLATE_PATH, encoding="utf-8") as f:
            return f.read()
    except Exception:
        return "<html><body>{summary_html}</body></html>"


def _items_to_html(items: list, fields: list[tuple]) -> str:
    if not items:
        return "<tr><td colspan='10' style='padding:12px;color:#888;'>수집된 항목 없음</td></tr>"
    rows = []
    for item in items[:15]:
        cells = ""
        for key, label in fields:
            val = item.get(key, "") or ""
            if key == "url" and val:
                cells += f"<td style='padding:8px;border-bottom:1px solid #eee;'><a href='{val}' style='color:#4A90D9;'>링크</a></td>"
            else:
                cells += f"<td style='padding:8px;border-bottom:1px solid #eee;'>{val}</td>"
        rows.append(f"<tr>{cells}</tr>")
    return "\n".join(rows)


def build_html(summary: str, announcements: list, committees: list, startups: list) -> str:
    template = _load_template()
    today_str = datetime.now(ZoneInfo("Asia/Seoul")).strftime("%Y년 %m월 %d일")

    summary_html = summary.replace("\n", "<br>")

    ann_rows = _items_to_html(
        announcements,
        [("keyword", "키워드"), ("title", "공고명"), ("agency", "발주처"), ("amount", "금액"), ("deadline", "마감일"), ("url", "링크")],
    )
    com_rows = _items_to_html(
        committees,
        [("organization", "기관명"), ("title", "모집명"), ("period", "접수기간"), ("url", "링크")],
    )
    sta_rows = _items_to_html(
        startups,
        [("name", "사업명"), ("amount", "지원금액"), ("period", "신청기간"), ("url", "링크")],
    )

    return (
        template.replace("{today}", today_str)
        .replace("{summary_html}", summary_html)
        .replace("{announcement_count}", str(len(announcements)))
        .replace("{committee_count}", str(len(committees)))
        .replace("{startup_count}", str(len(startups)))
        .replace("{ann_rows}", ann_rows)
        .replace("{com_rows}", com_rows)
        .replace("{sta_rows}", sta_rows)
    )


def send(summary: str, announcements: list, committees: list, startups: list) -> bool:
    if not EMAIL_ADDRESS or not EMAIL_PASSWORD:
        logger.error("이메일 설정 없음 — EMAIL_ADDRESS, EMAIL_PASSWORD 환경변수를 확인하세요.")
        return False

    today_str = datetime.now(ZoneInfo("Asia/Seoul")).strftime("%Y.%m.%d")
    subject = f"[RailBiz AI] {today_str} 오늘의 철도·창업 브리핑"
    recipients = [r.strip() for r in EMAIL_RECIPIENTS.split(",") if r.strip()]
    if not recipients:
        recipients = [EMAIL_ADDRESS]

    html_body = build_html(summary, announcements, committees, startups)

    for recipient in recipients:
        msg = MIMEMultipart("alternative")
        msg["From"] = EMAIL_ADDRESS
        msg["To"] = recipient
        msg["Subject"] = subject

        text_part = MIMEText(summary, "plain", "utf-8")
        html_part = MIMEText(html_body, "html", "utf-8")
        msg.attach(text_part)
        msg.attach(html_part)

        try:
            with smtplib.SMTP_SSL("smtp.gmail.com", 465) as server:
                server.login(EMAIL_ADDRESS, EMAIL_PASSWORD)
                server.sendmail(EMAIL_ADDRESS, recipient, msg.as_string())
            logger.info("이메일 발송 완료 → %s", recipient)
            log_email(recipient, subject, "success")
        except smtplib.SMTPAuthenticationError as e:
            msg_err = f"Gmail 인증 오류: {e}. 앱 비밀번호를 사용하고 있는지 확인하세요."
            logger.error(msg_err)
            log_email(recipient, subject, "failed", msg_err)
            return False
        except Exception as e:
            logger.error("이메일 발송 오류 (%s): %s", recipient, e)
            log_email(recipient, subject, "failed", str(e))

    return True
