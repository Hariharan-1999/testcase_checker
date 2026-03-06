import pytest

from shopping_cart.exceptions import (
    ShoppingCartError,
    ProductNotFoundError,
    InsufficientStockError,
    InvalidQuantityError,
    EmptyCartError,
    InvalidDiscountError,
    OrderNotFoundError,
)

def test_shopping_cart_error_inheritance_and_message():
    # Arrange & Act
    exc = ShoppingCartError("Base error message")
    # Assert
    assert isinstance(exc, Exception)
    assert isinstance(exc, ShoppingCartError)
    assert str(exc) == "Base error message"

def test_product_not_found_error_message_and_attribute():
    # Arrange
    product_id = "ABC123"
    # Act
    exc = ProductNotFoundError(product_id)
    # Assert
    assert isinstance(exc, ShoppingCartError)
    assert isinstance(exc, ProductNotFoundError)
    assert exc.product_id == product_id
    assert str(exc) == f"Product not found: {product_id}"

def test_product_not_found_error_with_empty_product_id():
    # Arrange
    product_id = ""
    # Act
    exc = ProductNotFoundError(product_id)
    # Assert
    assert exc.product_id == ""
    assert str(exc) == "Product not found: "

def test_insufficient_stock_error_message_and_attributes():
    # Arrange
    product_id = "SKU42"
    requested = 10
    available = 3
    # Act
    exc = InsufficientStockError(product_id, requested, available)
    # Assert
    assert isinstance(exc, ShoppingCartError)
    assert isinstance(exc, InsufficientStockError)
    assert exc.product_id == product_id
    assert exc.requested == requested
    assert exc.available == available
    assert str(exc) == (
        f"Insufficient stock for product {product_id}: requested {requested}, available {available}"
    )

def test_insufficient_stock_error_zero_available():
    # Arrange
    product_id = "SKU_ZERO"
    requested = 1
    available = 0
    # Act
    exc = InsufficientStockError(product_id, requested, available)
    # Assert
    assert exc.available == 0
    assert str(exc) == (
        f"Insufficient stock for product {product_id}: requested {requested}, available {available}"
    )

def test_insufficient_stock_error_zero_requested():
    # Arrange
    product_id = "SKU_ZERO_REQ"
    requested = 0
    available = 5
    # Act
    exc = InsufficientStockError(product_id, requested, available)
    # Assert
    assert exc.requested == 0
    assert str(exc) == (
        f"Insufficient stock for product {product_id}: requested {requested}, available {available}"
    )

def test_invalid_quantity_error_message_and_attribute():
    # Arrange
    quantity = -5
    # Act
    exc = InvalidQuantityError(quantity)
    # Assert
    assert isinstance(exc, ShoppingCartError)
    assert isinstance(exc, InvalidQuantityError)
    assert exc.quantity == quantity
    assert str(exc) == f"Invalid quantity: {quantity}. Must be a positive integer."

def test_invalid_quantity_error_zero_quantity():
    # Arrange
    quantity = 0
    # Act
    exc = InvalidQuantityError(quantity)
    # Assert
    assert exc.quantity == 0
    assert str(exc) == "Invalid quantity: 0. Must be a positive integer."

def test_invalid_quantity_error_large_quantity():
    # Arrange
    quantity = 10**9
    # Act
    exc = InvalidQuantityError(quantity)
    # Assert
    assert exc.quantity == 10**9
    assert str(exc) == f"Invalid quantity: {quantity}. Must be a positive integer."

def test_empty_cart_error_message():
    # Arrange & Act
    exc = EmptyCartError()
    # Assert
    assert isinstance(exc, ShoppingCartError)
    assert isinstance(exc, EmptyCartError)
    assert str(exc) == "Cannot checkout with an empty cart."

def test_invalid_discount_error_message_and_attribute():
    # Arrange
    reason = "Expired code"
    # Act
    exc = InvalidDiscountError(reason)
    # Assert
    assert isinstance(exc, ShoppingCartError)
    assert isinstance(exc, InvalidDiscountError)
    assert exc.reason == reason
    assert str(exc) == f"Invalid discount: {reason}"

def test_invalid_discount_error_empty_reason():
    # Arrange
    reason = ""
    # Act
    exc = InvalidDiscountError(reason)
    # Assert
    assert exc.reason == ""
    assert str(exc) == "Invalid discount: "

def test_order_not_found_error_message_and_attribute():
    # Arrange
    order_id = "ORDER789"
    # Act
    exc = OrderNotFoundError(order_id)
    # Assert
    assert isinstance(exc, ShoppingCartError)
    assert isinstance(exc, OrderNotFoundError)
    assert exc.order_id == order_id
    assert str(exc) == f"Order not found: {order_id}"

def test_order_not_found_error_empty_order_id():
    # Arrange
    order_id = ""
    # Act
    exc = OrderNotFoundError(order_id)
    # Assert
    assert exc.order_id == ""
    assert str(exc) == "Order not found: "

def test_equivalent_paths_for_product_not_found_error():
    # Arrange
    product_id = "X"
    exc1 = ProductNotFoundError(product_id)
    exc2 = ProductNotFoundError(product_id)
    # Act & Assert
    assert str(exc1) == str(exc2)
    assert exc1.product_id == exc2.product_id

def test_equivalent_paths_for_order_not_found_error():
    # Arrange
    order_id = "Y"
    exc1 = OrderNotFoundError(order_id)
    exc2 = OrderNotFoundError(order_id)
    # Act & Assert
    assert str(exc1) == str(exc2)
    assert exc1.order_id == exc2.order_id
