import pytest

from app.sql_security import MAX_RESULT_ROWS, QueryRejected, validate_select

TABLES = {"customers", "products", "orders", "order_items"}


@pytest.mark.parametrize(
    "sql",
    [
        "DELETE FROM customers",
        "SELECT * FROM customers; DROP TABLE customers",
        "PRAGMA table_info(customers)",
        "SELECT * FROM sqlite_master",
        "SELECT * FROM customers JOIN secret_data ON 1 = 1",
        "SELECT * FROM readfile('/tmp/secret')",
        "SELECT load_extension('extension')",
    ],
)
def test_rejects_non_select_multiple_or_unauthorized_queries(sql):
    with pytest.raises(QueryRejected):
        validate_select(sql, TABLES)


def test_allows_select_and_adds_visible_row_cap():
    sql = validate_select(
        "SELECT c.name, COUNT(o.order_id) AS order_count "
        "FROM customers c LEFT JOIN orders o ON c.customer_id = o.customer_id "
        "GROUP BY c.name",
        TABLES,
    )

    assert sql.endswith(f"LIMIT {MAX_RESULT_ROWS}")
    assert "SELECT" in sql


def test_clamps_large_limit_but_keeps_smaller_limit():
    clamped = validate_select("SELECT * FROM products LIMIT 10000", TABLES)
    non_integer = validate_select("SELECT * FROM products LIMIT 3.5", TABLES)
    kept = validate_select("SELECT * FROM products LIMIT 3", TABLES)

    assert clamped.endswith(f"LIMIT {MAX_RESULT_ROWS}")
    assert non_integer.endswith(f"LIMIT {MAX_RESULT_ROWS}")
    assert kept.endswith("LIMIT 3")


def test_allows_non_recursive_cte_with_allowed_table():
    sql = validate_select(
        "WITH customer_names AS "
        "(SELECT name FROM customers) SELECT name FROM customer_names",
        TABLES,
    )

    assert "customer_names" in sql
    assert sql.endswith(f"LIMIT {MAX_RESULT_ROWS}")


def test_rejects_multi_statement_and_malformed_sql():
    with pytest.raises(QueryRejected):
        validate_select("SELECT * FROM products; SELECT * FROM customers", TABLES)
    with pytest.raises(QueryRejected):
        validate_select("SELEC * FROM products", TABLES)
