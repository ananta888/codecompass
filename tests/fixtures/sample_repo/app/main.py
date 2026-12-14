"""Application entry point for the sample repository."""

from app.models import Order, OrderLine
from app.service import OrderService


def main() -> str:
    """Create a sample order and return its slug."""
    service = OrderService([])
    order = Order(customer="Ada Lovelace", lines=[OrderLine(sku="compass", quantity=1)])
    return service.place_order(order)
