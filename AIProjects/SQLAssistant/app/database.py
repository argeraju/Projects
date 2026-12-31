import sqlite3
from pathlib import Path
from typing import Any
from urllib.parse import quote

from sqlalchemy import (
    Column,
    Float,
    ForeignKey,
    Integer,
    MetaData,
    String,
    Table,
    create_engine,
    event,
    inspect,
    text,
)
from sqlalchemy.engine import Engine
from sqlalchemy.engine.url import URL
from sqlalchemy.exc import SQLAlchemyError

from app.config import DATABASE_PATH

metadata = MetaData()
QUERYABLE_TABLES = frozenset({"customers", "products", "orders", "order_items"})
MAX_SQLITE_VM_STEPS = 1_000_000

customers = Table(
    "customers",
    metadata,
    Column("customer_id", Integer, primary_key=True),
    Column("name", String(120), nullable=False),
    Column("email", String(255), nullable=False, unique=True),
    Column("city", String(120), nullable=False),
)

products = Table(
    "products",
    metadata,
    Column("product_id", Integer, primary_key=True),
    Column("name", String(160), nullable=False),
    Column("category", String(120), nullable=False),
    Column("price", Float, nullable=False),
)

orders = Table(
    "orders",
    metadata,
    Column("order_id", Integer, primary_key=True),
    Column("customer_id", ForeignKey("customers.customer_id"), nullable=False),
    Column("order_date", String(10), nullable=False),
    Column("status", String(40), nullable=False),
)

order_items = Table(
    "order_items",
    metadata,
    Column("order_item_id", Integer, primary_key=True),
    Column("order_id", ForeignKey("orders.order_id"), nullable=False),
    Column("product_id", ForeignKey("products.product_id"), nullable=False),
    Column("quantity", Integer, nullable=False),
    Column("unit_price", Float, nullable=False),
)

_SAMPLE_ROWS: dict[str, list[dict[str, Any]]] = {
    "customers": [
        {"customer_id": 1, "name": "Alice Morgan", "email": "alice@example.com", "city": "Seattle"},
        {"customer_id": 2, "name": "David Chen", "email": "david@example.com", "city": "Austin"},
        {"customer_id": 3, "name": "Priya Patel", "email": "priya@example.com", "city": "Seattle"},
    ],
    "products": [
        {"product_id": 1, "name": "Wireless Headphones", "category": "Electronics", "price": 149.99},
        {"product_id": 2, "name": "Smart Watch", "category": "Electronics", "price": 199.00},
        {"product_id": 3, "name": "Coffee Maker", "category": "Home", "price": 79.50},
    ],
    "orders": [
        {"order_id": 1001, "customer_id": 1, "order_date": "2025-01-15", "status": "shipped"},
        {"order_id": 1002, "customer_id": 2, "order_date": "2025-02-02", "status": "delivered"},
        {"order_id": 1003, "customer_id": 3, "order_date": "2025-02-20", "status": "processing"},
    ],
    "order_items": [
        {"order_item_id": 1, "order_id": 1001, "product_id": 1, "quantity": 1, "unit_price": 149.99},
        {"order_item_id": 2, "order_id": 1001, "product_id": 3, "quantity": 2, "unit_price": 79.50},
        {"order_item_id": 3, "order_id": 1002, "product_id": 2, "quantity": 1, "unit_price": 199.00},
        {"order_item_id": 4, "order_id": 1003, "product_id": 1, "quantity": 1, "unit_price": 149.99},
    ],
}


def _writable_engine(db_path: str | Path | None = None) -> Engine:
    path = Path(db_path or DATABASE_PATH)
    path.parent.mkdir(parents=True, exist_ok=True)
    return create_engine(URL.create("sqlite", database=str(path)))


def initialize_database(db_path: str | Path | None = None) -> None:
    engine = _writable_engine(db_path)
    try:
        metadata.create_all(engine)
        with engine.begin() as connection:
            for table in (customers, products, orders, order_items):
                connection.execute(
                    table.insert().prefix_with("OR IGNORE"),
                    _SAMPLE_ROWS[table.name],
                )
    finally:
        engine.dispose()


def _read_only_engine(db_path: str | Path | None = None) -> Engine:
    path = Path(db_path or DATABASE_PATH).resolve()
    uri = f"file:{quote(path.as_posix(), safe='/:')}?mode=ro"
    engine = create_engine(
        "sqlite+pysqlite://",
        creator=lambda: sqlite3.connect(uri, uri=True, timeout=5),
    )

    @event.listens_for(engine, "connect")
    def enable_read_only(dbapi_connection: sqlite3.Connection, _: Any) -> None:
        dbapi_connection.execute("PRAGMA query_only = ON")
        remaining_steps = [MAX_SQLITE_VM_STEPS]

        def stop_expensive_query() -> int:
            remaining_steps[0] -= 1000
            return int(remaining_steps[0] <= 0)

        dbapi_connection.set_progress_handler(stop_expensive_query, 1000)

    return engine


def read_schema(db_path: str | Path | None = None) -> list[dict[str, Any]]:
    engine = _read_only_engine(db_path)
    try:
        inspector = inspect(engine)
        schema = []
        for table_name in inspector.get_table_names():
            primary_key_columns = set(
                inspector.get_pk_constraint(table_name).get("constrained_columns") or []
            )
            columns = [
                {
                    "name": column["name"],
                    "type": str(column["type"]),
                    "nullable": column["nullable"],
                    "primary_key": column["name"] in primary_key_columns,
                }
                for column in inspector.get_columns(table_name)
            ]
            foreign_keys = [
                {
                    "columns": key["constrained_columns"],
                    "references_table": key["referred_table"],
                    "references_columns": key["referred_columns"],
                }
                for key in inspector.get_foreign_keys(table_name)
            ]
            schema.append(
                {
                    "name": table_name,
                    "columns": columns,
                    "foreign_keys": foreign_keys,
                }
            )
        return schema
    finally:
        engine.dispose()


def execute_read_only(
    sql: str,
    db_path: str | Path | None = None,
    max_rows: int = 500,
) -> dict[str, Any]:
    engine = _read_only_engine(db_path)
    try:
        with engine.connect() as connection:
            result = connection.execute(text(sql))
            rows = [dict(row) for row in result.mappings().fetchmany(max_rows)]
            return {"columns": list(result.keys()), "rows": rows}
    finally:
        engine.dispose()


def validate_read_only_query(
    sql: str,
    db_path: str | Path | None = None,
) -> None:
    engine = _read_only_engine(db_path)
    try:
        with engine.connect() as connection:
            connection.exec_driver_sql(f"EXPLAIN QUERY PLAN {sql}").all()
    except SQLAlchemyError:
        raise
    finally:
        engine.dispose()
