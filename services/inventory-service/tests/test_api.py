"""Інтеграційні тести REST API inventory-service (FastAPI + SQLAlchemy + SQLite)."""

from app import crud
from app.database import Database


def test_health(client):
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "service": "inventory-service", "database": "up"}


def test_list_items_empty(client):
    response = client.get("/api/items")
    assert response.status_code == 200
    assert response.json() == []


def test_create_and_get_item(client, item_payload):
    created = client.post("/api/items", json=item_payload)
    assert created.status_code == 201
    body = created.json()
    assert body["id"] > 0
    assert body["name"] == "Jameson 0.7"
    assert body["remaining_ml"] is None

    fetched = client.get(f"/api/items/{body['id']}")
    assert fetched.status_code == 200
    assert fetched.json()["name"] == "Jameson 0.7"


def test_create_duplicate_name_returns_409(client, item_payload):
    assert client.post("/api/items", json=item_payload).status_code == 201
    response = client.post("/api/items", json=item_payload)
    assert response.status_code == 409


def test_create_invalid_weights_returns_422(client, item_payload):
    item_payload["full_weight_g"] = 400
    response = client.post("/api/items", json=item_payload)
    assert response.status_code == 422


def test_get_missing_item_returns_404(client):
    response = client.get("/api/items/999")
    assert response.status_code == 404
    assert response.json()["detail"] == "Item 999 not found"


def test_update_item(client, item_payload):
    item_id = client.post("/api/items", json=item_payload).json()["id"]
    item_payload["min_stock_ml"] = 500
    item_payload["category"] = "irish whiskey"
    response = client.put(f"/api/items/{item_id}", json=item_payload)
    assert response.status_code == 200
    assert response.json()["min_stock_ml"] == 500
    assert response.json()["category"] == "irish whiskey"


def test_update_recalculates_weighings(client, item_payload):
    item_id = client.post("/api/items", json=item_payload).json()["id"]
    client.post(f"/api/items/{item_id}/weighings", json={"weight_g": 850})
    item_payload["volume_ml"] = 1000
    response = client.put(f"/api/items/{item_id}", json=item_payload)
    assert response.json()["remaining_ml"] == 500.0


def test_delete_item(client, item_payload):
    item_id = client.post("/api/items", json=item_payload).json()["id"]
    assert client.delete(f"/api/items/{item_id}").status_code == 204
    assert client.get(f"/api/items/{item_id}").status_code == 404


def test_add_weighing_updates_remaining(client, item_payload):
    item_id = client.post("/api/items", json=item_payload).json()["id"]
    weighing = client.post(f"/api/items/{item_id}/weighings", json={"weight_g": 850})
    assert weighing.status_code == 201
    assert weighing.json()["remaining_ml"] == 350.0

    item = client.get(f"/api/items/{item_id}").json()
    assert item["remaining_ml"] == 350.0
    assert item["fill_percent"] == 50.0
    assert item["last_counted_at"] is not None


def test_latest_weighing_is_used(client, item_payload):
    item_id = client.post("/api/items", json=item_payload).json()["id"]
    client.post(f"/api/items/{item_id}/weighings", json={"weight_g": 1180})
    client.post(f"/api/items/{item_id}/weighings", json={"weight_g": 520})
    history = client.get(f"/api/items/{item_id}/weighings").json()
    assert [w["remaining_ml"] for w in history] == [700.0, 0.0]
    assert client.get(f"/api/items/{item_id}").json()["remaining_ml"] == 0.0


def test_weighing_for_missing_item_returns_404(client):
    response = client.post("/api/items/42/weighings", json={"weight_g": 500})
    assert response.status_code == 404


def test_weighing_negative_weight_returns_422(client, item_payload):
    item_id = client.post("/api/items", json=item_payload).json()["id"]
    response = client.post(f"/api/items/{item_id}/weighings", json={"weight_g": -5})
    assert response.status_code == 422


def test_seed_demo_data_is_idempotent():
    database = Database("sqlite://")
    database.create_all()
    with database.session_factory() as db:
        assert crud.seed_demo_data(db) == len(crud.DEMO_ITEMS)
        assert crud.seed_demo_data(db) == 0
        items = crud.list_items(db)
        assert len(items) == len(crud.DEMO_ITEMS)
        assert all(len(item.weighings) == 1 for item in items)
    database.engine.dispose()
