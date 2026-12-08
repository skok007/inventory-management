"""
Tests for restocking API endpoints.
"""
import pytest

from mock_data import restocking_orders


@pytest.fixture(autouse=True)
def reset_restocking_orders():
    """Submitted orders live in module-level state shared across tests, so clear it around each test."""
    restocking_orders.clear()
    yield
    restocking_orders.clear()


def get_full_recommendation(client):
    """Fetch recommendations with a budget large enough to cover every shortfall."""
    max_budget = client.get("/api/restocking/recommendations?budget=0").json()["max_budget"]
    return client.get(f"/api/restocking/recommendations?budget={max_budget}").json()


class TestRestockingEndpoints:
    """Test suite for restocking recommendation and order endpoints."""

    def test_recommendations_structure(self, client):
        """Test the recommendation response has the expected fields."""
        response = client.get("/api/restocking/recommendations?budget=1000000")
        assert response.status_code == 200

        data = response.json()
        for field in ("budget", "max_budget", "total_cost", "items"):
            assert field in data
        assert len(data["items"]) > 0

        for item in data["items"]:
            for field in ("sku", "name", "category", "quantity_on_hand", "forecasted_demand",
                          "quantity", "unit_cost", "line_cost", "lead_time_days",
                          "quantity_on_order"):
                assert field in item

    def test_zero_budget_recommends_nothing(self, client):
        """Test that a zero budget yields no items but still reports the slider maximum."""
        response = client.get("/api/restocking/recommendations?budget=0")
        assert response.status_code == 200

        data = response.json()
        assert data["items"] == []
        assert data["total_cost"] == 0
        assert data["max_budget"] > 0

    def test_budget_below_cheapest_line_recommends_nothing(self, client):
        """Test that a budget smaller than every line cost yields no items."""
        full = get_full_recommendation(client)
        cheapest = min(item["line_cost"] for item in full["items"])

        response = client.get(f"/api/restocking/recommendations?budget={cheapest - 0.01}")
        assert response.status_code == 200
        assert response.json()["items"] == []

    def test_total_cost_never_exceeds_budget(self, client):
        """Test that the planned spend stays within the budget for several budgets."""
        max_budget = client.get("/api/restocking/recommendations?budget=0").json()["max_budget"]

        for budget in (500, 2500, 10000, 25000, max_budget / 2, max_budget):
            data = client.get(f"/api/restocking/recommendations?budget={budget}").json()
            assert data["total_cost"] <= budget + 0.01

    def test_max_budget_covers_all_shortfalls(self, client):
        """Test that the max budget recommends every forecast with a shortfall."""
        data = get_full_recommendation(client)
        forecasts = client.get("/api/demand").json()

        expected_skus = {
            f["item_sku"] for f in forecasts
            if f["forecasted_demand"] > f["quantity_on_hand"]
        }
        assert {item["sku"] for item in data["items"]} == expected_skus
        assert abs(data["total_cost"] - data["max_budget"]) < 0.01

    def test_items_ordered_by_shortfall(self, client):
        """Test that recommendations are most urgent (largest shortfall) first."""
        items = get_full_recommendation(client)["items"]
        shortfalls = [item["forecasted_demand"] - item["quantity_on_hand"] for item in items]
        assert shortfalls == sorted(shortfalls, reverse=True)

    def test_item_quantity_restocks_to_forecast(self, client):
        """Test that each line orders exactly the shortfall and prices it correctly."""
        for item in get_full_recommendation(client)["items"]:
            assert item["quantity"] == item["forecasted_demand"] - item["quantity_on_hand"]
            assert abs(item["line_cost"] - item["quantity"] * item["unit_cost"]) < 0.01

    def test_negative_budget_rejected(self, client):
        """Test that a negative budget fails validation."""
        response = client.get("/api/restocking/recommendations?budget=-1")
        assert response.status_code == 422
        assert "detail" in response.json()

    @pytest.mark.parametrize("budget", ["nan", "inf", "-inf"])
    def test_non_finite_budget_rejected(self, client, budget):
        """Test that nan/inf budgets give a validation error instead of a server error."""
        response = client.get(f"/api/restocking/recommendations?budget={budget}")
        assert response.status_code == 422

    def test_exact_max_budget_includes_every_line(self, client):
        """Test that a budget exactly equal to max_budget is not short by float rounding."""
        max_budget = client.get("/api/restocking/recommendations?budget=0").json()["max_budget"]
        data = client.get(f"/api/restocking/recommendations?budget={max_budget}").json()
        shortfall_count = len([
            f for f in client.get("/api/demand").json()
            if f["forecasted_demand"] > f["quantity_on_hand"]
        ])
        assert len(data["items"]) == shortfall_count

    def test_oversized_line_is_skipped_not_fatal(self, client):
        """Test that a line too big for the budget is skipped while cheaper lines still fit."""
        full = get_full_recommendation(client)["items"]
        top = full[0]
        budget = top["line_cost"] - 1  # the most urgent line cannot fit

        data = client.get(f"/api/restocking/recommendations?budget={budget}").json()
        skus = [item["sku"] for item in data["items"]]
        assert top["sku"] not in skus
        assert len(skus) > 0
        assert data["total_cost"] <= budget

    def test_invalid_budget_type(self, client):
        """Test that a non-numeric budget fails validation."""
        response = client.get("/api/restocking/recommendations?budget=abc")
        assert response.status_code == 422

    def test_create_order(self, client):
        """Test submitting an order returns the stored order with a lead time."""
        recommended = get_full_recommendation(client)["items"][:2]
        payload = {"items": [{"sku": i["sku"], "quantity": i["quantity"]} for i in recommended]}

        response = client.post("/api/restocking/orders", json=payload)
        assert response.status_code == 201

        order = response.json()
        assert order["order_number"] == "RST-0001"
        assert order["status"] == "Submitted"
        assert len(order["items"]) == 2
        assert abs(order["total_value"] - sum(i["line_cost"] for i in recommended)) < 0.01

    def test_order_lead_time_is_longest_line(self, client):
        """Test that the order lead time is the maximum across its lines."""
        items = get_full_recommendation(client)["items"]
        payload = {"items": [{"sku": i["sku"], "quantity": i["quantity"]} for i in items]}

        order = client.post("/api/restocking/orders", json=payload).json()
        assert order["lead_time_days"] == max(i["lead_time_days"] for i in items)
        assert order["expected_delivery"] > order["submitted_date"]

    def test_order_prices_come_from_server(self, client):
        """Test that the server prices lines itself and ignores client-supplied costs."""
        item = get_full_recommendation(client)["items"][0]
        payload = {"items": [{"sku": item["sku"], "quantity": item["quantity"], "unit_cost": 0.01}]}

        order = client.post("/api/restocking/orders", json=payload).json()
        assert abs(order["total_value"] - item["line_cost"]) < 0.01

    def test_create_order_empty_items(self, client):
        """Test that an order with no items is rejected."""
        response = client.post("/api/restocking/orders", json={"items": []})
        assert response.status_code == 400
        assert "detail" in response.json()

    def test_create_order_unknown_sku(self, client):
        """Test that an unknown SKU is rejected."""
        response = client.post(
            "/api/restocking/orders",
            json={"items": [{"sku": "NOPE-000", "quantity": 5}]},
        )
        assert response.status_code == 400
        assert "unknown sku" in response.json()["detail"].lower()

    def test_create_order_non_positive_quantity(self, client):
        """Test that zero or negative quantities are rejected."""
        sku = get_full_recommendation(client)["items"][0]["sku"]
        for quantity in (0, -3):
            response = client.post(
                "/api/restocking/orders",
                json={"items": [{"sku": sku, "quantity": quantity}]},
            )
            assert response.status_code == 400

    def test_create_order_missing_body(self, client):
        """Test that a malformed body fails validation."""
        response = client.post("/api/restocking/orders", json={})
        assert response.status_code == 422

    def test_get_orders_empty_initially(self, client):
        """Test that no orders exist before one is submitted."""
        response = client.get("/api/restocking/orders")
        assert response.status_code == 200
        assert response.json() == []

    def test_get_orders_lists_submitted_newest_first(self, client):
        """Test that submitted orders are listed, newest first."""
        sku = get_full_recommendation(client)["items"][0]["sku"]
        for quantity in (1, 2):
            client.post("/api/restocking/orders", json={"items": [{"sku": sku, "quantity": quantity}]})

        orders = client.get("/api/restocking/orders").json()
        assert [o["order_number"] for o in orders] == ["RST-0002", "RST-0001"]

    def test_demand_endpoint_includes_restocking_fields(self, client):
        """Test that the demand forecast still serves and now carries cost data."""
        response = client.get("/api/demand")
        assert response.status_code == 200
        for forecast in response.json():
            assert isinstance(forecast["unit_cost"], (int, float))
            assert isinstance(forecast["quantity_on_hand"], int)
            assert forecast["category"]


def order_lines(client, items):
    """Submit an order for (sku, quantity) pairs and return the response."""
    return client.post(
        "/api/restocking/orders",
        json={"items": [{"sku": sku, "quantity": qty} for sku, qty in items]},
    )


def recommendations(client, budget=None):
    """Fetch recommendations; defaults to the current max_budget so every line fits."""
    if budget is None:
        budget = client.get("/api/restocking/recommendations?budget=0").json()["max_budget"]
    return client.get(f"/api/restocking/recommendations?budget={budget}").json()


class TestRestockingOnOrder:
    """Submitted orders count as incoming stock when computing shortfall."""

    def test_quantity_on_order_zero_without_orders(self, client):
        """Test that every line reports an int quantity_on_order of 0 before any order."""
        for item in recommendations(client)["items"]:
            assert isinstance(item["quantity_on_order"], int)
            assert item["quantity_on_order"] == 0

    def test_full_plan_order_empties_recommendations(self, client):
        """Test that ordering the whole plan leaves nothing to recommend and max_budget 0."""
        plan = recommendations(client)["items"]
        assert order_lines(client, [(i["sku"], i["quantity"]) for i in plan]).status_code == 201

        after = recommendations(client)
        assert after["items"] == []
        assert after["max_budget"] == 0
        assert after["total_cost"] == 0

    def test_partial_order_reduces_only_that_sku(self, client):
        """Test that a partial order shrinks only the ordered SKU and keeps others unchanged."""
        before = {i["sku"]: i for i in recommendations(client)["items"]}
        target = next(i for i in before.values() if i["quantity"] > 2)
        ordered = target["quantity"] // 2
        order_lines(client, [(target["sku"], ordered)])

        after = {i["sku"]: i for i in recommendations(client)["items"]}
        assert set(after) == set(before)
        line = after[target["sku"]]
        assert line["quantity"] == target["quantity"] - ordered
        assert line["quantity_on_order"] == ordered
        assert line["quantity_on_hand"] == target["quantity_on_hand"]
        assert abs(line["line_cost"] - line["quantity"] * line["unit_cost"]) < 0.01
        for sku, item in after.items():
            if sku != target["sku"]:
                assert item == before[sku]

    def test_max_budget_drops_after_ordering(self, client):
        """Test that max_budget shrinks by exactly the cost of the units ordered."""
        before = recommendations(client)
        item = before["items"][0]
        ordered = item["quantity"] // 2 or 1
        order_lines(client, [(item["sku"], ordered)])

        after = recommendations(client)
        assert after["max_budget"] < before["max_budget"]
        expected_drop = ordered * item["unit_cost"]
        assert abs((before["max_budget"] - after["max_budget"]) - expected_drop) < 0.01

    def test_orders_for_same_sku_accumulate(self, client):
        """Test that two orders for one SKU add up toward on-order stock."""
        item = recommendations(client)["items"][0]
        assert item["quantity"] >= 3
        order_lines(client, [(item["sku"], 1)])
        order_lines(client, [(item["sku"], 2)])

        line = next(i for i in recommendations(client)["items"] if i["sku"] == item["sku"])
        assert line["quantity_on_order"] == 3
        assert line["quantity"] == item["quantity"] - 3

    def test_repeated_full_order_is_no_longer_recommended(self, client):
        """Test that re-ordering the same plan finds nothing left to recommend."""
        top = recommendations(client)["items"][0]
        order_lines(client, [(top["sku"], top["quantity"])])
        skus = [i["sku"] for i in recommendations(client)["items"]]
        assert top["sku"] not in skus

    def test_over_ordering_is_allowed_and_clamps_to_zero(self, client):
        """Test that ordering above the shortfall is accepted and never yields a negative line."""
        top = recommendations(client)["items"][0]
        response = order_lines(client, [(top["sku"], top["quantity"] * 3)])
        assert response.status_code == 201

        after = recommendations(client)
        assert top["sku"] not in [i["sku"] for i in after["items"]]
        assert all(i["quantity"] > 0 for i in after["items"])

    def test_zero_budget_still_works_with_orders(self, client):
        """Test that budget=0 returns no items but a reduced max_budget when orders exist."""
        before = recommendations(client)
        item = before["items"][0]
        order_lines(client, [(item["sku"], item["quantity"])])

        data = client.get("/api/restocking/recommendations?budget=0").json()
        assert data["items"] == []
        assert data["total_cost"] == 0
        assert 0 < data["max_budget"] < before["max_budget"]

    def test_order_ordering_follows_remaining_shortfall(self, client):
        """Test that lines stay sorted by remaining (net) shortfall, largest first."""
        top = recommendations(client)["items"][0]
        order_lines(client, [(top["sku"], top["quantity"] - 1)])
        quantities = [i["quantity"] for i in recommendations(client)["items"]]
        assert quantities == sorted(quantities, reverse=True)

    def test_order_response_and_demand_data_unchanged(self, client):
        """Test that order lines keep their fields and /api/demand is not mutated."""
        demand_before = client.get("/api/demand").json()
        item = recommendations(client)["items"][0]
        order = order_lines(client, [(item["sku"], item["quantity"])]).json()
        assert "quantity_on_order" not in order["items"][0]
        assert client.get("/api/restocking/orders").json()[0]["items"] == order["items"]
        assert client.get("/api/demand").json() == demand_before
