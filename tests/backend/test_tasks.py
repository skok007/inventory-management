"""
Tests for tasks API endpoints.
"""
import pytest

from mock_data import tasks


@pytest.fixture(autouse=True)
def reset_tasks():
    """Tasks live in module-level state shared across tests, so clear it around each test."""
    tasks.clear()
    yield
    tasks.clear()


def make_task(client, **overrides):
    """Create a task through the API and return the response."""
    payload = {"title": "Review Q4 stock levels", "priority": "high", "dueDate": "2026-12-20"}
    payload.update(overrides)
    return client.post("/api/tasks", json=payload)


class TestTasksEndpoints:
    """Test suite for task endpoints."""

    def test_get_tasks_empty_initially(self, client):
        """Test that no server-side tasks exist before one is created."""
        response = client.get("/api/tasks")
        assert response.status_code == 200
        assert response.json() == []

    def test_create_task(self, client):
        """Test creating a task returns it as pending with a server id."""
        response = make_task(client)
        assert response.status_code == 201

        task = response.json()
        assert task["title"] == "Review Q4 stock levels"
        assert task["priority"] == "high"
        assert task["dueDate"] == "2026-12-20"
        assert task["status"] == "pending"
        assert isinstance(task["id"], int)

    def test_task_ids_start_above_demo_task_ids(self, client):
        """Test that server ids stay clear of the client's built-in demo task ids."""
        assert make_task(client).json()["id"] >= 1000

    def test_task_title_is_trimmed(self, client):
        """Test that surrounding whitespace is removed from the title."""
        assert make_task(client, title="  Call supplier  ").json()["title"] == "Call supplier"

    def test_priority_defaults_to_medium(self, client):
        """Test that omitting priority falls back to medium."""
        response = client.post("/api/tasks", json={"title": "No priority", "dueDate": "2026-12-20"})
        assert response.status_code == 201
        assert response.json()["priority"] == "medium"

    def test_get_tasks_newest_first(self, client):
        """Test that tasks are listed newest first."""
        make_task(client, title="first")
        make_task(client, title="second")

        titles = [t["title"] for t in client.get("/api/tasks").json()]
        assert titles == ["second", "first"]

    def test_task_ids_unique_after_delete(self, client):
        """Test that a deleted task's id is not reused by the next task."""
        first = make_task(client, title="first").json()
        second = make_task(client, title="second").json()
        client.delete(f"/api/tasks/{second['id']}")

        third = make_task(client, title="third").json()
        assert third["id"] != first["id"]
        assert third["id"] != second["id"]

    @pytest.mark.parametrize("payload", [
        {"title": "", "priority": "high", "dueDate": "2026-12-20"},
        {"title": "   ", "priority": "high", "dueDate": "2026-12-20"},
    ])
    def test_create_task_blank_title_rejected(self, client, payload):
        """Test that empty and whitespace-only titles are rejected."""
        response = client.post("/api/tasks", json=payload)
        assert response.status_code in (400, 422)
        assert client.get("/api/tasks").json() == []

    def test_create_task_invalid_priority(self, client):
        """Test that an unknown priority fails validation."""
        response = make_task(client, priority="urgent")
        assert response.status_code == 422

    def test_create_task_missing_due_date(self, client):
        """Test that a missing due date fails validation."""
        response = client.post("/api/tasks", json={"title": "No date", "priority": "low"})
        assert response.status_code == 422

    def test_toggle_task(self, client):
        """Test toggling flips a task between pending and completed."""
        task_id = make_task(client).json()["id"]

        completed = client.patch(f"/api/tasks/{task_id}")
        assert completed.status_code == 200
        assert completed.json()["status"] == "completed"

        pending = client.patch(f"/api/tasks/{task_id}")
        assert pending.json()["status"] == "pending"

    def test_toggle_persists(self, client):
        """Test that a toggled status is visible in the task list."""
        task_id = make_task(client).json()["id"]
        client.patch(f"/api/tasks/{task_id}")

        listed = client.get("/api/tasks").json()
        assert listed[0]["status"] == "completed"

    def test_delete_task(self, client):
        """Test deleting removes the task and returns it."""
        task_id = make_task(client).json()["id"]

        response = client.delete(f"/api/tasks/{task_id}")
        assert response.status_code == 200
        assert response.json()["id"] == task_id
        assert client.get("/api/tasks").json() == []

    def test_toggle_nonexistent_task(self, client):
        """Test toggling a task that doesn't exist."""
        response = client.patch("/api/tasks/99999")
        assert response.status_code == 404
        assert "not found" in response.json()["detail"].lower()

    def test_delete_nonexistent_task(self, client):
        """Test deleting a task that doesn't exist."""
        response = client.delete("/api/tasks/99999")
        assert response.status_code == 404
        assert "not found" in response.json()["detail"].lower()

    def test_task_id_must_be_integer(self, client):
        """Test that a non-numeric task id fails validation."""
        assert client.patch("/api/tasks/abc").status_code == 422
