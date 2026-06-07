from __future__ import annotations

import hashlib
import json
from pathlib import Path

import httpx

from src.config import API_TIMEOUT, CACHE_DIR
from src.models.schemas import Paper

API_URL = "https://api.crossref.org/works"


def _cache_path(query: str) -> Path:
    h = hashlib.md5(f"cr:{query}".encode()).hexdigest()
    return CACHE_DIR / f"crossref_{h}.json"


async def search(keywords: list[str], limit: int = 20) -> list[Paper]:
    query = " ".join(keywords)
    cache = _cache_path(query)
    if cache.exists():
        data = json.loads(cache.read_text())
        return [Paper(**p) for p in data]

    params = {
        "query": query,
        "rows": limit,
        "sort": "relevance",
        "select": "DOI,title,author,published-print,abstract,is-referenced-by-count,container-title",
    }
    headers = {"User-Agent": "ResearchAgent/0.1 (mailto:research@example.com)"}

    papers: list[Paper] = []
    try:
        async with httpx.AsyncClient(timeout=API_TIMEOUT) as client:
            resp = await client.get(API_URL, params=params, headers=headers)
            resp.raise_for_status()
            result = resp.json()

        for item in result.get("message", {}).get("items", []):
            title_list = item.get("title", [])
            title = title_list[0] if title_list else ""

            authors = []
            for a in item.get("author", []):
                name = f"{a.get('given', '')} {a.get('family', '')}".strip()
                if name:
                    authors.append(name)

            year = 0
            date_parts = item.get("published-print", {}).get("date-parts", [[]])
            if date_parts and date_parts[0]:
                year = date_parts[0][0] or 0

            venue_list = item.get("container-title", [])
            venue = venue_list[0] if venue_list else None

            abstract = item.get("abstract", "") or ""
            # CrossRef abstracts often have JATS XML tags
            import re
            abstract = re.sub(r"<[^>]+>", "", abstract).strip()

            paper = Paper(
                title=title,
                authors=authors,
                year=year,
                abstract=abstract,
                doi=item.get("DOI"),
                arxiv_id=None,
                url=f"https://doi.org/{item.get('DOI', '')}",
                source="crossref",
                citation_count=item.get("is-referenced-by-count"),
                venue=venue,
            )
            papers.append(paper)

        cache.write_text(json.dumps([p.model_dump() for p in papers], ensure_ascii=False))
    except (httpx.HTTPError, KeyError, json.JSONDecodeError):
        pass

    return papers
