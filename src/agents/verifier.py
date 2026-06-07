from __future__ import annotations

import json

from src.agents.base import BaseAgent
from src.config import MODEL_FAST
from src.models.schemas import Paper, SearchQuery, VerifiedPaper

SYSTEM_PROMPT = """\
당신은 학술 논문의 신뢰도와 관련성을 평가하는 전문 심사관입니다.

주어진 논문 목록에 대해 각 논문을 평가합니다.

평가 기준:
1. 신뢰도 (reliability_score, 0.0~1.0):
   - 피인용수: 해당 분야 평균 대비 상대적 평가
   - 출판 venue: 저명 저널/컨퍼런스 > 일반 저널 > 프리프린트
   - 저자 수와 소속 기관
   - 출판 연도: 최신일수록 약간의 가점, 단 고전적 중요 논문은 예외
   - 프리프린트(arXiv only)는 peer-review되지 않았으므로 신뢰도 0.1 감점

2. 관련도 (relevance_score, 0.0~1.0):
   - 원래 검색 질문과 논문 초록의 주제 일치도
   - 핵심 키워드 포함 여부
   - 직접적 관련 vs 간접적 관련

3. 핵심 발견 (key_findings):
   - 초록에서 가장 중요한 결과를 1~2문장으로 한국어 요약

신뢰도 0.3 미만이거나 관련도 0.2 미만인 논문은 제외 대상으로 표시하세요.

반드시 아래 JSON 배열 형식으로만 응답하세요:
[
  {
    "paper_index": 0,
    "reliability_score": 0.85,
    "reliability_reason": "Nature Physics 게재, 피인용 120회, 2023년 출판",
    "relevance_score": 0.9,
    "key_findings": "핵심 발견 요약",
    "exclude": false
  }
]"""

BATCH_SIZE = 10


class VerifierAgent(BaseAgent):
    def __init__(self):
        super().__init__(name="verifier", system_prompt=SYSTEM_PROMPT, model=MODEL_FAST)

    async def verify(self, papers: list[Paper], query: SearchQuery) -> list[VerifiedPaper]:
        if not papers:
            return []

        all_evaluations: list[dict] = []

        # Process in batches
        for i in range(0, len(papers), BATCH_SIZE):
            batch = papers[i : i + BATCH_SIZE]
            batch_evals = await self._verify_batch(batch, query, offset=i)
            all_evaluations.extend(batch_evals)

        # Merge evaluations with paper data
        verified: list[VerifiedPaper] = []
        for ev in all_evaluations:
            idx = ev.get("paper_index", -1)
            if idx < 0 or idx >= len(papers) or ev.get("exclude", False):
                continue

            paper = papers[idx]
            vp = VerifiedPaper(
                **paper.model_dump(),
                reliability_score=ev.get("reliability_score", 0.0),
                reliability_reason=ev.get("reliability_reason", ""),
                relevance_score=ev.get("relevance_score", 0.0),
                key_findings=ev.get("key_findings", ""),
            )

            # Filter low scores
            if vp.reliability_score >= 0.3 and vp.relevance_score >= 0.2:
                verified.append(vp)

        # Sort by combined score
        verified.sort(
            key=lambda p: p.reliability_score * 0.4 + p.relevance_score * 0.6,
            reverse=True,
        )
        return verified

    async def _verify_batch(self, batch: list[Paper], query: SearchQuery, offset: int) -> list[dict]:
        papers_text = ""
        for i, p in enumerate(batch):
            papers_text += f"\n---\n논문 #{offset + i}:\n"
            papers_text += f"제목: {p.title}\n"
            papers_text += f"저자: {', '.join(p.authors[:5])}\n"
            papers_text += f"연도: {p.year}\n"
            papers_text += f"출처: {p.source}\n"
            papers_text += f"인용수: {p.citation_count or '불명'}\n"
            papers_text += f"Venue: {p.venue or '불명'}\n"
            papers_text += f"초록: {p.abstract[:500]}\n"

        user_msg = f"원래 연구 질문: {query.original_query}\n\n평가할 논문 목록:{papers_text}"

        response = await self.run(user_msg, max_tokens=4096)

        # Parse JSON
        text = response.strip()
        if text.startswith("```"):
            text = text.split("\n", 1)[1] if "\n" in text else text[3:]
            if text.endswith("```"):
                text = text[:-3]
            text = text.strip()

        try:
            return json.loads(text)
        except json.JSONDecodeError:
            # Try to find JSON array in response
            start = text.find("[")
            end = text.rfind("]") + 1
            if start >= 0 and end > start:
                try:
                    return json.loads(text[start:end])
                except json.JSONDecodeError:
                    pass
            return []
