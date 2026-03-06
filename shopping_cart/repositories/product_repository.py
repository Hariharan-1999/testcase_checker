"""In-memory product repository."""

from __future__ import annotations

from typing import Dict, List, Optional

from shopping_cart.exceptions import ProductNotFoundError
from shopping_cart.models.product import Product


class ProductRepository:
    """Stores and retrieves products from an in-memory dictionary."""

    def __init__(self) -> None:
        self._products: Dict[str, Product] = {}

    def add(self, product: Product) -> Product:
        """Add a product to the store."""
        self._products[product.product_id] = product
        return product

    def get(self, product_id: str) -> Product:
        """Retrieve a product by ID. Raises ``ProductNotFoundError`` if missing."""
        if product_id not in self._products:
            raise ProductNotFoundError(product_id)
        return self._products[product_id]

    def get_all(self) -> List[Product]:
        """Return every product in the store."""
        return list(self._products.values())

    def get_by_category(self, category: str) -> List[Product]:
        """Return products matching a given category."""
        return [p for p in self._products.values() if p.category == category]

    def update(self, product: Product) -> Product:
        """Update an existing product."""
        if product.product_id not in self._products:
            raise ProductNotFoundError(product.product_id)
        self._products[product.product_id] = product
        return product

    def delete(self, product_id: str) -> None:
        """Remove a product by ID."""
        if product_id not in self._products:
            raise ProductNotFoundError(product_id)
        del self._products[product_id]

    def exists(self, product_id: str) -> bool:
        return product_id in self._products

    def count(self) -> int:
        return len(self._products)

    def clear(self) -> None:
        self._products.clear()
