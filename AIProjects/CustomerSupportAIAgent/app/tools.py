import sqlite3
import uuid
from pathlib import Path
from typing import Any

from mcp.server.fastmcp import FastMCP

from app.database import database_connection

mcp = FastMCP("customer-support")


def get_customer_details(
    customer_id: str,
    db_path: str | Path | None = None,
) -> dict[str, Any]:
    with database_connection(db_path) as connection:
        customer = connection.execute(
            """
            SELECT customer_id, name, email
            FROM customers
            WHERE customer_id = ?
            """,
            (customer_id,),
        ).fetchone()
    if customer is None:
        raise ValueError(f"Customer '{customer_id}' was not found.")
    return dict(customer)


def search_products(
    query: str,
    db_path: str | Path | None = None,
) -> list[dict[str, Any]]:
    if not query.strip():
        raise ValueError("Product search query cannot be empty.")
    with database_connection(db_path) as connection:
        products = connection.execute(
            """
            SELECT product_id, name, description, price
            FROM products
            WHERE name LIKE ? COLLATE NOCASE
               OR description LIKE ? COLLATE NOCASE
            ORDER BY name
            LIMIT 10
            """,
            (f"%{query.strip()}%", f"%{query.strip()}%"),
        ).fetchall()
    return [dict(product) for product in products]


def create_support_ticket(
    customer_id: str,
    issue: str,
    db_path: str | Path | None = None,
) -> dict[str, Any]:
    if not issue.strip():
        raise ValueError("Ticket issue cannot be empty.")
    ticket_id = f"TKT-{uuid.uuid4().hex[:8].upper()}"
    with database_connection(db_path) as connection:
        customer = connection.execute(
            "SELECT customer_id FROM customers WHERE customer_id = ?",
            (customer_id,),
        ).fetchone()
        if customer is None:
            raise ValueError(f"Customer '{customer_id}' was not found.")
        connection.execute(
            """
            INSERT INTO tickets (ticket_id, customer_id, issue, status)
            VALUES (?, ?, ?, 'open')
            """,
            (ticket_id, customer_id, issue.strip()),
        )
        ticket = connection.execute(
            """
            SELECT ticket_id, customer_id, issue, status, created_at
            FROM tickets WHERE ticket_id = ?
            """,
            (ticket_id,),
        ).fetchone()
    return dict(ticket)


def get_ticket_status(
    ticket_id: str,
    db_path: str | Path | None = None,
) -> dict[str, Any]:
    with database_connection(db_path) as connection:
        ticket = connection.execute(
            """
            SELECT ticket_id, customer_id, issue, status, created_at
            FROM tickets
            WHERE ticket_id = ?
            """,
            (ticket_id,),
        ).fetchone()
    if ticket is None:
        raise ValueError(f"Ticket '{ticket_id}' was not found.")
    return dict(ticket)


def dispatch_tool(
    name: str,
    arguments: dict[str, Any],
    db_path: str | Path | None = None,
) -> Any:
    handlers = {
        "get_customer_details": get_customer_details,
        "search_products": search_products,
        "create_support_ticket": create_support_ticket,
        "get_ticket_status": get_ticket_status,
    }
    handler = handlers.get(name)
    if handler is None:
        raise ValueError(f"Unknown tool '{name}'.")
    return handler(**arguments, db_path=db_path)


@mcp.tool(name="get_customer_details")
def mcp_get_customer_details(customer_id: str) -> dict[str, Any]:
    """Return a customer's name and email using their customer ID."""
    return get_customer_details(customer_id)


@mcp.tool(name="search_products")
def mcp_search_products(query: str) -> list[dict[str, Any]]:
    """Search the product catalog by product name or description."""
    return search_products(query)


@mcp.tool(name="create_support_ticket")
def mcp_create_support_ticket(customer_id: str, issue: str) -> dict[str, Any]:
    """Create a support ticket. Obtain user confirmation before calling."""
    return create_support_ticket(customer_id, issue)


@mcp.tool(name="get_ticket_status")
def mcp_get_ticket_status(ticket_id: str) -> dict[str, Any]:
    """Return the status and details for a support ticket."""
    return get_ticket_status(ticket_id)
