"""
한국 경제 뉴스 [단독] 기사 크롤러

대상 매체:
- 한국경제 (hankyung.com)
- 매일경제 (mk.co.kr)
- 조선비즈 (biz.chosun.com)
- 이데일리 (edaily.co.kr)
- 머니투데이 (mt.co.kr)
- 서울경제 (sedaily.com)
- 헤럴드경제 (biz.heraldcorp.com)
"""

import logging
import re
from dataclasses import dataclass
from typing import Optional
from urllib.parse import urljoin

import requests
from bs4 import BeautifulSoup

from .config import EXCLUSIVE_KEYWORDS, REQUEST_HEADERS, REQUEST_TIMEOUT

logger = logging.getLogger(__name__)


@dataclass
class NewsArticle:
    title: str
    url: str
    source: str
    published: Optional[str] = None

    @property
    def unique_key(self) -> str:
        """URL 기반 고유 키 (쿼리스트링 제거)."""
        clean = self.url.split("?")[0].split("#")[0].rstrip("/")
        return clean


def _has_exclusive_tag(title: str) -> bool:
    """제목에 [단독] 등의 키워드가 포함되어 있는지 확인."""
    return any(kw in title for kw in EXCLUSIVE_KEYWORDS)


def _fetch(url: str) -> Optional[BeautifulSoup]:
    """URL을 요청하고 BeautifulSoup 객체를 반환."""
    try:
        resp = requests.get(url, headers=REQUEST_HEADERS, timeout=REQUEST_TIMEOUT)
        resp.raise_for_status()
        resp.encoding = resp.apparent_encoding
        return BeautifulSoup(resp.text, "lxml")
    except Exception as e:
        logger.warning("Failed to fetch %s: %s", url, e)
        return None


def _fetch_rss(url: str) -> Optional[BeautifulSoup]:
    """RSS/XML 피드를 요청하고 BeautifulSoup 객체를 반환."""
    try:
        resp = requests.get(url, headers=REQUEST_HEADERS, timeout=REQUEST_TIMEOUT)
        resp.raise_for_status()
        return BeautifulSoup(resp.content, "lxml-xml")
    except Exception as e:
        logger.warning("Failed to fetch RSS %s: %s", url, e)
        return None


# ── 한국경제 ──────────────────────────────────────────────

def crawl_hankyung() -> list[NewsArticle]:
    """한국경제 증권 섹션 크롤링."""
    articles = []
    urls = [
        "https://www.hankyung.com/economy",
        "https://www.hankyung.com/finance",
        "https://www.hankyung.com/stock",
    ]
    for page_url in urls:
        soup = _fetch(page_url)
        if not soup:
            continue
        for a_tag in soup.select("a[href]"):
            title = a_tag.get_text(strip=True)
            if not title or not _has_exclusive_tag(title):
                continue
            href = a_tag["href"]
            if not href.startswith("http"):
                href = urljoin(page_url, href)
            articles.append(NewsArticle(
                title=title,
                url=href,
                source="한국경제",
            ))
    return articles


# ── 매일경제 ──────────────────────────────────────────────

def crawl_mk() -> list[NewsArticle]:
    """매일경제 RSS + 증권 섹션 크롤링."""
    articles = []
    # RSS 피드
    rss_urls = [
        "https://www.mk.co.kr/rss/30000001/",  # 전체
        "https://www.mk.co.kr/rss/30100041/",  # 증권
    ]
    for rss_url in rss_urls:
        soup = _fetch_rss(rss_url)
        if not soup:
            continue
        for item in soup.find_all("item"):
            title_tag = item.find("title")
            link_tag = item.find("link")
            if not title_tag or not link_tag:
                continue
            title = title_tag.get_text(strip=True)
            link = link_tag.get_text(strip=True)
            if _has_exclusive_tag(title):
                pub_date = None
                pd_tag = item.find("pubDate")
                if pd_tag:
                    pub_date = pd_tag.get_text(strip=True)
                articles.append(NewsArticle(
                    title=title,
                    url=link,
                    source="매일경제",
                    published=pub_date,
                ))
    return articles


# ── 조선비즈 ──────────────────────────────────────────────

def crawl_chosunbiz() -> list[NewsArticle]:
    """조선비즈 경제/증권 크롤링."""
    articles = []
    urls = [
        "https://biz.chosun.com/stock/",
        "https://biz.chosun.com/finance/",
        "https://biz.chosun.com/economy/",
    ]
    for page_url in urls:
        soup = _fetch(page_url)
        if not soup:
            continue
        for a_tag in soup.select("a[href]"):
            title = a_tag.get_text(strip=True)
            if not title or not _has_exclusive_tag(title):
                continue
            href = a_tag["href"]
            if not href.startswith("http"):
                href = urljoin(page_url, href)
            articles.append(NewsArticle(
                title=title,
                url=href,
                source="조선비즈",
            ))
    return articles


# ── 이데일리 ──────────────────────────────────────────────

def crawl_edaily() -> list[NewsArticle]:
    """이데일리 RSS 크롤링."""
    articles = []
    rss_urls = [
        "https://www.edaily.co.kr/rss/economy.xml",
        "https://www.edaily.co.kr/rss/stock.xml",
    ]
    for rss_url in rss_urls:
        soup = _fetch_rss(rss_url)
        if not soup:
            continue
        for item in soup.find_all("item"):
            title_tag = item.find("title")
            link_tag = item.find("link")
            if not title_tag or not link_tag:
                continue
            title = title_tag.get_text(strip=True)
            link = link_tag.get_text(strip=True)
            if _has_exclusive_tag(title):
                pub_date = None
                pd_tag = item.find("pubDate")
                if pd_tag:
                    pub_date = pd_tag.get_text(strip=True)
                articles.append(NewsArticle(
                    title=title,
                    url=link,
                    source="이데일리",
                    published=pub_date,
                ))
    return articles


# ── 머니투데이 ────────────────────────────────────────────

def crawl_mt() -> list[NewsArticle]:
    """머니투데이 RSS 크롤링."""
    articles = []
    rss_urls = [
        "https://rss.mt.co.kr/mt_stock.xml",
        "https://rss.mt.co.kr/mt_economy.xml",
    ]
    for rss_url in rss_urls:
        soup = _fetch_rss(rss_url)
        if not soup:
            continue
        for item in soup.find_all("item"):
            title_tag = item.find("title")
            link_tag = item.find("link")
            if not title_tag or not link_tag:
                continue
            title = title_tag.get_text(strip=True)
            link = link_tag.get_text(strip=True)
            if _has_exclusive_tag(title):
                pub_date = None
                pd_tag = item.find("pubDate")
                if pd_tag:
                    pub_date = pd_tag.get_text(strip=True)
                articles.append(NewsArticle(
                    title=title,
                    url=link,
                    source="머니투데이",
                    published=pub_date,
                ))
    return articles


# ── 서울경제 ──────────────────────────────────────────────

def crawl_sedaily() -> list[NewsArticle]:
    """서울경제 증권/경제 크롤링."""
    articles = []
    urls = [
        "https://www.sedaily.com/NewsList/GC",  # 증권
        "https://www.sedaily.com/NewsList/GA",  # 경제
    ]
    for page_url in urls:
        soup = _fetch(page_url)
        if not soup:
            continue
        for a_tag in soup.select("a[href]"):
            title = a_tag.get_text(strip=True)
            if not title or not _has_exclusive_tag(title):
                continue
            href = a_tag["href"]
            if not href.startswith("http"):
                href = urljoin(page_url, href)
            articles.append(NewsArticle(
                title=title,
                url=href,
                source="서울경제",
            ))
    return articles


# ── 헤럴드경제 ────────────────────────────────────────────

def crawl_herald() -> list[NewsArticle]:
    """헤럴드경제 비즈 섹션 크롤링."""
    articles = []
    urls = [
        "http://biz.heraldcorp.com/list.php?ct=010104000000",  # 증권
        "http://biz.heraldcorp.com/list.php?ct=010101000000",  # 경제
    ]
    for page_url in urls:
        soup = _fetch(page_url)
        if not soup:
            continue
        for a_tag in soup.select("a[href]"):
            title = a_tag.get_text(strip=True)
            if not title or not _has_exclusive_tag(title):
                continue
            href = a_tag["href"]
            if not href.startswith("http"):
                href = urljoin(page_url, href)
            articles.append(NewsArticle(
                title=title,
                url=href,
                source="헤럴드경제",
            ))
    return articles


# ── 네이버 증권 뉴스 (포괄) ───────────────────────────────

def crawl_naver_finance() -> list[NewsArticle]:
    """네이버 증권 뉴스 섹션 크롤링 (여러 매체 기사를 한번에 수집)."""
    articles = []
    urls = [
        "https://finance.naver.com/news/mainnews.naver",
        "https://finance.naver.com/news/news_list.naver?mode=LSS3D&section_id=101&section_id2=258&section_id3=401",
        "https://finance.naver.com/news/news_list.naver?mode=LSS3D&section_id=101&section_id2=258&section_id3=402",
    ]
    for page_url in urls:
        soup = _fetch(page_url)
        if not soup:
            continue
        for a_tag in soup.select("a[href]"):
            title = a_tag.get_text(strip=True)
            if not title or not _has_exclusive_tag(title):
                continue
            href = a_tag.get("href", "")
            if not href.startswith("http"):
                href = urljoin(page_url, href)
            # 네이버 뉴스는 source를 기사 제목에서 추출하기 어려우므로 통합 표기
            articles.append(NewsArticle(
                title=title,
                url=href,
                source="네이버증권",
            ))
    return articles


# ── 통합 크롤링 함수 ─────────────────────────────────────

ALL_CRAWLERS = [
    ("한국경제", crawl_hankyung),
    ("매일경제", crawl_mk),
    ("조선비즈", crawl_chosunbiz),
    ("이데일리", crawl_edaily),
    ("머니투데이", crawl_mt),
    ("서울경제", crawl_sedaily),
    ("헤럴드경제", crawl_herald),
    ("네이버증권", crawl_naver_finance),
]


def crawl_all() -> list[NewsArticle]:
    """모든 매체에서 [단독] 기사를 수집하고 URL 기준 중복 제거."""
    all_articles: list[NewsArticle] = []
    seen_keys: set[str] = set()

    for name, crawler_fn in ALL_CRAWLERS:
        try:
            results = crawler_fn()
            logger.info("[%s] %d개 [단독] 기사 발견", name, len(results))
            for article in results:
                key = article.unique_key
                if key not in seen_keys:
                    seen_keys.add(key)
                    all_articles.append(article)
        except Exception as e:
            logger.error("[%s] 크롤링 실패: %s", name, e)

    logger.info("총 %d개 [단독] 기사 수집 (중복 제거 후)", len(all_articles))
    return all_articles
