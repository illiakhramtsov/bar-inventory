import fakeredis
import httpx
import pytest
from fastapi.testclient import TestClient

from app.clients import InventoryClient
from app.config import Settings
from app.main import create_app

SAMPLE_ITEMS = [
    {
        "id": 1,
        "name": "Jameson 0.7",
        "category": "whiskey",
        "volume_ml": 700,
        "min_stock_ml": 300,
        "remaining_ml": 254.5,
        "fill_percent": 36.4,
    },
    {
        "id": 2,
        "name": "Bacardi 1.0",
        "category": "rum",
        "volume_ml": 1000,
        "min_stock_ml": 400,
        "remaining_ml": 884.2,
        "fill_percent": 88.4,
    },
    {
        "id": 3,
        "name": "Finlandia 0.5",
        "category": "vodka",
        "volume_ml": 500,
        "min_stock_ml": 250,
        "remaining_ml": 74.5,
        "fill_percent": 14.9,
    },
    {
        "id": 4,
        "name": "New syrup",
        "category": "syrup",
        "volume_ml": 1000,
        "min_stock_ml": 200,
        "remaining_ml": None,
        "fill_percent": None,
    },
]


class FakeInventory:
    """Імітація inventory-service через httpx.MockTransport (рахує кількість запитів)."""

    def __init__(self, items=None, healthy=True, fail=False):
        self.items = items if items is not None else SAMPLE_ITEMS
        self.healthy = healthy
        self.fail = fail
        self.calls = 0

    def handler(self, request: httpx.Request) -> httpx.Response:
        if request.url.path == "/health":
            return httpx.Response(200 if self.healthy else 503, json={"status": "ok"})
        if request.url.path == "/api/items":
            self.calls += 1
            if self.fail:
                return httpx.Response(500, json={"detail": "boom"})
            return httpx.Response(200, json=self.items)
        return httpx.Response(404)


@pytest.fixture()
def fake_inventory():
    return FakeInventory()


@pytest.fixture()
def redis():
    return fakeredis.FakeRedis()


def make_client(fake: FakeInventory, redis) -> TestClient:
    settings = Settings(inventory_url="http://inventory", redis_url="redis://unused", cache_ttl_seconds=30)
    inventory = InventoryClient("http://inventory", transport=httpx.MockTransport(fake.handler))
    return TestClient(create_app(settings=settings, inventory=inventory, redis=redis))


@pytest.fixture()
def client(fake_inventory, redis):
    with make_client(fake_inventory, redis) as test_client:
        yield test_client
