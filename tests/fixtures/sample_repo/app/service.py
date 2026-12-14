"""Order service for the sample repository."""

from app.models import Order
from app.util import slugify


class OrderService:
    """Bounded example service."""

    def __init__(self, orders: list[Order]) -> None:
        self._orders = list(orders)

    def place_order(self, order: Order) -> str:
        """Store the order and return its slug."""
        self._orders.append(order)
        return slugify(order.customer)
