"""
한국 주식 [단독] 뉴스 텔레그램 봇 - 메인 실행 파일.

사용법:
    python -m stock_news_bot.main           # 스케줄러 모드 (주기적 크롤링)
    python -m stock_news_bot.main --once    # 1회 실행
    python -m stock_news_bot.main --test    # 크롤링만 테스트 (전송 안함)
"""

import argparse
import asyncio
import logging
import signal
import sys
from datetime import datetime

from apscheduler.schedulers.blocking import BlockingScheduler

from .config import CRAWL_INTERVAL_MINUTES, TELEGRAM_BOT_TOKEN, TELEGRAM_CHAT_ID
from .crawler import crawl_all
from .dedup import DedupStore
from .telegram_bot import send_articles, send_status_message

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
logger = logging.getLogger(__name__)

dedup = DedupStore()


def run_cycle():
    """크롤링 → 중복 필터링 → 텔레그램 전송 1사이클 실행."""
    logger.info("=" * 50)
    logger.info("크롤링 시작: %s", datetime.now().strftime("%Y-%m-%d %H:%M:%S"))

    # 1. 크롤링
    all_articles = crawl_all()
    logger.info("수집된 기사: %d건", len(all_articles))

    if not all_articles:
        logger.info("새로운 [단독] 기사가 없습니다.")
        return

    # 2. 중복 필터링
    new_articles = dedup.filter_new(all_articles)
    logger.info("신규 기사: %d건 (중복 제거: %d건)",
                len(new_articles), len(all_articles) - len(new_articles))

    if not new_articles:
        logger.info("모두 기존에 전송된 기사입니다.")
        return

    # 3. 텔레그램 전송
    sent = send_articles(new_articles)
    logger.info("텔레그램 전송: %d건", sent)

    # 4. 전송 완료 기록
    for article in new_articles:
        dedup.mark_sent(article)
        logger.info("  → [%s] %s", article.source, article.title)

    # 5. 오래된 기록 정리
    dedup.cleanup_old()


def run_test():
    """크롤링만 테스트 (텔레그램 전송 안함)."""
    logger.info("=" * 50)
    logger.info("[테스트 모드] 크롤링만 실행합니다.")

    all_articles = crawl_all()
    logger.info("\n수집된 [단독] 기사 총 %d건:", len(all_articles))

    for i, article in enumerate(all_articles, 1):
        logger.info("  %d. [%s] %s", i, article.source, article.title)
        logger.info("     → %s", article.url)

    stats = dedup.stats()
    logger.info("\nDB 통계: 총 %d건, 오늘 %d건", stats["total"], stats["today"])


def main():
    parser = argparse.ArgumentParser(description="한국 주식 [단독] 뉴스 텔레그램 봇")
    parser.add_argument("--once", action="store_true", help="1회만 실행")
    parser.add_argument("--test", action="store_true", help="크롤링 테스트 (전송 안함)")
    args = parser.parse_args()

    if args.test:
        run_test()
        return

    if args.once:
        run_cycle()
        return

    # 설정 확인
    if not TELEGRAM_BOT_TOKEN or not TELEGRAM_CHAT_ID:
        logger.error(
            "TELEGRAM_BOT_TOKEN과 TELEGRAM_CHAT_ID를 .env 파일에 설정하세요.\n"
            ".env.example 파일을 참고하세요."
        )
        sys.exit(1)

    logger.info("=" * 50)
    logger.info("한국 주식 [단독] 뉴스 봇 시작")
    logger.info("크롤링 주기: %d분", CRAWL_INTERVAL_MINUTES)
    logger.info("=" * 50)

    # 시작 알림
    asyncio.run(send_status_message(
        "🟢 <b>[단독] 뉴스 봇이 시작되었습니다.</b>\n"
        f"⏱ 크롤링 주기: {CRAWL_INTERVAL_MINUTES}분"
    ))

    # 즉시 1회 실행
    run_cycle()

    # 스케줄러 설정
    scheduler = BlockingScheduler()
    scheduler.add_job(
        run_cycle,
        "interval",
        minutes=CRAWL_INTERVAL_MINUTES,
        id="crawl_job",
        max_instances=1,
    )

    # 종료 시그널 처리
    def shutdown(signum, frame):
        logger.info("종료 시그널 수신. 봇을 종료합니다.")
        asyncio.run(send_status_message("🔴 <b>[단독] 뉴스 봇이 종료되었습니다.</b>"))
        scheduler.shutdown(wait=False)
        sys.exit(0)

    signal.signal(signal.SIGINT, shutdown)
    signal.signal(signal.SIGTERM, shutdown)

    try:
        scheduler.start()
    except (KeyboardInterrupt, SystemExit):
        logger.info("봇 종료.")


if __name__ == "__main__":
    main()
