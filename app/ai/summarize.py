"""AI 요약 모듈 — OpenAI 또는 Anthropic 키가 있으면 자동 활성화."""
import logging
import os
import sys
from datetime import date

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
from config import ANTHROPIC_API_KEY, OPENAI_API_KEY

logger = logging.getLogger(__name__)


def _build_prompt(announcements: list, committees: list, startups: list) -> str:
    today = date.today().strftime("%Y년 %m월 %d일")

    lines = [f"오늘({today}) 수집된 정보를 요약해주세요.\n"]

    lines.append("=== 나라장터 입찰공고 ===")
    if announcements:
        for i, a in enumerate(announcements[:10], 1):
            lines.append(f"{i}. [{a.get('keyword','')}] {a['title']} | {a.get('agency','')} | 마감: {a.get('deadline','')}")
    else:
        lines.append("(수집된 공고 없음)")

    lines.append("\n=== 위원 모집 공고 ===")
    if committees:
        for i, c in enumerate(committees[:10], 1):
            lines.append(f"{i}. {c['title']} | {c.get('organization','')} | 기간: {c.get('period','')}")
    else:
        lines.append("(수집된 공고 없음)")

    lines.append("\n=== 창업/정부지원사업 ===")
    if startups:
        for i, s in enumerate(startups[:10], 1):
            lines.append(f"{i}. {s['name']} | 지원금액: {s.get('amount','미정')} | 기간: {s.get('period','')}")
    else:
        lines.append("(수집된 사업 없음)")

    lines.append("""
아래 형식으로 요약해주세요:

[오늘의 철도·창업 브리핑]

1. 중요 공고 (중요도 ★★★★★~★ 표시)
2. 신규 위원 모집
3. 지원사업 하이라이트
4. 추천 액션 (구체적으로 2~3가지)

- 각 항목에 중요도를 ★ 개수로 표시해주세요.
- 한국어로 작성해주세요.
- 간결하고 핵심 위주로 정리해주세요.
""")

    return "\n".join(lines)


def summarize_with_openai(prompt: str) -> str:
    try:
        import openai
        client = openai.OpenAI(api_key=OPENAI_API_KEY)
        response = client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[
                {
                    "role": "system",
                    "content": "당신은 철도기술사 사무소와 출판사를 운영하는 전문가를 위한 비즈니스 정보 분석 AI입니다.",
                },
                {"role": "user", "content": prompt},
            ],
            max_tokens=1500,
            temperature=0.3,
        )
        return response.choices[0].message.content
    except Exception as e:
        logger.error("OpenAI 요약 오류: %s", e)
        raise


def summarize_with_anthropic(prompt: str) -> str:
    try:
        import anthropic
        client = anthropic.Anthropic(api_key=ANTHROPIC_API_KEY)
        message = client.messages.create(
            model="claude-3-haiku-20240307",
            max_tokens=1500,
            messages=[
                {
                    "role": "user",
                    "content": f"당신은 철도기술사 사무소와 출판사를 운영하는 전문가를 위한 비즈니스 정보 분석 AI입니다.\n\n{prompt}",
                }
            ],
        )
        return message.content[0].text
    except Exception as e:
        logger.error("Anthropic 요약 오류: %s", e)
        raise


def _build_plain_summary(announcements: list, committees: list, startups: list) -> str:
    today = date.today().strftime("%Y년 %m월 %d일")
    lines = [f"[오늘의 철도·창업 브리핑] — {today}\n"]
    lines.append("※ AI 요약을 사용하려면 OPENAI_API_KEY 또는 ANTHROPIC_API_KEY를 설정하세요.\n")

    lines.append("━━━ 1. 나라장터 입찰공고 ━━━")
    if announcements:
        for a in announcements[:10]:
            lines.append(f"  • [{a.get('keyword','')}] {a['title']}")
            if a.get("agency"):
                lines.append(f"    발주처: {a['agency']}")
            if a.get("deadline"):
                lines.append(f"    마감일: {a['deadline']}")
            if a.get("url"):
                lines.append(f"    링크: {a['url']}")
            lines.append("")
    else:
        lines.append("  (오늘 수집된 공고 없음)\n")

    lines.append("━━━ 2. 위원 모집 공고 ━━━")
    if committees:
        for c in committees[:10]:
            lines.append(f"  • {c['title']}")
            if c.get("organization"):
                lines.append(f"    기관: {c['organization']}")
            if c.get("period"):
                lines.append(f"    접수기간: {c['period']}")
            lines.append("")
    else:
        lines.append("  (오늘 수집된 공고 없음)\n")

    lines.append("━━━ 3. 창업/정부지원사업 ━━━")
    if startups:
        for s in startups[:10]:
            lines.append(f"  • {s['name']}")
            if s.get("amount"):
                lines.append(f"    지원금액: {s['amount']}")
            if s.get("period"):
                lines.append(f"    신청기간: {s['period']}")
            lines.append("")
    else:
        lines.append("  (오늘 수집된 사업 없음)\n")

    total = len(announcements) + len(committees) + len(startups)
    lines.append(f"\n총 {total}건 수집 완료")
    return "\n".join(lines)


def summarize(announcements: list, committees: list, startups: list) -> str:
    if not (OPENAI_API_KEY or ANTHROPIC_API_KEY):
        logger.info("AI 키 없음 — 일반 텍스트 요약 사용")
        return _build_plain_summary(announcements, committees, startups)

    prompt = _build_prompt(announcements, committees, startups)

    if OPENAI_API_KEY:
        try:
            logger.info("OpenAI로 요약 중...")
            return summarize_with_openai(prompt)
        except Exception:
            logger.warning("OpenAI 실패, Anthropic 시도...")

    if ANTHROPIC_API_KEY:
        try:
            logger.info("Anthropic으로 요약 중...")
            return summarize_with_anthropic(prompt)
        except Exception:
            logger.warning("Anthropic도 실패, 일반 요약 사용")

    return _build_plain_summary(announcements, committees, startups)
