import sqlite3
import logging
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
from config import DB_PATH

logger = logging.getLogger(__name__)


def get_conn():
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    conn = get_conn()
    c = conn.cursor()

    c.execute("""
        CREATE TABLE IF NOT EXISTS announcements (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title TEXT NOT NULL,
            agency TEXT,
            amount TEXT,
            deadline TEXT,
            url TEXT,
            keyword TEXT,
            source TEXT DEFAULT 'nara',
            collected_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            UNIQUE(title, agency, deadline)
        )
    """)

    c.execute("""
        CREATE TABLE IF NOT EXISTS committee_posts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            organization TEXT,
            title TEXT NOT NULL,
            period TEXT,
            url TEXT,
            keyword TEXT,
            source TEXT DEFAULT 'committee',
            collected_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            UNIQUE(title, organization, period)
        )
    """)

    c.execute("""
        CREATE TABLE IF NOT EXISTS startup_programs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            amount TEXT,
            period TEXT,
            url TEXT,
            keyword TEXT,
            source TEXT DEFAULT 'startup',
            collected_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            UNIQUE(name, period)
        )
    """)

    c.execute("""
        CREATE TABLE IF NOT EXISTS email_logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            sent_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            recipient TEXT,
            subject TEXT,
            status TEXT,
            error_msg TEXT
        )
    """)

    conn.commit()
    conn.close()
    logger.info("DB 초기화 완료: %s", DB_PATH)


def insert_announcement(title, agency, amount, deadline, url, keyword, source="nara"):
    try:
        conn = get_conn()
        conn.execute(
            """INSERT OR IGNORE INTO announcements
               (title, agency, amount, deadline, url, keyword, source)
               VALUES (?, ?, ?, ?, ?, ?, ?)""",
            (title, agency, amount, deadline, url, keyword, source),
        )
        conn.commit()
        affected = conn.total_changes
        conn.close()
        return affected > 0
    except Exception as e:
        logger.error("announcements 저장 오류: %s", e)
        return False


def insert_committee(organization, title, period, url, keyword):
    try:
        conn = get_conn()
        conn.execute(
            """INSERT OR IGNORE INTO committee_posts
               (organization, title, period, url, keyword)
               VALUES (?, ?, ?, ?, ?)""",
            (organization, title, period, url, keyword),
        )
        conn.commit()
        affected = conn.total_changes
        conn.close()
        return affected > 0
    except Exception as e:
        logger.error("committee_posts 저장 오류: %s", e)
        return False


def insert_startup(name, amount, period, url, keyword):
    try:
        conn = get_conn()
        conn.execute(
            """INSERT OR IGNORE INTO startup_programs
               (name, amount, period, url, keyword)
               VALUES (?, ?, ?, ?, ?)""",
            (name, amount, period, url, keyword),
        )
        conn.commit()
        affected = conn.total_changes
        conn.close()
        return affected > 0
    except Exception as e:
        logger.error("startup_programs 저장 오류: %s", e)
        return False


def get_today_announcements():
    conn = get_conn()
    rows = conn.execute(
        """SELECT * FROM announcements
           WHERE date(collected_at) = date('now', 'localtime')
           ORDER BY collected_at DESC"""
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def get_today_committee():
    conn = get_conn()
    rows = conn.execute(
        """SELECT * FROM committee_posts
           WHERE date(collected_at) = date('now', 'localtime')
           ORDER BY collected_at DESC"""
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def get_today_startup():
    conn = get_conn()
    rows = conn.execute(
        """SELECT * FROM startup_programs
           WHERE date(collected_at) = date('now', 'localtime')
           ORDER BY collected_at DESC"""
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def log_email(recipient, subject, status, error_msg=None):
    try:
        from datetime import datetime
        from zoneinfo import ZoneInfo
        kst_now = datetime.now(ZoneInfo("Asia/Seoul")).strftime("%Y-%m-%d %H:%M:%S")
        conn = get_conn()
        conn.execute(
            """INSERT INTO email_logs (sent_at, recipient, subject, status, error_msg)
               VALUES (?, ?, ?, ?, ?)""",
            (kst_now, recipient, subject, status, error_msg),
        )
        conn.commit()
        conn.close()
    except Exception as e:
        logger.error("email_logs 저장 오류: %s", e)
