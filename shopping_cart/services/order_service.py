"""Order service — checkout, order creation, and lifecycle management."""

from __future__ import annotations

import uuid
from typing import Optional

from shopping_cart.exceptions import EmptyCartError, OrderNotFoundError
from shopping_cart.models.cart import Cart
from shopping_cart.models.order import Order, OrderStatus
from shopping_cart.repositories.order_repository import OrderRepository
from shopping_cart.services.discount_service import DiscountService
from shopping_cart.services.inventory_service import InventoryService


class OrderService:
    """Handles the entire checkout and order lifecycle."""

    def __init__(
        self,
        order_repository: OrderRepository,
        inventory_service: InventoryService,
        discount_service: DiscountService,
    ) -> None:
        self._order_repo = order_repository
        self._inventory = inventory_service
        self._discount = discount_service

    # ------------------------------------------------------------------
    # Checkout
    # ------------------------------------------------------------------

    def checkout(
        self,
        cart: Cart,
        discount_code: Optional[str] = None,
    ) -> Order:
        """Create an order from the current cart contents.

        1. Validates the cart is not empty.
        2. Reserves inventory for every item.
        3. Optionally applies a discount.
        4. Persists the order and clears the cart.
        """
        if cart.is_empty:
            raise EmptyCartError()

        # Reserve stock for all items
        reserved: list[tuple[str, int]] = []
        try:
            for item in cart.items:
                self._inventory.reserve_stock(item.product.product_id, item.quantity)
                reserved.append((item.product.product_id, item.quantity))
        except Exception:
            # Rollback any reservations already made
            for pid, qty in reserved:
                self._inventory.release_stock(pid, qty)
            raise

        # Calculate discount
        discount_amount = 0.0
        if discount_code:
            discount_amount = self._discount.calculate_discount(
                discount_code, cart.total
            )

        order = Order(
            order_id=str(uuid.uuid4()),
            items=list(cart.items),
            total=cart.total,
            discount_amount=discount_amount,
            status=OrderStatus.CONFIRMED,
        )

        self._order_repo.save(order)
        cart.clear()
        return order

    # ------------------------------------------------------------------
    # Lifecycle helpers
    # ------------------------------------------------------------------

    def get_order(self, order_id: str) -> Order:
        return self._order_repo.get(order_id)

    def cancel_order(self, order_id: str) -> Order:
        """Cancel an order and release reserved stock."""
        order = self._order_repo.get(order_id)
        if order.status == OrderStatus.CANCELLED:
            return order

        # Release stock
        for item in order.items:
            self._inventory.release_stock(item.product.product_id, item.quantity)

        order.cancel()
        self._order_repo.save(order)
        return order

    def list_orders(self) -> list[Order]:
        return self._order_repo.get_all()
