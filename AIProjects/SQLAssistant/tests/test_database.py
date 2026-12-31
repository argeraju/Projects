import pytest
from sqlalchemy.exc import OperationalError

from app.database import execute_read_only, initialize_database, read_schema


def test_initializes_sales_schema_and_seed_data(tmp_path):
    db_path = tmp_path / "sales.db"
    initialize_database(db_path)

    schema = read_schema(db_path)
    assert {table["name"] for table in schema} == {
        "customers",
        "products",
        "orders",
        "order_items",
    }
    assert any(
        key["references_table"] == "customers"
        for table in schema
        for key in table["foreign_keys"]
    )
    results = execute_read_only(
        "SELECT name FROM customers ORDER BY customer_id LIMIT 10",
        db_path,
    )
    assert [row["name"] for row in results["rows"]] == [
        "Alice Morgan",
        "David Chen",
        "Priya Patel",
    ]


def test_read_only_connection_cannot_mutate_database(tmp_path):
    db_path = tmp_path / "sales.db"
    initialize_database(db_path)

    with pytest.raises(OperationalError):
        execute_read_only("DELETE FROM customers", db_path)
