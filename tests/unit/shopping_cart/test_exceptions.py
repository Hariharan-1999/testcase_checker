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
    with pytest.raises(exceptions.ProductNotFoundError) as exc_info:
        raise exceptions.ProductNotFoundError(product_id)
    # Assert
    exc = exc_info.value
    assert isinstance(exc, exceptions.ShoppingCartError)
    assert exc.product_id == product_id
    assert str(exc) == f"Product not found: {product_id}"


@pytest.mark.parametrize(
    "product_id,requested,available,expected_msg",
    [
        ("P1", 5, 2, "Insufficient stock for product P1: requested 5, available 2"),
        ("P2", 0, 0, "Insufficient stock for product P2: requested 0, available 0"),
        ("P3", 1, 100, "Insufficient stock for product P3: requested 1, available 100"),
    ],
)
def test_insufficient_stock_error_message_and_attributes(product_id, requested, available, expected_msg):
    # Arrange & Act
    with pytest.raises(exceptions.InsufficientStockError) as exc_info:
        raise exceptions.InsufficientStockError(product_id, requested, available)
    # Assert
    exc = exc_info.value
    assert exc.product_id == product_id
    assert exc.requested == requested
    assert exc.available == available
    assert str(exc) == expected_msg


@pytest.mark.parametrize(
    "quantity,expected_msg",
    [
        (-1, "Invalid quantity: -1. Must be a positive integer."),
        (0, "Invalid quantity: 0. Must be a positive integer."),
        (999999, "Invalid quantity: 999999. Must be a positive integer."),
    ],
)
def test_invalid_quantity_error_message_and_attribute(quantity, expected_msg):
    # Arrange & Act
    with pytest.raises(exceptions.InvalidQuantityError) as exc_info:
        raise exceptions.InvalidQuantityError(quantity)
    # Assert
    exc = exc_info.value
    assert exc.quantity == quantity
    assert str(exc) == expected_msg


def test_empty_cart_error_message():
    # Arrange & Act
    with pytest.raises(exceptions.EmptyCartError) as exc_info:
        raise exceptions.EmptyCartError()
    # Assert
    exc = exc_info.value
    assert str(exc) == "Cannot checkout with an empty cart."


@pytest.mark.parametrize(
    "reason,expected_msg",
    [
        ("Code expired", "Invalid discount: Code expired"),
        ("Not applicable to cart", "Invalid discount: Not applicable to cart"),
        ("", "Invalid discount: "),
    ],
)
def test_invalid_discount_error_message_and_attribute(reason, expected_msg):
    # Arrange & Act
    with pytest.raises(exceptions.InvalidDiscountError) as exc_info:
        raise exceptions.InvalidDiscountError(reason)
    # Assert
    exc = exc_info.value
    assert exc.reason == reason
    assert str(exc) == expected_msg


def test_order_not_found_error_message_and_attribute():
    # Arrange
    order_id = "ORDER42"
    # Act
    with pytest.raises(exceptions.OrderNotFoundError) as exc_info:
        raise exceptions.OrderNotFoundError(order_id)
    # Assert
    exc = exc_info.value
    assert exc.order_id == order_id
    assert str(exc) == f"Order not found: {order_id}"


def test_exception_hierarchy_and_catchability():
    # Arrange
    errors = [
        exceptions.ProductNotFoundError("X"),
        exceptions.InsufficientStockError("Y", 1, 0),
        exceptions.InvalidQuantityError(-5),
        exceptions.EmptyCartError(),
        exceptions.InvalidDiscountError("bad code"),
        exceptions.OrderNotFoundError("OID"),
    ]
    # Act & Assert
    for err in errors:
        # All should be instances of ShoppingCartError and Exception
        assert isinstance(err, exceptions.ShoppingCartError)
        assert isinstance(err, Exception)
        # Should not be instance of unrelated built-in error
        assert not isinstance(err, KeyError)
        # Should be catchable via ShoppingCartError
        try:
            raise err
        except exceptions.ShoppingCartError as e:
            assert e is err
        except Exception:
            pytest.fail("Exception not caught by ShoppingCartError base class")
