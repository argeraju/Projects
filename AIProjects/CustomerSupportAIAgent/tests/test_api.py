from fastapi.testclient import TestClient

from app import api


def test_ticket_creation_requires_explicit_confirmation(tmp_path, monkeypatch):
    db_path = tmp_path / "api.db"
    monkeypatch.setattr("app.database.DATABASE_PATH", db_path)

    with TestClient(api.app) as client:
        response = client.post(
            "/tickets",
            json={
                "customer_id": "CUST-1001",
                "issue": "Cannot sign in",
                "confirm": False,
            },
        )
        assert response.status_code == 400
        assert "Explicit confirmation" in response.json()["detail"]

        confirmed = client.post(
            "/tickets",
            json={
                "customer_id": "CUST-1001",
                "issue": "Cannot sign in",
                "confirm": True,
            },
        )
        assert confirmed.status_code == 200
        assert confirmed.json()["status"] == "open"


def test_chat_can_confirm_pending_ticket(tmp_path, monkeypatch):
    db_path = tmp_path / "api.db"
    monkeypatch.setattr("app.database.DATABASE_PATH", db_path)

    with TestClient(api.app) as client:
        response = client.post(
            "/chat",
            json={
                "message": "yes",
                "pending_ticket": {
                    "customer_id": "CUST-1001",
                    "issue": "Headset is not working",
                },
            },
        )

        assert response.status_code == 200
        assert "was created" in response.json()["answer"]
