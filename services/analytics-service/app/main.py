import logging
from collections.abc import Callable
from contextlib import asynccontextmanager
from typing import Any

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from redis import Redis

from app import analytics
from app.clients import Cache, InventoryClient, InventoryUnavailableError
from app.config import Settings, get_settings

logger = logging.getLogger("analytics-service")
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")


def create_app(
    settings: Settings | None = None,
    inventory: InventoryClient | None = None,
    redis: Redis | None = None,
) -> FastAPI:
    settings = settings or get_settings()
    inventory = inventory or InventoryClient(settings.inventory_url, timeout=settings.http_timeout_seconds)
    redis = redis or Redis.from_url(settings.redis_url, socket_connect_timeout=2, socket_timeout=2)
    cache = Cache(redis, settings.cache_ttl_seconds)

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        yield
        inventory.close()

    app = FastAPI(title="Bar Inventory — analytics-service", version="1.0.0", lifespan=lifespan)

    @app.exception_handler(InventoryUnavailableError)
    async def inventory_unavailable_handler(_: Request, exc: InventoryUnavailableError):
        logger.error("Inventory service unavailable: %s", exc)
        return JSONResponse(status_code=502, content={"detail": "inventory-service unavailable"})

    def cached(key: str, compute: Callable[[list[dict[str, Any]]], Any]) -> dict[str, Any]:
        hit = cache.get(key)
        if hit is not None:
            return {"cached": True, "data": hit}
        data = compute(inventory.fetch_items())
        cache.set(key, data)
        return {"cached": False, "data": data}

    @app.get("/health")
    def health():
        redis_ok = cache.is_healthy()
        inventory_ok = inventory.is_healthy()
        body = {
            "status": "ok" if redis_ok and inventory_ok else "degraded",
            "service": settings.app_name,
            "redis": "up" if redis_ok else "down",
            "inventory": "up" if inventory_ok else "down",
        }
        return JSONResponse(status_code=200 if redis_ok and inventory_ok else 503, content=body)

    @app.get("/api/analytics/shortages")
    def shortages():
        return cached("analytics:shortages", analytics.shortage_report)

    @app.get("/api/analytics/summary")
    def summary():
        return cached("analytics:summary", analytics.inventory_summary)

    @app.post("/api/analytics/cache/clear")
    def clear_cache():
        return {"deleted_keys": cache.clear()}

    return app


app = create_app()
