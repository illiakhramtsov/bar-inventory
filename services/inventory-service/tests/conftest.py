import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app


@pytest.fixture()
def client():
    """Інтеграційний клієнт: реальний FastAPI-застосунок + SQLite у пам'яті."""
    settings = Settings(database_url="sqlite://", seed_demo_data=False)
    app = create_app(settings)
    with TestClient(app) as test_client:
        yield test_client
    app.state.database.drop_all()
    app.state.database.engine.dispose()


@pytest.fixture()
def item_payload():
    return {
        "name": "Jameson 0.7",
        "category": "whiskey",
        "volume_ml": 700,
        "full_weight_g": 1180,
        "empty_weight_g": 520,
        "min_stock_ml": 300,
    }
