import json
import logging
from typing import Any

import httpx
from redis import Redis
from redis.exceptions import RedisError

logger = logging.getLogger("analytics-service.clients")


class InventoryUnavailableError(Exception):
    pass


class InventoryClient:
    """HTTP-клієнт до inventory-service."""

    def __init__(self, base_url: str, timeout: float = 5.0, transport: httpx.BaseTransport | None = None) -> None:
        self._client = httpx.Client(base_url=base_url, timeout=timeout, transport=transport)

    def fetch_items(self) -> list[dict[str, Any]]:
        try:
            response = self._client.get("/api/items")
            response.raise_for_status()
        except httpx.HTTPError as exc:
            raise InventoryUnavailableError(str(exc)) from exc
        return response.json()

    def is_healthy(self) -> bool:
        try:
            return self._client.get("/health").status_code == 200
        except httpx.HTTPError:
            return False

    def close(self) -> None:
        self._client.close()


class Cache:
    """JSON-кеш у Redis. Якщо Redis недоступний, сервіс працює без кешу."""

    def __init__(self, redis: Redis, ttl_seconds: int) -> None:
        self._redis = redis
        self._ttl = ttl_seconds

    def get(self, key: str) -> Any | None:
        try:
            raw = self._redis.get(key)
        except RedisError as exc:
            logger.warning("Redis GET failed: %s", exc)
            return None
        return json.loads(raw) if raw is not None else None

    def set(self, key: str, value: Any) -> None:
        try:
            self._redis.set(key, json.dumps(value), ex=self._ttl)
        except RedisError as exc:
            logger.warning("Redis SET failed: %s", exc)

    def clear(self) -> int:
        try:
            keys = list(self._redis.scan_iter("analytics:*"))
            return self._redis.delete(*keys) if keys else 0
        except RedisError as exc:
            logger.warning("Redis clear failed: %s", exc)
            return 0

    def is_healthy(self) -> bool:
        try:
            return bool(self._redis.ping())
        except RedisError:
            return False
