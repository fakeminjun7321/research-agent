from __future__ import annotations

import json

from src.agents.base import BaseAgent
from src.config import MODEL
from src.models.schemas import SearchQuery

SYSTEM_PROMPT = """\
당신은 학술 리서치 프로젝트의 총괄 기획자입니다.

사용자가 한국어로 연구 주제를 제시하면, 다음을 수행합니다:

1. 질문의 핵심 개념을 파악합니다.
2. 학술 데이터베이스 검색에 최적화된 영어 키워드 3~7개를 생성합니다.
   - 동의어, 관련 용어, 상위/하위 개념을 포함합니다.
   - 너무 넓거나 좁지 않은 적절한 범위를 선택합니다.
3. 검색 범위(분야)를 결정합니다: physics, chemistry, math, cs, biology, general 중 택
4. 검색 기간을 제안합니다 (최근 5년, 10년, 또는 전체).

반드시 아래 JSON 형식으로만 응답하세요. 다른 텍스트는 포함하지 마세요:
{
  "keywords_en": ["keyword1", "keyword2", ...],
  "search_scope": "physics",
  "date_range": "2020-2025",
  "reasoning": "이 키워드를 선택한 이유 (한국어)"
}"""


class OrchestratorAgent(BaseAgent):
    def __init__(self):
        super().__init__(name="orchestrator", system_prompt=SYSTEM_PROMPT, model=MODEL)

    async def analyze(self, user_query: str) -> SearchQuery:
        response = await self.run(user_query)
        # Strip markdown fences if present
        text = response.strip()
        if text.startswith("```"):
            text = text.split("\n", 1)[1] if "\n" in text else text[3:]
            if text.endswith("```"):
                text = text[:-3]
            text = text.strip()

        data = json.loads(text)
        return SearchQuery(
            original_query=user_query,
            keywords_en=data["keywords_en"],
            search_scope=data.get("search_scope", "general"),
            date_range=data.get("date_range"),
            reasoning=data.get("reasoning", ""),
        )
