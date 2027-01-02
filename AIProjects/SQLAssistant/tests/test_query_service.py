import json
from types import SimpleNamespace

import pytest

from app import config
from app.database import initialize_database
from app.query_service import (
    AIConfigurationError,
    _create_client,
    execute_approved_query,
    generate_query,
)
from app.sql_security import QueryRejected


class FakeClient:
    def __init__(self, sql):
        self.sql = sql
        self.arguments = None
        self.chat = SimpleNamespace(
            completions=SimpleNamespace(create=self.create_completion)
        )

    def create_completion(self, **arguments):
        self.arguments = arguments
        tool_call = SimpleNamespace(
            function=SimpleNamespace(
                name="submit_sql",
                arguments=json.dumps(
                    {
                        "sql": self.sql,
                        "explanation": "Lists customer names.",
                    }
                ),
            )
        )
        message = SimpleNamespace(tool_calls=[tool_call])
        return SimpleNamespace(
            choices=[SimpleNamespace(message=message)]
        )


def test_generate_query_uses_tool_output_and_validates(tmp_path, monkeypatch):
    db_path = tmp_path / "sales.db"
    initialize_database(db_path)
    monkeypatch.setattr("app.database.DATABASE_PATH", db_path)
    fake_client = FakeClient("SELECT name FROM customers")

    result = generate_query(
        "List customer names",
        client=fake_client,
    )

    assert result["sql"].startswith("SELECT")
    assert result["sql"].endswith("LIMIT 500")
    assert result["explanation"] == "Lists customer names."
    assert fake_client.arguments["model"] == config.GROQ_MODEL


def test_client_uses_groq_configuration(monkeypatch):
    client_marker = object()
    client_options = {}

    def create_client(**kwargs):
        client_options.update(kwargs)
        return client_marker

    monkeypatch.setattr(config, "GROQ_API_KEY", "test-key")
    monkeypatch.setattr(config, "GROQ_API_BASE_URL", "https://api.groq.com/openai/v1")
    monkeypatch.setattr("app.query_service.OpenAI", create_client)

    assert _create_client() is client_marker
    assert client_options == {
        "base_url": "https://api.groq.com/openai/v1",
        "api_key": "test-key",
        "timeout": 60.0,
        "max_retries": 2,
    }


def test_client_requires_groq_configuration(monkeypatch):
    monkeypatch.setattr(config, "GROQ_API_KEY", None)

    with pytest.raises(AIConfigurationError, match="GROQ_API_KEY"):
        _create_client()


def test_generated_destructive_query_is_rejected(tmp_path, monkeypatch):
    db_path = tmp_path / "sales.db"
    initialize_database(db_path)
    monkeypatch.setattr("app.database.DATABASE_PATH", db_path)

    with pytest.raises(QueryRejected):
        generate_query("Delete customers", client=FakeClient("DELETE FROM customers"))


def test_generated_sql_must_be_valid_for_sqlite_schema(tmp_path, monkeypatch):
    db_path = tmp_path / "sales.db"
    initialize_database(db_path)
    monkeypatch.setattr("app.database.DATABASE_PATH", db_path)

    with pytest.raises(QueryRejected, match="SQLite rejected"):
        generate_query("List customers", client=FakeClient("SELECT FROM customers"))


def test_execution_requires_approval_and_revalidates_sql(tmp_path, monkeypatch):
    db_path = tmp_path / "sales.db"
    initialize_database(db_path)
    monkeypatch.setattr("app.database.DATABASE_PATH", db_path)

    with pytest.raises(QueryRejected, match="approval"):
        execute_approved_query("SELECT name FROM customers", approved=False)
    with pytest.raises(QueryRejected):
        execute_approved_query("DROP TABLE customers", approved=True)

    result = execute_approved_query(
        "SELECT name FROM customers ORDER BY customer_id",
        approved=True,
    )
    assert len(result["rows"]) == 3
