import pytest
from unittest.mock import patch, MagicMock
from datetime import datetime, timedelta

from shopping_cart.models.order import Order, OrderStatus
from shopping_cart.models.cart import CartItem

@pytest.fixture
def sample_cart_items():
    return [
        CartItem(product_id="prod-1", quantity=2, price=10.0),
        CartItem(product_id="prod-2", quantity=1, price=20.0),
    ]

@pytest.fixture
def order(sample_cart_items):
    return Order(
        order_id="order-123",
        items=sample_cart_items,
        total=40.0,
        discount_amount=5.0,
        status=OrderStatus.PENDING,
        created_at=datetime(2024, 1, 1, 12, 0, 0),
    )

def test_order_initialization_defaults(sample_cart_items):
    # Arrange
    with patch("shopping_cart.models.order.datetime") as mock_datetime:
        mock_datetime.utcnow.return_value = datetime(2024, 1, 1, 12, 0, 0)
        # Act
        order = Order(
            order_id="order-abc",
            items=sample_cart_items,
            total=30.0,
        )
    # Assert
    assert order.order_id == "order-abc"
    assert order.items == sample_cart_items
    assert order.total == 30.0
    assert order.discount_amount == 0.0
    assert order.status == OrderStatus.PENDING
    assert order.created_at == datetime(2024, 1, 1, 12, 0, 0)

def test_final_total_happy_path(order):
    # Arrange/Act
    result = order.final_total
    # Assert
    assert result == 35.0

def test_final_total_discount_exceeds_total(sample_cart_items):
    # Arrange
    order = Order(
        order_id="order-xyz",
        items=sample_cart_items,
        total=20.0,
        discount_amount=25.0,
    )
    # Act
    result = order.final_total
    # Assert
    assert result == 0.0

def test_final_total_discount_equals_total(sample_cart_items):
    # Arrange
    order = Order(
        order_id="order-eq",
        items=sample_cart_items,
        total=15.0,
        discount_amount=15.0,
    )
    # Act
    result = order.final_total
    # Assert
    assert result == 0.0

def test_final_total_rounding(sample_cart_items):
    # Arrange
    order = Order(
        order_id="order-round",
        items=sample_cart_items,
        total=10.005,
        discount_amount=0.0,
    )
    # Act
    result = order.final_total
    # Assert
    assert result == 10.01

def test_final_total_negative_discount(sample_cart_items):
    # Arrange
    order = Order(
        order_id="order-neg",
        items=sample_cart_items,
        total=20.0,
        discount_amount=-5.0,
    )
    # Act
    result = order.final_total
    # Assert
    assert result == 25.0

def test_confirm_changes_status(order):
    # Arrange
    order.status = OrderStatus.PENDING
    # Act
    order.confirm()
    # Assert
    assert order.status == OrderStatus.CONFIRMED

def test_ship_changes_status(order):
    # Arrange
    order.status = OrderStatus.CONFIRMED
    # Act
    order.ship()
    # Assert
    assert order.status == OrderStatus.SHIPPED

def test_deliver_changes_status(order):
    # Arrange
    order.status = OrderStatus.SHIPPED
    # Act
    order.deliver()
    # Assert
    assert order.status == OrderStatus.DELIVERED

def test_cancel_changes_status(order):
    # Arrange
    order.status = OrderStatus.PENDING
    # Act
    order.cancel()
    # Assert
    assert order.status == OrderStatus.CANCELLED

def test_status_transitions_all_paths(order):
    # Arrange/Act/Assert
    order.confirm()
    assert order.status == OrderStatus.CONFIRMED
    order.ship()
    assert order.status == OrderStatus.SHIPPED
    order.deliver()
    assert order.status == OrderStatus.DELIVERED
    order.cancel()
    assert order.status == OrderStatus.CANCELLED

def test_order_with_empty_items():
    # Arrange
    order = Order(
        order_id="order-empty",
        items=[],
        total=0.0,
    )
    # Act/Assert
    assert order.items == []
    assert order.final_total == 0.0

def test_order_with_zero_total_and_discount():
    # Arrange
    order = Order(
        order_id="order-zero",
        items=[],
        total=0.0,
        discount_amount=0.0,
    )
    # Act/Assert
    assert order.final_total == 0.0

def test_order_with_large_total_and_discount(sample_cart_items):
    # Arrange
    order = Order(
        order_id="order-large",
        items=sample_cart_items,
        total=1e9,
        discount_amount=1e8,
    )
    # Act
    result = order.final_total
    # Assert
    assert result == 900000000.0

def test_order_repr_and_eq(order, sample_cart_items):
    # Arrange
    order2 = Order(
        order_id="order-123",
        items=sample_cart_items,
        total=40.0,
        discount_amount=5.0,
        status=OrderStatus.PENDING,
        created_at=datetime(2024, 1, 1, 12, 0, 0),
    )
    # Act/Assert
    assert order == order2
    assert "Order" in repr(order)

def test_order_status_enum_values():
    # Arrange/Act/Assert
    assert OrderStatus.PENDING.value == "pending"
    assert OrderStatus.CONFIRMED.value == "confirmed"
    assert OrderStatus.SHIPPED.value == "shipped"
    assert OrderStatus.DELIVERED.value == "delivered"
    assert OrderStatus.CANCELLED.value == "cancelled"

def test_order_created_at_default_now(sample_cart_items):
    # Arrange
    fake_now = datetime(2023, 12, 31, 23, 59, 59)
    with patch("shopping_cart.models.order.datetime") as mock_datetime:
        mock_datetime.utcnow.return_value = fake_now
        # Act
        order = Order(
            order_id="order-now",
            items=sample_cart_items,
            total=10.0,
        )
    # Assert
    assert order.created_at == fake_now

def test_order_with_negative_total(sample_cart_items):
    # Arrange
    order = Order(
        order_id="order-neg-total",
        items=sample_cart_items,
        total=-10.0,
        discount_amount=0.0,
    )
    # Act
    result = order.final_total
    # Assert
    assert result == 0.0

def test_order_with_negative_total_and_discount(sample_cart_items):
    # Arrange
    order = Order(
        order_id="order-neg-both",
        items=sample_cart_items,
        total=-10.0,
        discount_amount=-5.0,
    )
    # Act
    result = order.final_total
    # Assert
    assert result == 0.0

def test_order_status_set_directly(order):
    # Arrange/Act
    order.status = OrderStatus.SHIPPED
    # Assert
    assert order.status == OrderStatus.SHIPPED

def test_order_with_fractional_discount(sample_cart_items):
    # Arrange
    order = Order(
        order_id="order-fractional",
        items=sample_cart_items,
        total=10.0,
        discount_amount=0.015,
    )
    # Act
    result = order.final_total
    # Assert
    assert result == 9.98
