"""Cart and CartItem models."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Dict, List, Optional

from shopping_cart.exceptions import InvalidQuantityError, ProductNotFoundError
from shopping_cart.models.product import Product


@dataclass
class CartItem:
    """A single line-item in a shopping cart."""

    product: Product
    quantity: int

    def __post_init__(self) -> None:
        if self.quantity <= 0:
            raise InvalidQuantityError(self.quantity)

    @property
    def subtotal(self) -> float:
        """Total price for this line-item."""
        return round(self.product.price * self.quantity, 2)


class Cart:
    """Shopping cart that holds items keyed by product ID."""

    def __init__(self) -> None:
        self._items: Dict[str, CartItem] = {}

    # ------------------------------------------------------------------
    # Properties
    # ------------------------------------------------------------------

    @property
    def items(self) -> List[CartItem]:
        """Return a list of all cart items."""
        return list(self._items.values())

    @property
    def total(self) -> float:
        """Sum of all line-item subtotals."""
        return round(sum(item.subtotal for item in self._items.values()), 2)

    @property
    def item_count(self) -> int:
        """Total number of individual units in the cart."""
        return sum(item.quantity for item in self._items.values())

    @property
    def is_empty(self) -> bool:
        return len(self._items) == 0

    # ------------------------------------------------------------------
    # Mutators
    # ------------------------------------------------------------------

    def add_item(self, product: Product, quantity: int = 1) -> CartItem:
        """Add a product to the cart or increase its quantity."""
        if quantity <= 0:
            raise InvalidQuantityError(quantity)

        if product.product_id in self._items:
            existing = self._items[product.product_id]
            new_qty = existing.quantity + quantity
            self._items[product.product_id] = CartItem(product=product, quantity=new_qty)
        else:
            self._items[product.product_id] = CartItem(product=product, quantity=quantity)

        return self._items[product.product_id]

    def remove_item(self, product_id: str) -> CartItem:
        """Remove an entire line-item from the cart."""
        if product_id not in self._items:
            raise ProductNotFoundError(product_id)
        return self._items.pop(product_id)

    def update_quantity(self, product_id: str, quantity: int) -> CartItem:
        """Set the quantity of an existing cart item."""
        if product_id not in self._items:
            raise ProductNotFoundError(product_id)
        if quantity <= 0:
            raise InvalidQuantityError(quantity)
        product = self._items[product_id].product
        self._items[product_id] = CartItem(product=product, quantity=quantity)
        return self._items[product_id]

    def get_item(self, product_id: str) -> Optional[CartItem]:
        """Retrieve a cart item by product ID, or ``None``."""
        return self._items.get(product_id)

    def clear(self) -> None:
        """Remove all items from the cart."""
        self._items.clear()

    def __len__(self) -> int:
        return len(self._items)

    def __contains__(self, product_id: str) -> bool:
        return product_id in self._items

    def __repr__(self) -> str:
        return f"Cart(line_items={len(self._items)}, total={self.total})"
