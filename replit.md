# RailBiz AI Agent

철도기술사 사무소 및 출판사 운영에 필요한 입찰·위원모집·창업지원 정보를 매일 자동 수집·요약하여 이메일로 발송하는 AI 에이전트 시스템.

## Run & Operate

- `python app/main.py` — 스케줄러 시작 (매일 오전 7시 자동 실행)
- `python app/main.py --run-now` — 즉시 실행 (테스트용)
- `RUN_NOW=1 python app/main.py` — 환경변수로 즉시 실행

## Stack

- Python 3.11
- requests + BeautifulSoup4 — 웹 크롤링
- schedule — 일정 실행
- smtplib (Gmail SMTP) — 이메일 발송
- SQLite — 수집 데이터 저장 및 중복 방지
- OpenAI / Anthropic (선택) — AI 요약

## Where things live

- `app/main.py` — 진입점 및 스케줄러
- `app/config.py` — 키워드 설정, 환경변수 로드
- `app/crawler/nara.py` — 나라장터 입찰공고 크롤러
- `app/crawler/committee.py` — 위원 모집 공고 크롤러
- `app/crawler/startup.py` — 창업지원사업 크롤러 (K-Startup, 기업마당)
- `app/ai/summarize.py` — AI 요약 (OpenAI/Anthropic 자동 감지)
- `app/mailer/send_email.py` — Gmail SMTP 이메일 발송
- `app/db/database.py` — SQLite DB 초기화 및 CRUD
- `app/templates/email_template.html` — HTML 이메일 템플릿
- `app/data/results.db` — SQLite 데이터베이스 파일
- `app/logs/` — 월별 로그 파일

## Architecture decisions

- 나라장터(G2B) 직접 스크래핑 → 차단 시 기업마당(bizinfo) 자동 대체
- `app/email/` 대신 `app/mailer/` 사용 — Python 표준 라이브러리 `email` 모듈과 충돌 방지
- AI 키 없이도 완전 작동; OPENAI_API_KEY 또는 ANTHROPIC_API_KEY 등록 시 자동 활성화
- 각 크롤러는 독립 실행 가능하며 에러 발생 시 다음 단계 계속 진행 (에러 격리)
- SQLite UNIQUE 제약으로 중복 저장 방지 (INSERT OR IGNORE)

## Product

매일 오전 7시:
1. 나라장터에서 철도 관련 키워드(6개)로 입찰공고 수집
2. 조달청/나라장터에서 위원 모집 공고 수집
3. K-Startup·기업마당에서 창업지원사업 수집
4. AI 요약 (또는 일반 목록 형태) 생성
5. Gmail SMTP로 HTML 이메일 자동 발송

## User preferences

- Python 기반 시스템
- 초기 MVP는 웹 UI 없이 터미널 실행
- 향후 Telegram 연동 가능 구조
- 에러 발생 시에도 계속 실행 유지

## Gotchas

- `app/email/` 폴더명 금지 — Python `email` 표준 라이브러리와 충돌 (app/mailer/ 사용)
- Gmail 발송 시 앱 비밀번호(App Password) 필수 — 일반 비밀번호 불가
  (Google 계정 → 보안 → 2단계 인증 → 앱 비밀번호)
- 나라장터(G2B)는 서버 IP 차단 정책 있음 → 기업마당(bizinfo)으로 자동 폴백
- `urllib3` InsecureRequestWarning: 한국 정부 사이트 SSL 검증 생략 필요 (verify=False)

## Pointers

- 키워드 변경: `app/config.py` 의 `NARA_KEYWORDS`, `COMMITTEE_KEYWORDS`, `STARTUP_KEYWORDS`
- 발송 시간 변경: 환경변수 `SCHEDULE_HOUR`, `SCHEDULE_MINUTE` 또는 `app/config.py`
- 수신자 추가: 환경변수 `EMAIL_RECIPIENTS` 에 쉼표로 구분하여 입력
- AI 활성화: `OPENAI_API_KEY` 또는 `ANTHROPIC_API_KEY` Secret 등록
