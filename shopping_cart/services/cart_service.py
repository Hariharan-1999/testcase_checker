"""Cart service — orchestrates cart operations with inventory checks."""

from __future__ import annotations

from shopping_cart.exceptions import (
    InsufficientStockError,
    InvalidQuantityError,
    ProductNotFoundError,
)
from shopping_cart.models.cart import Cart, CartItem
from shopping_cart.models.product import Product
from shopping_cart.repositories.product_repository import ProductRepository
from shopping_cart.services.inventory_service import InventoryService


class CartService:
    """High-level service that coordinates cart, product lookup, and stock."""

    def __init__(
        self,
        cart: Cart,
        product_repository: ProductRepository,
        inventory_service: InventoryService,
    ) -> None:
        self._cart = cart
        self._product_repo = product_repository
        self._inventory = inventory_service

    @property
    def cart(self) -> Cart:
        return self._cart

    # ------------------------------------------------------------------
    # Operations
    # ------------------------------------------------------------------

    def add_to_cart(self, product_id: str, quantity: int = 1) -> CartItem:
        """Add a product to the cart after verifying stock availability."""
        if quantity <= 0:
            raise InvalidQuantityError(quantity)

        product = self._product_repo.get(product_id)  # raises ProductNotFoundError

        # Check total required quantity (existing + new)
        existing = self._cart.get_item(product_id)
        total_needed = quantity + (existing.quantity if existing else 0)

        if not self._inventory.is_available(product_id, total_needed):
            available = self._inventory.get_stock(product_id)
            raise InsufficientStockError(product_id, total_needed, available)

        return self._cart.add_item(product, quantity)

    def remove_from_cart(self, product_id: str) -> CartItem:
        """Remove a product entirely from the cart."""
        return self._cart.remove_item(product_id)

    def update_cart_quantity(self, product_id: str, quantity: int) -> CartItem:
        """Set the quantity for an existing cart item (with stock check)."""
        if quantity <= 0:
            raise InvalidQuantityError(quantity)

        if not self._inventory.is_available(product_id, quantity):
            available = self._inventory.get_stock(product_id)
            raise InsufficientStockError(product_id, quantity, available)

        return self._cart.update_quantity(product_id, quantity)

    def get_cart_total(self) -> float:
        """Return the cart total."""
        return self._cart.total

    def clear_cart(self) -> None:
        """Empty the cart."""
        self._cart.clear()
