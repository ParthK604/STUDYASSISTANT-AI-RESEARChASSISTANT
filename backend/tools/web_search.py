import os
import hashlib
from pathlib import Path
from typing import Literal

from dotenv import load_dotenv
from langchain_core.tools import tool
from tavily import TavilyClient

from backend.db.redis_client import redis_client_sync


env_path = Path(__file__).resolve().parent.parent / ".env"

load_dotenv(env_path)

tavily_client = TavilyClient(
    api_key=os.getenv("TAVILY_API_KEY")
)

TTL_GENERAL = 3600   # 1 hour — stable facts
TTL_NEWS = 300        # 5 minutes — time-sensitive


def _generate_tavily_key(query: str, max_results: int, topic: str) -> str:
    normalized = query.strip().lower()
    raw = f"{normalized}:{max_results}:{topic}"
    hashed = hashlib.sha256(raw.encode()).hexdigest()
    return f"tavily_cache:{hashed}"


@tool
def tavily_tool(
    query: str,
    max_results: int = 3,
    topic: Literal["general", "news"] = "general",
) -> str:
    """
    Search the web using Tavily.
    """

    cache_key = _generate_tavily_key(query, max_results, topic)
    cached = redis_client_sync.get(cache_key)

    if cached:
        print(f"[TAVILY CACHE HIT] query={query!r} topic={topic}")
        return cached

    print(f"[TAVILY CACHE MISS] query={query!r} topic={topic}")

    response = tavily_client.search(
        query=query,
        max_results=max_results,
        topic=topic,
    )

    results = response.get("results", [])

    if not results:
        return "No web results found."

    output = []

    for result in results:

        output.append(
            f"Title: {result['title']}\n"
            f"Content: {result['content']}\n"
            f"URL: {result['url']}"
        )

    final_output = "\n\n".join(output)

    ttl = TTL_NEWS if topic == "news" else TTL_GENERAL
    redis_client_sync.setex(cache_key, ttl, final_output)

    return final_output