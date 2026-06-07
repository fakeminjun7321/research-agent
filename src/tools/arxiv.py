from __future__ import annotations

import asyncio
import hashlib
import json
import re
from pathlib import Path

import feedparser
import httpx

from src.config import API_TIMEOUT, CACHE_DIR
from src.models.schemas import Paper

API_URL = "https://export.arxiv.org/api/query"

SCOPE_TO_CATEGORY = {
    "physics": "physics",
    "cs": "cs",
    "math": "math",
    "chemistry": "physics.chem-ph",
    "biology": "q-bio",
}


def _cache_path(query: str) -> Path:
    h = hashlib.md5(f"arxiv:{query}".encode()).hexdigest()
    return CACHE_DIR / f"arxiv_{h}.json"


def _extract_arxiv_id(entry: dict) -> str | None:
    link = entry.get("id", "")
    m = re.search(r"(\d{4}\.\d{4,5})(v\d+)?$", link)
    return m.group(1) if m else None


async def search(keywords: list[str], scope: str = "general", limit: int = 20) -> list[Paper]:
    # Use OR for multi-word keywords, AND for single words
    query_parts = [f"all:{kw}" for kw in keywords[:5]]
    search_query = " OR ".join(query_parts)

    cat = SCOPE_TO_CATEGORY.get(scope)
    if cat:
        search_query = f"({search_query}) AND cat:{cat}"

    cache = _cache_path(search_query)
    if cache.exists():
        data = json.loads(cache.read_text())
        return [Paper(**p) for p in data]

    params = {
        "search_query": search_query,
        "max_results": limit,
        "sortBy": "relevance",
        "sortOrder": "descending",
    }

    papers: list[Paper] = []
    try:
        async with httpx.AsyncClient(timeout=API_TIMEOUT, follow_redirects=True) as client:
            resp = await client.get(API_URL, params=params)
            # arXiv returns 200 even on errors; check for actual entries
            if resp.status_code == 429:
                await asyncio.sleep(3)
                resp = await client.get(API_URL, params=params)
            resp.raise_for_status()

        feed = feedparser.parse(resp.text)
        for entry in feed.entries:
            authors = [a.get("name", "") for a in entry.get("authors", [])]
            year = 0
            if hasattr(entry, "published"):
                m = re.search(r"(\d{4})", entry.published)
                if m:
                    year = int(m.group(1))

            arxiv_id = _extract_arxiv_id(entry)
            paper = Paper(
                title=entry.get("title", "").replace("\n", " ").strip(),
                authors=authors,
                year=year,
                abstract=entry.get("summary", "").replace("\n", " ").strip(),
                doi=None,
                arxiv_id=arxiv_id,
                url=entry.get("link", ""),
                source="arxiv",
                citation_count=None,
                venue="arXiv",
            )
            papers.append(paper)

        cache.write_text(json.dumps([p.model_dump() for p in papers], ensure_ascii=False))
    except (httpx.HTTPError, Exception):
        pass

    return papers
