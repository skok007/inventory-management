"""
Tests for reports API endpoints.
"""
import pytest


class TestReportsEndpoints:
    """Test suite for the quarterly and monthly report endpoints."""

    def test_get_quarterly_reports(self, client):
        """Test getting quarterly reports without filters."""
        response = client.get("/api/reports/quarterly")
        assert response.status_code == 200

        data = response.json()
        assert isinstance(data, list)
        assert len(data) > 0

        for q in data:
            for field in ["quarter", "total_orders", "total_revenue", "delivered_orders",
                          "avg_order_value", "fulfillment_rate"]:
                assert field in q

    def test_quarterly_sorted_and_consistent(self, client):
        """Test quarters are sorted and derived values are consistent."""
        data = client.get("/api/reports/quarterly").json()

        quarters = [q["quarter"] for q in data]
        assert quarters == sorted(quarters)

        for q in data:
            assert q["total_orders"] > 0
            assert abs(q["avg_order_value"] - q["total_revenue"] / q["total_orders"]) < 0.01
            assert 0 <= q["fulfillment_rate"] <= 100

    def test_quarterly_totals_match_orders(self, client):
        """Test quarterly order counts add up to the orders endpoint."""
        quarterly = client.get("/api/reports/quarterly").json()
        orders = client.get("/api/orders").json()

        assert sum(q["total_orders"] for q in quarterly) == len(orders)

    def test_quarterly_by_month_filter(self, client):
        """Test filtering quarterly reports by quarter."""
        data = client.get("/api/reports/quarterly?month=Q1-2025").json()

        assert len(data) == 1
        assert data[0]["quarter"] == "Q1-2025"

    def test_quarterly_by_status_filter(self, client):
        """Test the status filter leaves only delivered orders (100% fulfillment)."""
        data = client.get("/api/reports/quarterly?status=Delivered").json()

        assert len(data) > 0
        for q in data:
            assert q["fulfillment_rate"] == 100

    def test_quarterly_matches_filtered_orders(self, client):
        """Test warehouse + category filters agree with the orders endpoint."""
        query = "warehouse=Tokyo&category=Sensors"
        quarterly = client.get(f"/api/reports/quarterly?{query}").json()
        orders = client.get(f"/api/orders?{query}").json()

        assert sum(q["total_orders"] for q in quarterly) == len(orders)

    def test_quarterly_no_matches_returns_empty(self, client):
        """Test filters with no matching orders yield an empty list."""
        response = client.get("/api/reports/quarterly?warehouse=Nowhere")
        assert response.status_code == 200
        assert response.json() == []

    def test_get_monthly_trends(self, client):
        """Test getting monthly trends without filters."""
        response = client.get("/api/reports/monthly-trends")
        assert response.status_code == 200

        data = response.json()
        assert isinstance(data, list)
        assert len(data) > 0

        for m in data:
            for field in ["month", "order_count", "revenue", "delivered_count"]:
                assert field in m
            assert len(m["month"]) == 7

        months = [m["month"] for m in data]
        assert months == sorted(months)

    def test_monthly_trends_by_month_filter(self, client):
        """Test filtering monthly trends by a single month."""
        data = client.get("/api/reports/monthly-trends?month=2025-03").json()

        assert len(data) == 1
        assert data[0]["month"] == "2025-03"

    def test_monthly_trends_by_quarter_filter(self, client):
        """Test filtering monthly trends by quarter keeps only that quarter's months."""
        data = client.get("/api/reports/monthly-trends?month=Q2-2025").json()

        assert len(data) > 0
        for m in data:
            assert m["month"] in ["2025-04", "2025-05", "2025-06"]

    def test_monthly_trends_match_filtered_orders(self, client):
        """Test monthly revenue totals agree with the orders endpoint under filters."""
        query = "warehouse=London&status=Delivered"
        trends = client.get(f"/api/reports/monthly-trends?{query}").json()
        orders = client.get(f"/api/orders?{query}").json()

        assert sum(m["order_count"] for m in trends) == len(orders)
        assert abs(sum(m["revenue"] for m in trends) - sum(o["total_value"] for o in orders)) < 0.01

    def test_reports_ignore_all_filter_values(self, client):
        """Test 'all' behaves like no filter on both endpoints."""
        for path in ["/api/reports/quarterly", "/api/reports/monthly-trends"]:
            plain = client.get(path).json()
            with_all = client.get(
                f"{path}?warehouse=all&category=all&status=all&month=all"
            ).json()
            assert plain == with_all
