import redis.asyncio as redis
import redis as sync_redis
from dotenv import load_dotenv
from pathlib import Path
import os

env_path = Path(__file__).resolve().parent.parent / ".env"
load_dotenv(env_path)

REDIS_URL = os.getenv("REDIS_URL", "redis://localhost:6379")

redis_client = redis.from_url(REDIS_URL, decode_responses=True)          # async — used by cache_service.py
redis_client_sync = sync_redis.from_url(REDIS_URL, decode_responses=True)  # sync — used by sync tools like tavily_tool

async def ping_redis():
    return await redis_client.ping()