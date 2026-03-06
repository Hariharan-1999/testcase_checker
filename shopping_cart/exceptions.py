"""Domain-specific exceptions for the Shopping Cart System."""


class ShoppingCartError(Exception):
    """Base exception for all shopping cart errors."""


class ProductNotFoundError(ShoppingCartError):
    """Raised when a product cannot be found in the repository."""

    def __init__(self, product_id: str) -> None:
        self.product_id = product_id
        super().__init__(f"Product not found: {product_id}")


class InsufficientStockError(ShoppingCartError):
    """Raised when there is not enough stock to fulfill a request."""

    def __init__(self, product_id: str, requested: int, available: int) -> None:
        self.product_id = product_id
        self.requested = requested
        self.available = available
        super().__init__(
            f"Insufficient stock for product {product_id}: "
            f"requested {requested}, available {available}"
        )


class InvalidQuantityError(ShoppingCartError):
    """Raised when an invalid quantity is provided."""

    def __init__(self, quantity: int) -> None:
        self.quantity = quantity
        super().__init__(f"Invalid quantity: {quantity}. Must be a positive integer.")


class EmptyCartError(ShoppingCartError):
    """Raised when attempting to checkout with an empty cart."""

    def __init__(self) -> None:
        super().__init__("Cannot checkout with an empty cart.")


class InvalidDiscountError(ShoppingCartError):
    """Raised when a discount code or value is invalid."""

    def __init__(self, reason: str) -> None:
        self.reason = reason
        super().__init__(f"Invalid discount: {reason}")


class OrderNotFoundError(ShoppingCartError):
    """Raised when an order cannot be found."""

    def __init__(self, order_id: str) -> None:
        self.order_id = order_id
        super().__init__(f"Order not found: {order_id}")
