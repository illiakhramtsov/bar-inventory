"""Інтеграційні тести API analytics-service (FastAPI + fakeredis + mock inventory-service)."""

from redis.exceptions import ConnectionError as RedisConnectionError

from tests.conftest import FakeInventory, make_client


def test_health_ok(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {
        "status": "ok",
        "service": "analytics-service",
        "redis": "up",
        "inventory": "up",
    }


def test_health_degraded_when_inventory_down(redis):
    with make_client(FakeInventory(healthy=False), redis) as client:
        response = client.get("/health")
    assert response.status_code == 503
    assert response.json()["inventory"] == "down"


def test_shortages_first_call_not_cached_then_cached(client, fake_inventory):
    first = client.get("/api/analytics/shortages")
    assert first.status_code == 200
    assert first.json()["cached"] is False
    assert [row["id"] for row in first.json()["data"]] == [3, 1]

    second = client.get("/api/analytics/shortages")
    assert second.json()["cached"] is True
    assert second.json()["data"] == first.json()["data"]
    assert fake_inventory.calls == 1  # другий запит обслужено з Redis


def test_summary_endpoint(client):
    response = client.get("/api/analytics/summary")
    assert response.status_code == 200
    data = response.json()["data"]
    assert data["total_items"] == 4
    assert data["items_below_min"] == 2


def test_cache_clear_forces_refetch(client, fake_inventory):
    client.get("/api/analytics/shortages")
    client.get("/api/analytics/summary")
    cleared = client.post("/api/analytics/cache/clear")
    assert cleared.json() == {"deleted_keys": 2}
    assert client.get("/api/analytics/shortages").json()["cached"] is False
    assert fake_inventory.calls == 3


def test_inventory_error_returns_502(redis):
    with make_client(FakeInventory(fail=True), redis) as client:
        response = client.get("/api/analytics/shortages")
    assert response.status_code == 502
    assert response.json() == {"detail": "inventory-service unavailable"}


class BrokenRedis:
    """Redis, що завжди падає з помилкою з'єднання."""

    def __getattr__(self, name):
        def fail(*args, **kwargs):
            raise RedisConnectionError("redis down")

        return fail


def test_works_without_redis():
    fake = FakeInventory()
    with make_client(fake, BrokenRedis()) as client:
        first = client.get("/api/analytics/shortages")
        second = client.get("/api/analytics/shortages")
        health = client.get("/health")
    assert first.status_code == 200 and second.status_code == 200
    assert second.json()["cached"] is False
    assert fake.calls == 2
    assert health.status_code == 503
    assert health.json()["redis"] == "down"
