"""Product model."""

from dataclasses import dataclass, field
from typing import Optional


@dataclass
class Product:
    """Represents a product available for purchase."""

    product_id: str
    name: str
    price: float
    category: str = "general"
    description: Optional[str] = None

    def __post_init__(self) -> None:
        if self.price < 0:
            raise ValueError(f"Price cannot be negative: {self.price}")
        if not self.product_id:
            raise ValueError("Product ID cannot be empty.")
        if not self.name:
            raise ValueError("Product name cannot be empty.")
