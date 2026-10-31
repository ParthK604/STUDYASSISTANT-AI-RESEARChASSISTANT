import hashlib
import logging
import os

from redis.exceptions import RedisError

from backend.db.redis_client import redis_client

logger = logging.getLogger(__name__)

DEFAULT_DOCUMENT_NAMESPACE = "user_documents"
CACHE_TTL_SECONDS = int(os.getenv("CACHE_TTL_SECONDS", "3600"))


def _normalize(value: str) -> str:
    return " ".join(value.casefold().split())


def _generate_cache_key(
    user_id: str,
    query: str,
    document_namespace: str = DEFAULT_DOCUMENT_NAMESPACE,
) -> str:
    cache_input = "\x1f".join(
        (
            _normalize(user_id),
            _normalize(query),
            _normalize(document_namespace),
        )
    )
    hashed = hashlib.sha256(cache_input.encode("utf-8")).hexdigest()
    return f"agent_cache:{hashed}"


async def get_cached_answer(
    user_id: str,
    query: str,
    document_namespace: str = DEFAULT_DOCUMENT_NAMESPACE,
) -> str | None:
    key = _generate_cache_key(user_id, query, document_namespace)

    try:
        cached = await redis_client.get(key)
    except RedisError:
        print("[CACHE MISS]")
        logger.warning("[CACHE MISS] Redis unavailable for key=%s", key, exc_info=True)
        return None

    if cached is None:
        print("[CACHE MISS]")
        logger.info("[CACHE MISS] key=%s", key)
    else:
        print("[CACHE HIT]")
        logger.info("[CACHE HIT] key=%s", key)

    return cached


async def set_cached_answer(
    user_id: str,
    query: str,
    answer: str,
    document_namespace: str = DEFAULT_DOCUMENT_NAMESPACE,
) -> None:
    key = _generate_cache_key(user_id, query, document_namespace)

    try:
        await redis_client.setex(key, CACHE_TTL_SECONDS, answer)
    except RedisError:
        logger.warning("[CACHE SET] Redis unavailable for key=%s", key, exc_info=True)
        return

    logger.info("[CACHE SET] key=%s ttl=%s", key, CACHE_TTL_SECONDS)