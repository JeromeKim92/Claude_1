"""
SQLite 기반 중복 필터링 모듈.

- URL 기반 정확 매칭
- 제목 유사도 기반 퍼지 매칭 (같은 기사를 다른 매체에서 보도한 경우 필터링)
- 오래된 기사 자동 정리 (기본 7일)
"""

import hashlib
import logging
import sqlite3
from datetime import datetime, timedelta
from difflib import SequenceMatcher

from .crawler import NewsArticle
from .config import DB_PATH

logger = logging.getLogger(__name__)

TITLE_SIMILARITY_THRESHOLD = 0.75  # 제목이 75% 이상 유사하면 중복으로 판단
RETENTION_DAYS = 7  # DB에 보관하는 기간


def _normalize_title(title: str) -> str:
    """비교를 위해 제목 정규화: [단독] 태그 제거, 공백 정리."""
    import re
    cleaned = re.sub(r"\[단독\]|【단독】|\[독점\]", "", title)
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    return cleaned


class DedupStore:
    def __init__(self, db_path: str = DB_PATH):
        self.db_path = db_path
        self._init_db()

    def _init_db(self):
        with sqlite3.connect(self.db_path) as conn:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS sent_articles (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    url_hash TEXT NOT NULL,
                    url TEXT NOT NULL,
                    title TEXT NOT NULL,
                    title_normalized TEXT NOT NULL,
                    source TEXT NOT NULL,
                    sent_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """)
            conn.execute("""
                CREATE INDEX IF NOT EXISTS idx_url_hash ON sent_articles(url_hash)
            """)
            conn.execute("""
                CREATE INDEX IF NOT EXISTS idx_sent_at ON sent_articles(sent_at)
            """)
            conn.commit()

    def _url_hash(self, url: str) -> str:
        clean = url.split("?")[0].split("#")[0].rstrip("/")
        return hashlib.sha256(clean.encode()).hexdigest()

    def _is_url_duplicate(self, conn: sqlite3.Connection, article: NewsArticle) -> bool:
        """URL 기반 정확 중복 체크."""
        url_hash = self._url_hash(article.url)
        row = conn.execute(
            "SELECT 1 FROM sent_articles WHERE url_hash = ?", (url_hash,)
        ).fetchone()
        return row is not None

    def _is_title_duplicate(self, conn: sqlite3.Connection, article: NewsArticle) -> bool:
        """제목 유사도 기반 퍼지 중복 체크 (최근 24시간 내 기사와 비교)."""
        cutoff = (datetime.now() - timedelta(hours=24)).isoformat()
        rows = conn.execute(
            "SELECT title_normalized FROM sent_articles WHERE sent_at > ?",
            (cutoff,),
        ).fetchall()

        norm_title = _normalize_title(article.title)
        for (existing_title,) in rows:
            similarity = SequenceMatcher(None, norm_title, existing_title).ratio()
            if similarity >= TITLE_SIMILARITY_THRESHOLD:
                logger.debug(
                    "제목 유사 중복 감지 (%.0f%%): '%s' ≈ '%s'",
                    similarity * 100, norm_title, existing_title,
                )
                return True
        return False

    def filter_new(self, articles: list[NewsArticle]) -> list[NewsArticle]:
        """이미 전송된 기사를 제외하고 새 기사만 반환."""
        new_articles = []
        with sqlite3.connect(self.db_path) as conn:
            for article in articles:
                if self._is_url_duplicate(conn, article):
                    continue
                if self._is_title_duplicate(conn, article):
                    continue
                new_articles.append(article)
        return new_articles

    def mark_sent(self, article: NewsArticle):
        """기사를 전송 완료로 기록."""
        with sqlite3.connect(self.db_path) as conn:
            conn.execute(
                """INSERT INTO sent_articles (url_hash, url, title, title_normalized, source)
                   VALUES (?, ?, ?, ?, ?)""",
                (
                    self._url_hash(article.url),
                    article.url,
                    article.title,
                    _normalize_title(article.title),
                    article.source,
                ),
            )
            conn.commit()

    def cleanup_old(self, days: int = RETENTION_DAYS):
        """오래된 기록 정리."""
        cutoff = (datetime.now() - timedelta(days=days)).isoformat()
        with sqlite3.connect(self.db_path) as conn:
            deleted = conn.execute(
                "DELETE FROM sent_articles WHERE sent_at < ?", (cutoff,)
            ).rowcount
            conn.commit()
            if deleted:
                logger.info("오래된 기록 %d건 정리 완료", deleted)

    def stats(self) -> dict:
        """DB 통계 반환."""
        with sqlite3.connect(self.db_path) as conn:
            total = conn.execute("SELECT COUNT(*) FROM sent_articles").fetchone()[0]
            today = conn.execute(
                "SELECT COUNT(*) FROM sent_articles WHERE date(sent_at) = date('now')"
            ).fetchone()[0]
        return {"total": total, "today": today}
