import hashlib
import json
from backend.db.redis_client import redis_client

CACHE_TTL_SECONDS = 1800  # 30 minutes


def _generate_cache_key(query: str) -> str:
    normalized = query.strip().lower()
    hashed = hashlib.sha256(normalized.encode()).hexdigest()
    return f"agent_cache:{hashed}"


async def get_cached_answer(query: str, previous_messages: list):
    if previous_messages:  # only cache fresh conversations
        return None
    key = _generate_cache_key(query)
    cache=await redis_client.get(key)
    # print("Hit" if cache else "Miss")
    return cache


async def set_cached_answer(query: str, previous_messages: list, answer: str):
    if previous_messages:
        return
    key = _generate_cache_key(query)
    # print(f"[CACHE SET] query={query!r} history_len={len(previous_messages)} key={key}")
    await redis_client.setex(key, CACHE_TTL_SECONDS, answer)