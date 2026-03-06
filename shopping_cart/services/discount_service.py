"""Discount service with multiple discount strategies."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Dict, Optional

from shopping_cart.exceptions import InvalidDiscountError


class DiscountType(Enum):
    PERCENTAGE = "percentage"
    FIXED_AMOUNT = "fixed_amount"
    BUY_X_GET_Y_FREE = "buy_x_get_y_free"


@dataclass(frozen=True)
class Discount:
    """Represents a discount that can be applied to a cart total."""

    code: str
    discount_type: DiscountType
    value: float
    min_order_amount: float = 0.0
    max_discount_amount: Optional[float] = None  # cap for percentage discounts

    def __post_init__(self) -> None:
        if self.value < 0:
            raise InvalidDiscountError(f"Discount value cannot be negative: {self.value}")


class DiscountService:
    """Manages discount codes and computes discount amounts."""

    def __init__(self) -> None:
        self._discounts: Dict[str, Discount] = {}

    def add_discount(self, discount: Discount) -> None:
        """Register a discount code."""
        self._discounts[discount.code] = discount

    def get_discount(self, code: str) -> Discount:
        """Retrieve a discount by code."""
        if code not in self._discounts:
            raise InvalidDiscountError(f"Unknown discount code: {code}")
        return self._discounts[code]

    def calculate_discount(self, code: str, order_total: float) -> float:
        """Calculate the discount amount for a given order total.

        Returns the amount to subtract from the total.
        """
        discount = self.get_discount(code)

        if order_total < discount.min_order_amount:
            raise InvalidDiscountError(
                f"Order total ${order_total:.2f} does not meet "
                f"minimum ${discount.min_order_amount:.2f} for code '{code}'"
            )

        if discount.discount_type == DiscountType.PERCENTAGE:
            amount = round(order_total * (discount.value / 100), 2)
            if discount.max_discount_amount is not None:
                amount = min(amount, discount.max_discount_amount)
            return amount

        if discount.discount_type == DiscountType.FIXED_AMOUNT:
            return min(discount.value, order_total)

        # BUY_X_GET_Y_FREE is handled at the item level by callers
        return 0.0

    def remove_discount(self, code: str) -> None:
        if code not in self._discounts:
            raise InvalidDiscountError(f"Unknown discount code: {code}")
        del self._discounts[code]

    def list_discounts(self) -> list[Discount]:
        return list(self._discounts.values())

    def clear(self) -> None:
        self._discounts.clear()
