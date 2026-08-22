from fastapi import APIRouter
from backend.db.redis_client import ping_redis

routerr = APIRouter()

@routerr.get("/health/redis")
async def health_redis():
    try:
        result = await ping_redis()
        return {"status": "ok", "redis_ping": result}
    except Exception as e:
        return {"status": "error", "detail": str(e)}