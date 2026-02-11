"""
텔레그램 메시지 전송 모듈.
"""

import asyncio
import logging

from telegram import Bot
from telegram.constants import ParseMode

from .config import TELEGRAM_BOT_TOKEN, TELEGRAM_CHAT_ID
from .crawler import NewsArticle

logger = logging.getLogger(__name__)

# 텔레그램 메시지 길이 제한
MAX_MESSAGE_LENGTH = 4096


def _format_article(article: NewsArticle) -> str:
    """기사 하나를 텔레그램 메시지 포맷으로 변환."""
    return (
        f"🔴 <b>{_escape_html(article.title)}</b>\n"
        f"📰 {_escape_html(article.source)}\n"
        f"🔗 {article.url}"
    )


def _format_batch(articles: list[NewsArticle]) -> list[str]:
    """여러 기사를 텔레그램 메시지로 포맷. 길이 초과 시 분할."""
    if not articles:
        return []

    messages = []
    current = "📢 <b>[단독] 뉴스 알림</b>\n\n"

    for article in articles:
        entry = _format_article(article) + "\n\n"
        if len(current) + len(entry) > MAX_MESSAGE_LENGTH - 50:
            messages.append(current.rstrip())
            current = "📢 <b>[단독] 뉴스 알림 (계속)</b>\n\n"
        current += entry

    if current.strip():
        messages.append(current.rstrip())

    return messages


def _escape_html(text: str) -> str:
    """텔레그램 HTML 모드용 이스케이프."""
    return (
        text.replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
    )


async def _send_message_async(bot: Bot, chat_id: str, text: str):
    """비동기 메시지 전송."""
    await bot.send_message(
        chat_id=chat_id,
        text=text,
        parse_mode=ParseMode.HTML,
        disable_web_page_preview=True,
    )


async def _send_articles_async(articles: list[NewsArticle]) -> int:
    """기사 목록을 텔레그램으로 전송 (비동기)."""
    if not TELEGRAM_BOT_TOKEN or not TELEGRAM_CHAT_ID:
        logger.error("텔레그램 설정이 없습니다. .env 파일을 확인하세요.")
        return 0

    bot = Bot(token=TELEGRAM_BOT_TOKEN)
    messages = _format_batch(articles)
    sent = 0

    for msg in messages:
        try:
            await _send_message_async(bot, TELEGRAM_CHAT_ID, msg)
            sent += 1
        except Exception as e:
            logger.error("텔레그램 전송 실패: %s", e)

    return sent


def send_articles(articles: list[NewsArticle]) -> int:
    """기사 목록을 텔레그램으로 전송 (동기 래퍼).

    Returns:
        전송 성공한 메시지 수.
    """
    if not articles:
        return 0

    try:
        loop = asyncio.get_event_loop()
        if loop.is_running():
            # 이미 이벤트 루프가 실행 중이면 새 루프 생성
            import concurrent.futures
            with concurrent.futures.ThreadPoolExecutor() as pool:
                result = pool.submit(
                    asyncio.run, _send_articles_async(articles)
                ).result()
            return result
        else:
            return loop.run_until_complete(_send_articles_async(articles))
    except RuntimeError:
        return asyncio.run(_send_articles_async(articles))


async def send_status_message(text: str):
    """상태 메시지를 텔레그램으로 전송."""
    if not TELEGRAM_BOT_TOKEN or not TELEGRAM_CHAT_ID:
        return
    bot = Bot(token=TELEGRAM_BOT_TOKEN)
    try:
        await bot.send_message(
            chat_id=TELEGRAM_CHAT_ID,
            text=text,
            parse_mode=ParseMode.HTML,
        )
    except Exception as e:
        logger.error("상태 메시지 전송 실패: %s", e)
