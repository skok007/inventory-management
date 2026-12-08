"""
Tests for purchase order API endpoints and backlog purchase order fields.
"""
import pytest

from mock_data import purchase_orders


@pytest.fixture(autouse=True)
def reset_purchase_orders():
    """Purchase orders live in module-level state shared across tests, so clear it around each test."""
    purchase_orders.clear()
    yield
    purchase_orders.clear()


def first_backlog_id(client):
    response = client.get("/api/backlog")
    assert response.status_code == 200
    items = response.json()
    assert len(items) > 0
    return items[0]["id"]


def make_po(client, backlog_item_id, **overrides):
    """Create a purchase order through the API and return the response."""
    payload = {
        "backlog_item_id": backlog_item_id,
        "supplier_name": "FilterMax Inc",
        "quantity": 350,
        "unit_cost": 12.5,
        "expected_delivery_date": "2026-12-20",
        "notes": "Rush order",
    }
    payload.update(overrides)
    return client.post("/api/purchase-orders", json=payload)


class TestPurchaseOrderEndpoints:
    """Test suite for purchase order endpoints."""

    def test_create_purchase_order(self, client):
        """Test creating a purchase order returns it as pending with a server id."""
        backlog_id = first_backlog_id(client)
        response = make_po(client, backlog_id)
        assert response.status_code == 201

        po = response.json()
        assert po["id"].startswith("PO-")
        assert po["backlog_item_id"] == backlog_id
        assert po["supplier_name"] == "FilterMax Inc"
        assert po["quantity"] == 350
        assert po["unit_cost"] == 12.5
        assert po["expected_delivery_date"] == "2026-12-20"
        assert po["status"].lower() == "pending"
        assert po["notes"] == "Rush order"
        assert "created_date" in po

    def test_create_purchase_order_without_notes(self, client):
        """Test that notes are optional."""
        backlog_id = first_backlog_id(client)
        response = make_po(client, backlog_id, notes=None)
        assert response.status_code == 201
        assert response.json()["notes"] is None

    def test_purchase_order_ids_are_unique(self, client):
        """Test that two purchase orders get different ids."""
        items = client.get("/api/backlog").json()
        assert len(items) >= 2
        first = make_po(client, items[0]["id"]).json()
        second = make_po(client, items[1]["id"]).json()
        assert first["id"] != second["id"]

    def test_get_purchase_order_by_backlog_item(self, client):
        """Test fetching the purchase order for a backlog item."""
        backlog_id = first_backlog_id(client)
        created = make_po(client, backlog_id).json()

        response = client.get(f"/api/purchase-orders/{backlog_id}")
        assert response.status_code == 200
        assert response.json() == created

    def test_get_purchase_order_when_none_exists(self, client):
        """Test fetching a purchase order for a backlog item that has none."""
        backlog_id = first_backlog_id(client)
        response = client.get(f"/api/purchase-orders/{backlog_id}")
        assert response.status_code == 404

        data = response.json()
        assert "detail" in data
        assert "no purchase order" in data["detail"].lower()

    def test_create_purchase_order_for_nonexistent_backlog_item(self, client):
        """Test creating a purchase order for an unknown backlog item."""
        response = make_po(client, "nonexistent-backlog-999")
        assert response.status_code == 404
        assert "not found" in response.json()["detail"].lower()

    def test_create_duplicate_purchase_order(self, client):
        """Test that a backlog item can only have one purchase order."""
        backlog_id = first_backlog_id(client)
        assert make_po(client, backlog_id).status_code == 201

        response = make_po(client, backlog_id)
        assert response.status_code == 409
        assert "already exists" in response.json()["detail"].lower()
        assert len(purchase_orders) == 1

    @pytest.mark.parametrize("overrides", [
        {"supplier_name": "   "},
        {"quantity": 0},
        {"quantity": -5},
        {"unit_cost": -1},
        {"expected_delivery_date": "not-a-date"},
    ])
    def test_create_purchase_order_invalid_input(self, client, overrides):
        """Test that invalid input is rejected with 400 and nothing is stored."""
        backlog_id = first_backlog_id(client)
        response = make_po(client, backlog_id, **overrides)
        assert response.status_code == 400
        assert "detail" in response.json()
        assert purchase_orders == []

    def test_create_purchase_order_missing_fields(self, client):
        """Test that a request missing required fields fails validation."""
        response = client.post("/api/purchase-orders", json={"backlog_item_id": first_backlog_id(client)})
        assert response.status_code == 422


class TestBacklogPurchaseOrderFields:
    """Test suite for purchase order info on /api/backlog."""

    def test_backlog_items_without_po(self, client):
        """Test that backlog items start with no purchase order."""
        for item in client.get("/api/backlog").json():
            assert item["has_purchase_order"] is False
            assert item["purchase_order_id"] is None
            assert item["purchase_order"] is None

    def test_backlog_reflects_created_po(self, client):
        """Test that the backlog exposes purchase_order_id and purchase_order after creation."""
        backlog_id = first_backlog_id(client)
        po = make_po(client, backlog_id).json()

        items = {item["id"]: item for item in client.get("/api/backlog").json()}
        item = items[backlog_id]
        assert item["has_purchase_order"] is True
        assert item["purchase_order_id"] == po["id"]
        assert item["purchase_order"] == po

        # Other items are unaffected
        for other_id, other in items.items():
            if other_id != backlog_id:
                assert other["has_purchase_order"] is False
                assert other["purchase_order_id"] is None
