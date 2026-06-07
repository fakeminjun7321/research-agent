from __future__ import annotations

import asyncio
import hashlib
import json
from pathlib import Path

import httpx

from src.config import API_TIMEOUT, CACHE_DIR
from src.models.schemas import Paper

API_URL = "https://api.semanticscholar.org/graph/v1/paper/search"
FIELDS = "title,authors,year,abstract,citationCount,externalIds,venue,url"


def _cache_path(query: str) -> Path:
    h = hashlib.md5(f"ss:{query}".encode()).hexdigest()
    return CACHE_DIR / f"ss_{h}.json"


async def search(keywords: list[str], limit: int = 20) -> list[Paper]:
    """Search Semantic Scholar with combined keywords and individual fallbacks."""
    papers: list[Paper] = []
    seen_ids: set[str] = set()

    queries = [" ".join(keywords)]
    if len(keywords) > 3:
        queries.append(" ".join(keywords[:3]))

    for query in queries:
        new_papers = await _search_query(query, limit)
        for p in new_papers:
            pid = p.doi or p.title.lower().strip()
            if pid not in seen_ids:
                seen_ids.add(pid)
                papers.append(p)

    return papers


async def _search_query(query: str, limit: int) -> list[Paper]:
    cache = _cache_path(query)
    if cache.exists():
        data = json.loads(cache.read_text())
        return [Paper(**p) for p in data]

    params = {"query": query, "limit": limit, "fields": FIELDS}
    papers: list[Paper] = []

    try:
        async with httpx.AsyncClient(timeout=API_TIMEOUT) as client:
            resp = await client.get(API_URL, params=params)
            resp.raise_for_status()
            result = resp.json()

        for item in result.get("data", []):
            authors = [a.get("name", "") for a in item.get("authors", [])]
            ext = item.get("externalIds", {}) or {}
            paper = Paper(
                title=item.get("title", ""),
                authors=authors,
                year=item.get("year") or 0,
                abstract=item.get("abstract") or "",
                doi=ext.get("DOI"),
                arxiv_id=ext.get("ArXiv"),
                url=item.get("url") or "",
                source="semantic_scholar",
                citation_count=item.get("citationCount"),
                venue=item.get("venue") or None,
            )
            papers.append(paper)

        cache.write_text(json.dumps([p.model_dump() for p in papers], ensure_ascii=False))
    except (httpx.HTTPError, KeyError, json.JSONDecodeError):
        pass

    await asyncio.sleep(0.5)  # rate limit respect
    return papers
