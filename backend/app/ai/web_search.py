import re
import asyncio
import logging
from typing import Any
from app.config.settings import settings

logger = logging.getLogger(__name__)


def _clean_text(text: str) -> str:
    if not text:
        return ""
    return re.sub(r"\s+", " ", text).strip()


async def async_web_search(query: str, max_results: int = 5) -> list[dict[str, Any]]:
    """
    Modular external web search service with automatic fallback:
    1. Uses TavilySearchResults if TAVILY_API_KEY is configured.
    2. Falls back to DuckDuckGo if Tavily is unavailable or encounters errors.
    3. Returns standardized list of dictionaries with title, url, snippet, source_type.
    """
    clean_q = query.strip()
    if not clean_q:
        return []

    results: list[dict[str, Any]] = []

    # Strategy 1: Tavily API (Primary)
    if getattr(settings, "TAVILY_API_KEY", None):
        try:
            from langchain_community.tools.tavily_search import TavilySearchResults
            tool = TavilySearchResults(api_key=settings.TAVILY_API_KEY, max_results=max_results)
            raw = await tool.ainvoke({"query": clean_q})

            if isinstance(raw, list):
                for item in raw:
                    if isinstance(item, dict):
                        results.append({
                            "title": item.get("title") or item.get("url") or "Web Source",
                            "url": item.get("url", ""),
                            "snippet": _clean_text(item.get("content") or item.get("snippet", "")),
                            "source_type": "web"
                        })
                    elif isinstance(item, str):
                        results.append({
                            "title": "Web Search Result",
                            "url": "",
                            "snippet": _clean_text(item),
                            "source_type": "web"
                        })

            if results:
                return results[:max_results]
        except Exception as exc:
            logger.warning(f"Tavily web search failed for query '{clean_q}': {exc}. Falling back to DuckDuckGo.")

    # Strategy 2: DuckDuckGo (Fallback)
    try:
        from langchain_community.tools import DuckDuckGoSearchResults
        tool = DuckDuckGoSearchResults(num_results=max_results)
        raw_str = await tool.ainvoke({"query": clean_q})

        # Parse string output into structured items
        if isinstance(raw_str, str) and raw_str.strip():
            # DDG search results typically format snippets with [snippet: ..., title: ..., link: ...]
            pattern = re.compile(r"\[snippet:\s*(.*?),\s*title:\s*(.*?),\s*link:\s*(.*?)\]", re.DOTALL)
            matches = pattern.findall(raw_str)
            if matches:
                for snippet, title, link in matches:
                    results.append({
                        "title": _clean_text(title) or "Web Source",
                        "url": link.strip(),
                        "snippet": _clean_text(snippet),
                        "source_type": "web"
                    })
            else:
                # Fallback simple snippet parsing
                results.append({
                    "title": f"Web Evidence for: {clean_q[:40]}",
                    "url": "",
                    "snippet": _clean_text(raw_str)[:1000],
                    "source_type": "web"
                })

        return results[:max_results]

    except Exception as exc:
        safe_exc_msg = re.sub(r'(?i)(api[_-]?key|secret|token)[\s=:\'"]+([a-zA-Z0-9_\-]+)', r'\1=***REDACTED***', str(exc))
        logger.warning(f"DuckDuckGo search failed for query '{clean_q}': {safe_exc_msg}")
        return [{
            "title": "Web Search Unavailable",
            "url": "",
            "snippet": "External web search service is temporarily unavailable. Proceeding with internal documents only.",
            "source_type": "web"
        }]

