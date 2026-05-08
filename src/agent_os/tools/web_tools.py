"""Web tools — search and fetch URLs.

Provides internet access for agents to search the web and fetch
web page content.

Concurrency:
  - web_search: SAFE (read-only, independent)
  - fetch_url: SAFE (read-only, independent)
"""

from __future__ import annotations

import logging

import httpx

from agent_os.tools.base import tool

logger = logging.getLogger(__name__)


@tool(name="web_search", concurrency_safe=True)
async def web_search(query: str, max_results: int = 5) -> str:
    """Search the web for information.

    Note: In production, replace with a real search API (Tavily, SerpAPI, Brave).

    Args:
        query: The search query.
        max_results: Maximum number of results to return. Default: 5.

    Returns:
        Search results as formatted text.
    """
    # Placeholder — in production, integrate with a search API
    # For now, return a helpful message directing to configure a search provider
    return (
        f"[Web Search] Query: '{query}'\n"
        f"Configure a search API provider (Tavily, SerpAPI, Brave) in the agent settings "
        f"to enable live web search. Set SEARCH_API_KEY and SEARCH_PROVIDER in .env."
    )


@tool(name="fetch_url", concurrency_safe=True)
async def fetch_url(url: str, max_length: int = 50000) -> str:
    """Fetch content from a URL and return as text.

    Args:
        url: The URL to fetch.
        max_length: Maximum characters to return. Default: 50000.

    Returns:
        The page content as text, truncated to max_length characters.
    """
    if not url.startswith(("http://", "https://")):
        return f"Error: Invalid URL '{url}'. Must start with http:// or https://"

    try:
        async with httpx.AsyncClient(timeout=30.0, follow_redirects=True) as client:
            response = await client.get(
                url,
                headers={
                    "User-Agent": "Coding-DeepAgent/0.1.0",
                    "Accept": "text/html,text/plain",
                },
            )

        if response.status_code != 200:
            return f"Error: HTTP {response.status_code} from {url}"

        text = response.text

        if len(text) > max_length:
            text = text[:max_length] + f"\n\n... (truncated, original size: {len(text)} chars)"

        return text

    except httpx.TimeoutException:
        return f"Error: Timeout fetching {url}"
    except Exception as e:
        return f"Error fetching {url}: {e}"
