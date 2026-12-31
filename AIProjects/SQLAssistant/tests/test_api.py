from fastapi.testclient import TestClient

from app import api


def test_execution_requires_approval_and_selects_only(tmp_path, monkeypatch):
    db_path = tmp_path / "api-sales.db"
    monkeypatch.setattr("app.database.DATABASE_PATH", db_path)

    with TestClient(api.app) as client:
        schema = client.get("/schema")
        assert schema.status_code == 200
        assert len(schema.json()["tables"]) == 4

        rejected = client.post(
            "/query/execute",
            json={"sql": "SELECT name FROM customers", "approved": False},
        )
        assert rejected.status_code == 400
        non_boolean_approval = client.post(
            "/query/execute",
            json={"sql": "SELECT name FROM customers", "approved": "true"},
        )
        assert non_boolean_approval.status_code == 422

        destructive = client.post(
            "/query/execute",
            json={"sql": "DROP TABLE customers", "approved": True},
        )
        assert destructive.status_code == 400
        malformed = client.post(
            "/query/execute",
            json={"sql": "SELECT FROM customers", "approved": True},
        )
        assert malformed.status_code == 400

        result = client.post(
            "/query/execute",
            json={
                "sql": "SELECT name FROM customers ORDER BY customer_id",
                "approved": True,
            },
        )
        assert result.status_code == 200
        assert len(result.json()["rows"]) == 3
