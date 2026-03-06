"""In-memory order repository."""

from __future__ import annotations

from typing import Dict, List, Optional

from shopping_cart.exceptions import OrderNotFoundError
from shopping_cart.models.order import Order, OrderStatus


class OrderRepository:
    """Stores and retrieves orders from an in-memory dictionary."""

    def __init__(self) -> None:
        self._orders: Dict[str, Order] = {}

    def save(self, order: Order) -> Order:
        """Save (create or update) an order."""
        self._orders[order.order_id] = order
        return order

    def get(self, order_id: str) -> Order:
        """Retrieve an order by ID. Raises ``OrderNotFoundError`` if missing."""
        if order_id not in self._orders:
            raise OrderNotFoundError(order_id)
        return self._orders[order_id]

    def get_all(self) -> List[Order]:
        return list(self._orders.values())

    def get_by_status(self, status: OrderStatus) -> List[Order]:
        """Return orders matching a given status."""
        return [o for o in self._orders.values() if o.status == status]

    def delete(self, order_id: str) -> None:
        if order_id not in self._orders:
            raise OrderNotFoundError(order_id)
        del self._orders[order_id]

    def count(self) -> int:
        return len(self._orders)

    def clear(self) -> None:
        self._orders.clear()
