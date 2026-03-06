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

def test_shopping_cart_error_is_exception():
    # Arrange/Act/Assert
    with pytest.raises(ShoppingCartError) as excinfo:
        raise ShoppingCartError("Base error")
    assert str(excinfo.value) == "Base error"

def test_product_not_found_error_message_and_attribute():
    # Arrange
    product_id = "ABC123"
    # Act
    with pytest.raises(ProductNotFoundError) as excinfo:
        raise ProductNotFoundError(product_id)
    # Assert
    assert isinstance(excinfo.value, ShoppingCartError)
    assert excinfo.value.product_id == product_id
    assert str(excinfo.value) == f"Product not found: {product_id}"

def test_product_not_found_error_empty_product_id():
    # Arrange
    product_id = ""
    # Act
    with pytest.raises(ProductNotFoundError) as excinfo:
        raise ProductNotFoundError(product_id)
    # Assert
    assert excinfo.value.product_id == ""
    assert str(excinfo.value) == "Product not found: "

def test_insufficient_stock_error_message_and_attributes():
    # Arrange
    product_id = "SKU42"
    requested = 10
    available = 5
    # Act
    with pytest.raises(InsufficientStockError) as excinfo:
        raise InsufficientStockError(product_id, requested, available)
    # Assert
    assert isinstance(excinfo.value, ShoppingCartError)
    assert excinfo.value.product_id == product_id
    assert excinfo.value.requested == requested
    assert excinfo.value.available == available
    assert str(excinfo.value) == (
        f"Insufficient stock for product {product_id}: requested {requested}, available {available}"
    )

@pytest.mark.parametrize("requested,available", [
    (0, 0),
    (1, 0),
    (1000000, 999999),
    (-1, 0),
])
def test_insufficient_stock_error_edge_cases(requested, available):
    # Arrange
    product_id = "SKU-EDGE"
    # Act
    with pytest.raises(InsufficientStockError) as excinfo:
        raise InsufficientStockError(product_id, requested, available)
    # Assert
    assert excinfo.value.product_id == product_id
    assert excinfo.value.requested == requested
    assert excinfo.value.available == available
    assert f"requested {requested}, available {available}" in str(excinfo.value)

def test_invalid_quantity_error_message_and_attribute():
    # Arrange
    quantity = -5
    # Act
    with pytest.raises(InvalidQuantityError) as excinfo:
        raise InvalidQuantityError(quantity)
    # Assert
    assert isinstance(excinfo.value, ShoppingCartError)
    assert excinfo.value.quantity == quantity
    assert str(excinfo.value) == "Invalid quantity: -5. Must be a positive integer."

@pytest.mark.parametrize("quantity", [0, -1, -100, 999999999])
def test_invalid_quantity_error_various_quantities(quantity):
    # Arrange/Act
    with pytest.raises(InvalidQuantityError) as excinfo:
        raise InvalidQuantityError(quantity)
    # Assert
    assert excinfo.value.quantity == quantity
    assert f"Invalid quantity: {quantity}. Must be a positive integer." == str(excinfo.value)

def test_empty_cart_error_message():
    # Arrange/Act
    with pytest.raises(EmptyCartError) as excinfo:
        raise EmptyCartError()
    # Assert
    assert isinstance(excinfo.value, ShoppingCartError)
    assert str(excinfo.value) == "Cannot checkout with an empty cart."

def test_invalid_discount_error_message_and_reason():
    # Arrange
    reason = "Expired code"
    # Act
    with pytest.raises(InvalidDiscountError) as excinfo:
        raise InvalidDiscountError(reason)
    # Assert
    assert isinstance(excinfo.value, ShoppingCartError)
    assert excinfo.value.reason == reason
    assert str(excinfo.value) == f"Invalid discount: {reason}"

@pytest.mark.parametrize("reason", ["", " ", "Invalid format", "TOO-LONG-" + "X"*100])
def test_invalid_discount_error_various_reasons(reason):
    # Arrange/Act
    with pytest.raises(InvalidDiscountError) as excinfo:
        raise InvalidDiscountError(reason)
    # Assert
    assert excinfo.value.reason == reason
    assert str(excinfo.value) == f"Invalid discount: {reason}"

def test_order_not_found_error_message_and_attribute():
    # Arrange
    order_id = "ORDER-001"
    # Act
    with pytest.raises(OrderNotFoundError) as excinfo:
        raise OrderNotFoundError(order_id)
    # Assert
    assert isinstance(excinfo.value, ShoppingCartError)
    assert excinfo.value.order_id == order_id
    assert str(excinfo.value) == f"Order not found: {order_id}"

def test_order_not_found_error_empty_order_id():
    # Arrange
    order_id = ""
    # Act
    with pytest.raises(OrderNotFoundError) as excinfo:
        raise OrderNotFoundError(order_id)
    # Assert
    assert excinfo.value.order_id == ""
    assert str(excinfo.value) == "Order not found: "

def test_all_exceptions_are_subclass_of_shopping_cart_error():
    # Arrange
    exceptions = [
        ProductNotFoundError("x"),
        InsufficientStockError("x", 1, 0),
        InvalidQuantityError(-1),
        EmptyCartError(),
        InvalidDiscountError("bad"),
        OrderNotFoundError("y"),
    ]
    # Act/Assert
    for exc in exceptions:
        assert isinstance(exc, ShoppingCartError)
        assert issubclass(type(exc), ShoppingCartError)
        assert isinstance(exc, Exception)
        assert issubclass(type(exc), Exception)
