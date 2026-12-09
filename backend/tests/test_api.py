from fastapi.testclient import TestClient

from app.ai.classify import ClassifyResult
from app.api.deps import get_classifier
from app.main import app
from app.models import DEFAULT_CATEGORIES, Category

LEAK = {"title": "Leaking faucet in Room 301", "description": "The kitchen faucet drips all day."}
SPARKS = {
    "title": "Panel sparking",
    "description": "The main electrical panel is sparking.",
    "priority": "High",
}


def create(client: TestClient, body: dict) -> dict:
    response = client.post("/api/tickets", json=body)
    assert response.status_code == 201, response.text
    return response.json()


class TestCreateTicket:
    def test_returns_201_with_ai_fields_and_defaults(self, client, classify_calls):
        data = create(client, LEAK)
        assert data["id"] > 0
        assert data["title"] == LEAK["title"]
        assert data["priority"] == "Low"
        assert data["status"] == "Pending"
        assert data["category"] == "Plumbing"
        assert data["ai_summary"] == "Kitchen faucet is leaking"
        assert data["created_at"] and data["updated_at"]
        assert classify_calls == [(LEAK["description"], DEFAULT_CATEGORIES)]

    def test_keeps_user_priority(self, client):
        assert create(client, SPARKS)["priority"] == "High"

    def test_strips_whitespace(self, client):
        data = create(client, {"title": "  Door  ", "description": "  Hinge broken  "})
        assert data["title"] == "Door"
        assert data["description"] == "Hinge broken"

    def test_missing_fields_is_422(self, client, classify_calls):
        assert client.post("/api/tickets", json={}).status_code == 422
        assert classify_calls == []

    def test_blank_title_is_422(self, client):
        response = client.post("/api/tickets", json={"title": "   ", "description": "x"})
        assert response.status_code == 422

    def test_too_long_fields_are_422(self, client):
        long_title = {"title": "t" * 256, "description": "x"}
        long_description = {"title": "t", "description": "d" * 2001}
        assert client.post("/api/tickets", json=long_title).status_code == 422
        assert client.post("/api/tickets", json=long_description).status_code == 422

    def test_unknown_priority_is_422(self, client):
        response = client.post("/api/tickets", json={**LEAK, "priority": "Urgent"})
        assert response.status_code == 422


class TestListTickets:
    def test_empty(self, client):
        data = client.get("/api/tickets").json()
        assert data == {"items": [], "total": 0, "page": 1, "pages": 1}

    def test_newest_first(self, client):
        create(client, LEAK)
        create(client, SPARKS)
        titles = [t["title"] for t in client.get("/api/tickets").json()["items"]]
        assert titles == [SPARKS["title"], LEAK["title"]]

    def test_pagination(self, client):
        for i in range(3):
            create(client, {"title": f"Ticket {i}", "description": "d"})
        first = client.get("/api/tickets", params={"skip": 0, "limit": 2}).json()
        second = client.get("/api/tickets", params={"skip": 2, "limit": 2}).json()
        assert (first["total"], first["page"], first["pages"], len(first["items"])) == (3, 1, 2, 2)
        assert (second["page"], len(second["items"])) == (2, 1)

    def test_limit_bounds(self, client):
        assert client.get("/api/tickets", params={"limit": 0}).status_code == 422
        assert client.get("/api/tickets", params={"limit": 101}).status_code == 422
        assert client.get("/api/tickets", params={"skip": -1}).status_code == 422


class TestGetTicket:
    def test_found(self, client):
        created = create(client, LEAK)
        response = client.get(f"/api/tickets/{created['id']}")
        assert response.status_code == 200
        assert response.json() == created

    def test_not_found(self, client):
        assert client.get("/api/tickets/999").status_code == 404


class TestStats:
    def test_empty(self, client):
        assert client.get("/api/stats").json() == {
            "total_tickets": 0,
            "most_common_category": None,
            "high_priority_count": 0,
        }

    def test_counts(self, client):
        create(client, LEAK)
        create(client, SPARKS)
        create(client, SPARKS)
        assert client.get("/api/stats").json() == {
            "total_tickets": 3,
            "most_common_category": "Plumbing",
            "high_priority_count": 2,
        }


class TestCategories:
    def test_lists_seeded_categories(self, client):
        names = [c["name"] for c in client.get("/api/categories").json()]
        assert names == DEFAULT_CATEGORIES

    def test_new_category_reaches_classifier_without_code_change(self, client, classify_calls, db):
        db.add(Category(name="Elevators"))
        db.commit()
        app.dependency_overrides[get_classifier] = lambda: lambda d, cats: (
            classify_calls.append((d, list(cats))) or ClassifyResult("Elevators", "Lift stuck")
        )
        data = create(client, {"title": "Lift stuck", "description": "Elevator stuck on floor 3"})
        assert classify_calls[-1][1] == [*DEFAULT_CATEGORIES, "Elevators"]
        assert data["category"] == "Elevators"

    def test_unknown_category_from_classifier_is_stored_as_none(self, client):
        app.dependency_overrides[get_classifier] = lambda: lambda d, cats: ClassifyResult("Roofing", "x")
        assert create(client, LEAK)["category"] is None


def test_health(client):
    assert client.get("/api/health").json() == {"status": "ok"}


def test_database_down_is_503_with_cors(client):
    from sqlalchemy.exc import OperationalError

    from app.db import get_db
    from app.main import app

    def broken_db():
        raise OperationalError("SELECT 1", {}, Exception("connection refused"))

    app.dependency_overrides[get_db] = broken_db
    response = client.get("/api/tickets", headers={"Origin": "http://localhost:3000"})
    assert response.status_code == 503
    assert response.json()["detail"].startswith("Database unavailable")
    assert response.headers["access-control-allow-origin"] == "http://localhost:3000"
