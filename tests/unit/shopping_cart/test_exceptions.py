import pytest

from shopping_cart import exceptions


def test_shopping_cart_error_inheritance_and_message():
    # Arrange & Act
    err = exceptions.ShoppingCartError("Base error")
    # Assert
    assert isinstance(err, Exception)
    assert isinstance(err, exceptions.ShoppingCartError)
    assert str(err) == "Base error"


def test_product_not_found_error_message_and_attribute():
    # Arrange
    product_id = "ABC123"
    # Act
    err = exceptions.ProductNotFoundError(product_id)
    # Assert
    assert isinstance(err, exceptions.ShoppingCartError)
    assert isinstance(err, exceptions.ProductNotFoundError)
    assert err.product_id == product_id
    assert str(err) == f"Product not found: {product_id}"


@pytest.mark.parametrize(
    "product_id,requested,available,expected_msg",
    [
        ("P1", 5, 2, "Insufficient stock for product P1: requested 5, available 2"),
        ("", 0, 0, "Insufficient stock for product : requested 0, available 0"),
        ("X"*1000, 1, 1, f"Insufficient stock for product {'X'*1000}: requested 1, available 1"),
    ],
)
def test_insufficient_stock_error_message_and_attributes(product_id, requested, available, expected_msg):
    # Arrange & Act
    err = exceptions.InsufficientStockError(product_id, requested, available)
    # Assert
    assert isinstance(err, exceptions.ShoppingCartError)
    assert isinstance(err, exceptions.InsufficientStockError)
    assert err.product_id == product_id
    assert err.requested == requested
    assert err.available == available
    assert str(err) == expected_msg


@pytest.mark.parametrize(
    "quantity,expected_msg",
    [
        (0, "Invalid quantity: 0. Must be a positive integer."),
        (-1, "Invalid quantity: -1. Must be a positive integer."),
        (1, "Invalid quantity: 1. Must be a positive integer."),
        (999999, "Invalid quantity: 999999. Must be a positive integer."),
    ],
)
def test_invalid_quantity_error_message_and_attribute(quantity, expected_msg):
    # Arrange & Act
    err = exceptions.InvalidQuantityError(quantity)
    # Assert
    assert isinstance(err, exceptions.ShoppingCartError)
    assert isinstance(err, exceptions.InvalidQuantityError)
    assert err.quantity == quantity
    assert str(err) == expected_msg


def test_empty_cart_error_message():
    # Arrange & Act
    err = exceptions.EmptyCartError()
    # Assert
    assert isinstance(err, exceptions.ShoppingCartError)
    assert isinstance(err, exceptions.EmptyCartError)
    assert str(err) == "Cannot checkout with an empty cart."


@pytest.mark.parametrize(
    "reason,expected_msg",
    [
        ("Code expired", "Invalid discount: Code expired"),
        ("", "Invalid discount: "),
        ("Invalid format", "Invalid discount: Invalid format"),
    ],
)
def test_invalid_discount_error_message_and_attribute(reason, expected_msg):
    # Arrange & Act
    err = exceptions.InvalidDiscountError(reason)
    # Assert
    assert isinstance(err, exceptions.ShoppingCartError)
    assert isinstance(err, exceptions.InvalidDiscountError)
    assert err.reason == reason
    assert str(err) == expected_msg


@pytest.mark.parametrize(
    "order_id,expected_msg",
    [
        ("ORD123", "Order not found: ORD123"),
        ("", "Order not found: "),
        ("O"*500, f"Order not found: {'O'*500}"),
    ],
)
def test_order_not_found_error_message_and_attribute(order_id, expected_msg):
    # Arrange & Act
    err = exceptions.OrderNotFoundError(order_id)
    # Assert
    assert isinstance(err, exceptions.ShoppingCartError)
    assert isinstance(err, exceptions.OrderNotFoundError)
    assert err.order_id == order_id
    assert str(err) == expected_msg


def test_exceptions_are_distinct_types():
    # Arrange & Act
    product_err = exceptions.ProductNotFoundError("P")
    stock_err = exceptions.InsufficientStockError("P", 1, 0)
    quantity_err = exceptions.InvalidQuantityError(0)
    empty_cart_err = exceptions.EmptyCartError()
    discount_err = exceptions.InvalidDiscountError("bad code")
    order_err = exceptions.OrderNotFoundError("O")
    # Assert
    assert type(product_err) is exceptions.ProductNotFoundError
    assert type(stock_err) is exceptions.InsufficientStockError
    assert type(quantity_err) is exceptions.InvalidQuantityError
    assert type(empty_cart_err) is exceptions.EmptyCartError
    assert type(discount_err) is exceptions.InvalidDiscountError
    assert type(order_err) is exceptions.OrderNotFoundError


def test_exception_str_and_repr_consistency():
    # Arrange
    err = exceptions.ProductNotFoundError("X")
    # Act
    s = str(err)
    r = repr(err)
    # Assert
    assert s in r or s == r  # repr should include str or be equal for default Exception


def test_exception_inheritance_chain():
    # Arrange
    err = exceptions.ProductNotFoundError("P")
    # Assert
    assert isinstance(err, exceptions.ShoppingCartError)
    assert isinstance(err, Exception)
    assert not isinstance(err, exceptions.InvalidQuantityError)
    assert not isinstance(err, exceptions.EmptyCartError)
