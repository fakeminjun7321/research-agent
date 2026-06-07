from __future__ import annotations

import asyncio
import re

from src.config import MAX_PAPERS
from src.models.schemas import Paper, SearchQuery
from src.tools import arxiv, crossref, semantic_scholar


def _normalize_title(title: str) -> str:
    return re.sub(r"[^a-z0-9]", "", title.lower().strip())


def _deduplicate(papers: list[Paper]) -> list[Paper]:
    seen: dict[str, Paper] = {}
    for p in papers:
        key = p.doi if p.doi else _normalize_title(p.title)
        if not key:
            continue
        if key in seen:
            existing = seen[key]
            # Prefer the one with citation count
            if (p.citation_count or 0) > (existing.citation_count or 0):
                seen[key] = p
        else:
            seen[key] = p
    return list(seen.values())


class ResearcherAgent:
    """Searches academic APIs — no LLM calls needed."""

    async def search(self, query: SearchQuery) -> list[Paper]:
        keywords = query.keywords_en
        scope = query.search_scope

        # Run all three API searches concurrently
        ss_task = semantic_scholar.search(keywords, limit=20)
        arxiv_task = arxiv.search(keywords, scope=scope, limit=20)
        crossref_task = crossref.search(keywords, limit=20)

        results = await asyncio.gather(ss_task, arxiv_task, crossref_task, return_exceptions=True)

        all_papers: list[Paper] = []
        for r in results:
            if isinstance(r, list):
                all_papers.extend(r)

        # Deduplicate and limit
        papers = _deduplicate(all_papers)

        # Filter by date range if specified
        if query.date_range:
            parts = query.date_range.split("-")
            if len(parts) == 2:
                try:
                    start, end = int(parts[0]), int(parts[1])
                    papers = [p for p in papers if p.year == 0 or start <= p.year <= end]
                except ValueError:
                    pass

        # Sort by citation count (descending), papers without citations last
        papers.sort(key=lambda p: p.citation_count or 0, reverse=True)

        return papers[:MAX_PAPERS]
