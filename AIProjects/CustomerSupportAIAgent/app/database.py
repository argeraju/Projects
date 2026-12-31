from contextlib import contextmanager
import sqlite3
from pathlib import Path
from typing import Iterator

from app.config import DATABASE_PATH


def connect(db_path: str | Path | None = None) -> sqlite3.Connection:
    path = str(db_path or DATABASE_PATH)
    if path != ":memory:":
        Path(path).parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(path)
    connection.row_factory = sqlite3.Row
    connection.execute("PRAGMA foreign_keys = ON")
    return connection


@contextmanager
def database_connection(
    db_path: str | Path | None = None,
) -> Iterator[sqlite3.Connection]:
    connection = connect(db_path)
    try:
        yield connection
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


def initialize_database(db_path: str | Path | None = None) -> None:
    with database_connection(db_path) as connection:
        connection.executescript(
            """
            CREATE TABLE IF NOT EXISTS customers (
                customer_id TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                email TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS products (
                product_id INTEGER PRIMARY KEY,
                name TEXT NOT NULL,
                description TEXT NOT NULL,
                price REAL NOT NULL
            );
            CREATE TABLE IF NOT EXISTS tickets (
                ticket_id TEXT PRIMARY KEY,
                customer_id TEXT NOT NULL REFERENCES customers(customer_id),
                issue TEXT NOT NULL,
                status TEXT NOT NULL,
                created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
            );
            """
        )
        connection.executemany(
            """
            INSERT OR IGNORE INTO customers (customer_id, name, email)
            VALUES (?, ?, ?)
            """,
            [
                ("CUST-1001", "Alice Morgan", "alice@example.com"),
                ("CUST-1002", "David Chen", "david@example.com"),
                ("CUST-1003", "Priya Patel", "priya@example.com"),
            ],
        )
        connection.executemany(
            """
            INSERT OR IGNORE INTO products (product_id, name, description, price)
            VALUES (?, ?, ?, ?)
            """,
            [
                (1, "Wireless Headphones", "Noise-cancelling over-ear headphones", 149.99),
                (2, "Smart Watch", "Water-resistant fitness and notification watch", 199.00),
                (3, "USB-C Hub", "Six-port USB-C hub with HDMI and card reader", 49.50),
            ],
        )
        connection.executemany(
            """
            INSERT OR IGNORE INTO tickets
                (ticket_id, customer_id, issue, status)
            VALUES (?, ?, ?, ?)
            """,
            [
                ("TKT-2001", "CUST-1001", "Headphones will not pair", "open"),
                ("TKT-2002", "CUST-1002", "Request for warranty information", "resolved"),
            ],
        )
