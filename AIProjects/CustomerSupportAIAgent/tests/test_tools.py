import pytest

from app.database import initialize_database
from app.tools import (
    create_support_ticket,
    get_customer_details,
    get_ticket_status,
    search_products,
)


def test_seeded_customer_and_product_search(tmp_path):
    db_path = tmp_path / "support.db"
    initialize_database(db_path)

    customer = get_customer_details("CUST-1001", db_path)
    products = search_products("headphones", db_path)

    assert customer["name"] == "Alice Morgan"
    assert len(products) == 1
    assert products[0]["name"] == "Wireless Headphones"


def test_ticket_creation_and_status_lookup(tmp_path):
    db_path = tmp_path / "support.db"
    initialize_database(db_path)

    ticket = create_support_ticket("CUST-1002", "Device will not turn on", db_path)
    retrieved = get_ticket_status(ticket["ticket_id"], db_path)

    assert retrieved["customer_id"] == "CUST-1002"
    assert retrieved["issue"] == "Device will not turn on"
    assert retrieved["status"] == "open"


def test_tools_report_missing_records_and_empty_queries(tmp_path):
    db_path = tmp_path / "support.db"
    initialize_database(db_path)

    with pytest.raises(ValueError, match="was not found"):
        get_customer_details("CUST-9999", db_path)
    with pytest.raises(ValueError, match="cannot be empty"):
        search_products("  ", db_path)
