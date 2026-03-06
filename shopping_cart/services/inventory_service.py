"""Inventory / stock management service."""

from __future__ import annotations

from typing import Dict

from shopping_cart.exceptions import InsufficientStockError, ProductNotFoundError


class InventoryService:
    """Tracks stock levels for products."""

    def __init__(self) -> None:
        self._stock: Dict[str, int] = {}

    # ------------------------------------------------------------------
    # Stock management
    # ------------------------------------------------------------------

    def add_stock(self, product_id: str, quantity: int) -> int:
        """Add *quantity* units to the stock for *product_id*."""
        if quantity < 0:
            raise ValueError("Cannot add negative stock.")
        current = self._stock.get(product_id, 0)
        self._stock[product_id] = current + quantity
        return self._stock[product_id]

    def get_stock(self, product_id: str) -> int:
        """Return current stock level (0 if product not tracked)."""
        return self._stock.get(product_id, 0)

    def is_available(self, product_id: str, quantity: int = 1) -> bool:
        """Check whether *quantity* units are available."""
        return self.get_stock(product_id) >= quantity

    def reserve_stock(self, product_id: str, quantity: int) -> int:
        """Reduce stock by *quantity*. Raises ``InsufficientStockError``."""
        available = self.get_stock(product_id)
        if available < quantity:
            raise InsufficientStockError(product_id, quantity, available)
        self._stock[product_id] = available - quantity
        return self._stock[product_id]

    def release_stock(self, product_id: str, quantity: int) -> int:
        """Return *quantity* units back to stock (e.g. on cancellation)."""
        current = self._stock.get(product_id, 0)
        self._stock[product_id] = current + quantity
        return self._stock[product_id]

    def clear(self) -> None:
        self._stock.clear()
