# 한국 주식 [단독] 뉴스 텔레그램 봇

한국 주요 경제지에서 **[단독]** 태그가 붙은 주식/경제 뉴스를 자동 크롤링하여 텔레그램 채널로 전송하는 봇입니다.

## 크롤링 대상 매체

| 매체 | 방식 | 섹션 |
|------|------|------|
| 한국경제 | 웹 크롤링 | 경제, 금융, 증권 |
| 매일경제 | RSS | 전체, 증권 |
| 조선비즈 | 웹 크롤링 | 증권, 금융, 경제 |
| 이데일리 | RSS | 경제, 증권 |
| 머니투데이 | RSS | 증권, 경제 |
| 서울경제 | 웹 크롤링 | 증권, 경제 |
| 헤럴드경제 | 웹 크롤링 | 증권, 경제 |
| 네이버 증권 | 웹 크롤링 | 메인뉴스, 시장뉴스 |

## 주요 기능

- **[단독] 기사 필터링**: `[단독]`, `【단독】`, `[독점]` 키워드 감지
- **중복 필터링 (2단계)**:
  - URL 기반 정확 매칭
  - 제목 유사도 기반 퍼지 매칭 (75% 이상 유사하면 동일 기사로 판단)
- **자동 정리**: 7일 이상 된 기록 자동 삭제
- **스케줄링**: 설정 가능한 주기로 자동 크롤링 (기본 5분)

## 설치

```bash
pip install -r requirements.txt
```

## 설정

1. `.env.example`을 `.env`로 복사:
```bash
cp .env.example .env
```

2. `.env` 파일 수정:
```env
TELEGRAM_BOT_TOKEN=your_bot_token_here
TELEGRAM_CHAT_ID=your_chat_id_here
CRAWL_INTERVAL_MINUTES=5
```

### 텔레그램 봇 토큰 발급
1. 텔레그램에서 [@BotFather](https://t.me/BotFather) 검색
2. `/newbot` 명령으로 봇 생성
3. 발급된 토큰을 `TELEGRAM_BOT_TOKEN`에 입력

### 채팅 ID 확인
- **채널**: `@채널이름` 형식 또는 숫자 ID
- **개인 채팅**: [@userinfobot](https://t.me/userinfobot)에서 확인

## 실행

```bash
# 스케줄러 모드 (주기적 크롤링)
python -m stock_news_bot.main

# 1회만 실행
python -m stock_news_bot.main --once

# 크롤링 테스트 (텔레그램 전송 안함)
python -m stock_news_bot.main --test
```

## 프로젝트 구조

```
stock_news_bot/
├── __init__.py        # 패키지 초기화
├── __main__.py        # python -m 실행 지원
├── config.py          # 환경 설정
├── crawler.py         # 뉴스 크롤러 (8개 매체)
├── dedup.py           # SQLite 중복 필터링
├── telegram_bot.py    # 텔레그램 전송
└── main.py            # 메인 스케줄러
```
