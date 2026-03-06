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
        ("X"*1000, 999999, 1, f"Insufficient stock for product {'X'*1000}: requested 999999, available 1"),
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
        ("X"*1000, f"Invalid discount: {'X'*1000}"),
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
        ("X"*1000, f"Order not found: {'X'*1000}"),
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
    # Arrange
    product_id = "P"
    order_id = "O"
    # Act
    e1 = exceptions.ProductNotFoundError(product_id)
    e2 = exceptions.OrderNotFoundError(order_id)
    e3 = exceptions.InvalidQuantityError(5)
    e4 = exceptions.EmptyCartError()
    e5 = exceptions.InvalidDiscountError("bad code")
    e6 = exceptions.InsufficientStockError(product_id, 1, 0)
    # Assert
    assert type(e1) is exceptions.ProductNotFoundError
    assert type(e2) is exceptions.OrderNotFoundError
    assert type(e3) is exceptions.InvalidQuantityError
    assert type(e4) is exceptions.EmptyCartError
    assert type(e5) is exceptions.InvalidDiscountError
    assert type(e6) is exceptions.InsufficientStockError
    # All are subclasses of ShoppingCartError
    for exc in [e1, e2, e3, e4, e5, e6]:
        assert isinstance(exc, exceptions.ShoppingCartError)
        assert isinstance(exc, Exception)


def test_exception_raises_and_catch():
    # Arrange
    product_id = "P"
    # Act & Assert
    with pytest.raises(exceptions.ProductNotFoundError) as excinfo:
        raise exceptions.ProductNotFoundError(product_id)
    assert excinfo.value.product_id == product_id

    with pytest.raises(exceptions.InsufficientStockError) as excinfo:
        raise exceptions.InsufficientStockError(product_id, 2, 1)
    assert excinfo.value.product_id == product_id
    assert excinfo.value.requested == 2
    assert excinfo.value.available == 1

    with pytest.raises(exceptions.InvalidQuantityError) as excinfo:
        raise exceptions.InvalidQuantityError(-5)
    assert excinfo.value.quantity == -5

    with pytest.raises(exceptions.EmptyCartError):
        raise exceptions.EmptyCartError()

    with pytest.raises(exceptions.InvalidDiscountError) as excinfo:
        raise exceptions.InvalidDiscountError("bad code")
    assert excinfo.value.reason == "bad code"

    with pytest.raises(exceptions.OrderNotFoundError) as excinfo:
        raise exceptions.OrderNotFoundError("ORD")
    assert excinfo.value.order_id == "ORD"
