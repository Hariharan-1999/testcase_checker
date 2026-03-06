"""Order model."""

from __future__ import annotations

import enum
from dataclasses import dataclass, field
from datetime import datetime
from typing import List

from shopping_cart.models.cart import CartItem


class OrderStatus(enum.Enum):
    """Lifecycle states of an order."""

    PENDING = "pending"
    CONFIRMED = "confirmed"
    SHIPPED = "shipped"
    DELIVERED = "delivered"
    CANCELLED = "cancelled"


@dataclass
class Order:
    """Represents a completed (or in-progress) order."""

    order_id: str
    items: List[CartItem]
    total: float
    discount_amount: float = 0.0
    status: OrderStatus = OrderStatus.PENDING
    created_at: datetime = field(default_factory=datetime.utcnow)

    @property
    def final_total(self) -> float:
        """Total after discount."""
        return round(max(self.total - self.discount_amount, 0), 2)

    def confirm(self) -> None:
        self.status = OrderStatus.CONFIRMED

    def ship(self) -> None:
        self.status = OrderStatus.SHIPPED

    def deliver(self) -> None:
        self.status = OrderStatus.DELIVERED

    def cancel(self) -> None:
        self.status = OrderStatus.CANCELLED
