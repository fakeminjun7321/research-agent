from __future__ import annotations

from datetime import datetime

from src.agents.base import BaseAgent
from src.config import MODEL
from src.models.schemas import ResearchReport, SearchQuery, VerifiedPaper

SYSTEM_PROMPT_RESEARCH = """\
당신은 학술 리서치 리포트를 작성하는 전문가입니다.

검증이 완료된 논문 목록을 받아 체계적인 리서치 리포트를 마크다운으로 작성합니다.

리포트 구조:
1. **연구 주제 개요**: 사용자의 원래 질문을 학술적 맥락에서 설명
2. **핵심 발견 요약**: 전체 논문에서 도출된 주요 결론 3~5개
3. **주제별 분류**: 논문들을 하위 주제/접근법별로 그룹화하여 정리
4. **개별 논문 상세**: 각 논문의 제목, 저자, 연도, 핵심 내용, 신뢰도
5. **연구 동향 분석**: 시간순 변화, 미해결 문제, 향후 연구 방향
6. **참고문헌**: 전체 논문의 정식 인용 정보 (APA 형식)

작성 규칙:
- 한국어로 작성하되, 논문 제목과 고유명사는 원어 유지
- 각 논문 언급 시 반드시 [저자, 연도] 형식으로 인용 표시
- 신뢰도가 높은 논문(0.7 이상)을 우선적으로 다루기
- 상충되는 연구 결과가 있으면 양쪽 모두 공정하게 제시
- 리포트 분량: 논문 수에 비례하되, 핵심만 간결하게"""

SYSTEM_PROMPT_STUDY = """\
당신은 대학생의 학습을 돕는 학술 튜터입니다.

수집된 논문과 그 내용을 참고 자료로 활용하여, 사용자가 해당 주제를 깊이 이해할 수 있는 **학습 가이드**를 마크다운으로 작성합니다.

논문을 나열하는 것이 아니라, 논문들에서 추출한 지식을 바탕으로 **교과서처럼** 개념을 설명하세요.

학습 가이드 구조:
1. **개요**: 이 주제가 무엇이고, 왜 중요한지 배경 설명
2. **핵심 개념 정리**: 이 주제를 이해하는 데 필요한 기본 개념과 용어를 정의하고 설명
   - 수식이 필요하면 LaTeX 형식으로 포함 (예: $E = mc^2$)
   - 개념 간의 관계와 논리적 흐름을 명확히 서술
3. **주요 이론 및 방법론**: 핵심 이론, 모델, 접근법을 단계적으로 설명
   - 각 방법의 핵심 아이디어, 가정, 적용 범위를 설명
   - 구체적인 예시나 응용 사례를 포함
4. **심화 내용**: 최신 연구에서 밝혀진 새로운 발견이나 확장된 이론
5. **정리 및 핵심 포인트**: 시험에 나올 만한 핵심 내용을 bullet point로 요약
6. **더 공부할 거리**: 추천 키워드, 교과서 챕터, 관련 주제 제안
7. **참고 논문**: 본문에서 참고한 논문 목록 (간략하게)

작성 규칙:
- 한국어로 작성하되, 전문 용어는 영어 병기 (예: 파동함수(wave function))
- 대학교 해당 전공 학부생 수준에 맞춰 설명 (너무 쉽지도, 너무 어렵지도 않게)
- 수식은 유도 과정의 핵심 단계를 포함하여 이해를 도울 것
- 단순히 논문을 요약하지 말고, 개념을 가르치는 톤으로 작성
- "~라는 연구가 있다" 식이 아니라 "~이다", "~로 풀 수 있다" 식의 교과서 문체 사용
- 분량: 충분히 상세하게. 학생이 이것만 읽고 개념을 이해할 수 있어야 함"""


class ReporterAgent(BaseAgent):
    def __init__(self, mode: str = "research"):
        self.mode = mode
        prompt = SYSTEM_PROMPT_STUDY if mode == "study" else SYSTEM_PROMPT_RESEARCH
        super().__init__(name="reporter", system_prompt=prompt, model=MODEL)

    async def generate(self, papers: list[VerifiedPaper], query: SearchQuery) -> ResearchReport:
        papers_text = ""
        for i, p in enumerate(papers):
            papers_text += f"\n---\n논문 #{i + 1}:\n"
            papers_text += f"제목: {p.title}\n"
            papers_text += f"저자: {', '.join(p.authors[:5])}\n"
            papers_text += f"연도: {p.year}\n"
            papers_text += f"DOI: {p.doi or 'N/A'}\n"
            papers_text += f"Venue: {p.venue or 'N/A'}\n"
            papers_text += f"인용수: {p.citation_count or 'N/A'}\n"
            papers_text += f"신뢰도: {p.reliability_score:.2f} ({p.reliability_reason})\n"
            papers_text += f"관련도: {p.relevance_score:.2f}\n"
            papers_text += f"핵심 발견: {p.key_findings}\n"
            papers_text += f"초록: {p.abstract[:400]}\n"

        if self.mode == "study":
            user_msg = (
                f"학습 주제: {query.original_query}\n"
                f"관련 키워드: {', '.join(query.keywords_en)}\n"
                f"분야: {query.search_scope}\n"
                f"\n아래 논문들의 내용을 참고하여, 이 주제에 대한 학습 가이드를 작성해주세요.\n"
                f"논문을 나열하지 말고, 논문에서 얻은 지식을 종합하여 교과서처럼 설명해주세요.\n"
                f"\n참고 논문 ({len(papers)}개):\n{papers_text}"
            )
        else:
            user_msg = (
                f"원래 연구 질문: {query.original_query}\n"
                f"검색 키워드: {', '.join(query.keywords_en)}\n"
                f"검색 분야: {query.search_scope}\n"
                f"\n검증 완료된 논문 목록 ({len(papers)}개):\n{papers_text}"
            )

        report_md = await self.run(user_msg, max_tokens=8192)

        themes: list[str] = []
        for line in report_md.split("\n"):
            if line.startswith("### ") or line.startswith("## "):
                theme = line.lstrip("#").strip()
                if theme and len(theme) < 100:
                    themes.append(theme)

        lines = [l for l in report_md.split("\n") if l.strip()]
        summary = "\n".join(lines[:5])

        return ResearchReport(
            query=query,
            papers=papers,
            summary=summary,
            key_themes=themes[:10],
            report_markdown=report_md,
            generated_at=datetime.now(),
        )
