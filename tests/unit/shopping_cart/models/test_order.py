import pytest
from datetime import datetime, timedelta
from shopping_cart.models.order import Order, OrderStatus
from shopping_cart.models.cart import CartItem

class DummyCartItem(CartItem):
    def __init__(self, product_id="prod-1", quantity=1, price=10.0):
        self.product_id = product_id
        self.quantity = quantity
        self.price = price

@pytest.fixture
def cart_items():
    return [
        DummyCartItem(product_id="prod-1", quantity=2, price=15.0),
        DummyCartItem(product_id="prod-2", quantity=1, price=25.0),
    ]

def test_order_happy_path(cart_items):
    # Arrange
    order = Order(
        order_id="order-123",
        items=cart_items,
        total=55.0,
        discount_amount=5.0,
        status=OrderStatus.PENDING,
        created_at=datetime(2023, 1, 1, 12, 0, 0),
    )
    # Act & Assert
    assert order.order_id == "order-123"
    assert order.items == cart_items
    assert order.total == 55.0
    assert order.discount_amount == 5.0
    assert order.status == OrderStatus.PENDING
    assert order.created_at == datetime(2023, 1, 1, 12, 0, 0)
    assert order.final_total == 50.0

def test_order_default_values(cart_items, monkeypatch):
    # Arrange
    fake_now = datetime(2022, 12, 31, 23, 59, 59)
    monkeypatch.setattr("shopping_cart.models.order.datetime", type("dt", (), {"utcnow": staticmethod(lambda: fake_now)}))
    order = Order(
        order_id="order-456",
        items=cart_items,
        total=40.0,
    )
    # Act & Assert
    assert order.discount_amount == 0.0
    assert order.status == OrderStatus.PENDING
    assert order.created_at == fake_now

def test_final_total_zero_discount(cart_items):
    # Arrange
    order = Order(
        order_id="order-789",
        items=cart_items,
        total=30.0,
        discount_amount=0.0,
    )
    # Act & Assert
    assert order.final_total == 30.0

def test_final_total_discount_greater_than_total(cart_items):
    # Arrange
    order = Order(
        order_id="order-999",
        items=cart_items,
        total=20.0,
        discount_amount=25.0,
    )
    # Act & Assert
    assert order.final_total == 0.0

def test_final_total_discount_equal_to_total(cart_items):
    # Arrange
    order = Order(
        order_id="order-1000",
        items=cart_items,
        total=20.0,
        discount_amount=20.0,
    )
    # Act & Assert
    assert order.final_total == 0.0

def test_final_total_rounding(cart_items):
    # Arrange
    order = Order(
        order_id="order-2000",
        items=cart_items,
        total=10.005,
        discount_amount=0.0,
    )
    # Act & Assert
    assert order.final_total == 10.01

def test_status_transitions(cart_items):
    # Arrange
    order = Order(
        order_id="order-3000",
        items=cart_items,
        total=100.0,
    )
    # Act & Assert
    assert order.status == OrderStatus.PENDING
    order.confirm()
    assert order.status == OrderStatus.CONFIRMED
    order.ship()
    assert order.status == OrderStatus.SHIPPED
    order.deliver()
    assert order.status == OrderStatus.DELIVERED
    order.cancel()
    assert order.status == OrderStatus.CANCELLED

def test_status_cancel_from_pending(cart_items):
    # Arrange
    order = Order(
        order_id="order-4000",
        items=cart_items,
        total=80.0,
    )
    # Act
    order.cancel()
    # Assert
    assert order.status == OrderStatus.CANCELLED

def test_status_cancel_from_confirmed(cart_items):
    # Arrange
    order = Order(
        order_id="order-5000",
        items=cart_items,
        total=80.0,
    )
    order.confirm()
    # Act
    order.cancel()
    # Assert
    assert order.status == OrderStatus.CANCELLED

def test_status_cancel_from_shipped(cart_items):
    # Arrange
    order = Order(
        order_id="order-6000",
        items=cart_items,
        total=80.0,
    )
    order.confirm()
    order.ship()
    # Act
    order.cancel()
    # Assert
    assert order.status == OrderStatus.CANCELLED

def test_status_cancel_from_delivered(cart_items):
    # Arrange
    order = Order(
        order_id="order-7000",
        items=cart_items,
        total=80.0,
    )
    order.confirm()
    order.ship()
    order.deliver()
    # Act
    order.cancel()
    # Assert
    assert order.status == OrderStatus.CANCELLED

def test_empty_items_list():
    # Arrange
    order = Order(
        order_id="order-8000",
        items=[],
        total=0.0,
    )
    # Act & Assert
    assert order.items == []
    assert order.final_total == 0.0

def test_negative_total_and_discount():
    # Arrange
    order = Order(
        order_id="order-9000",
        items=[],
        total=-10.0,
        discount_amount=-5.0,
    )
    # Act & Assert
    # final_total = max(-10 - (-5), 0) = max(-5, 0) = 0
    assert order.final_total == 0.0

def test_order_status_enum_values():
    # Arrange & Assert
    assert OrderStatus.PENDING.value == "pending"
    assert OrderStatus.CONFIRMED.value == "confirmed"
    assert OrderStatus.SHIPPED.value == "shipped"
    assert OrderStatus.DELIVERED.value == "delivered"
    assert OrderStatus.CANCELLED.value == "cancelled"

def test_order_repr_and_eq(cart_items):
    # Arrange
    order1 = Order(
        order_id="order-10000",
        items=cart_items,
        total=50.0,
        discount_amount=5.0,
        status=OrderStatus.PENDING,
        created_at=datetime(2023, 1, 1, 12, 0, 0),
    )
    order2 = Order(
        order_id="order-10000",
        items=cart_items,
        total=50.0,
        discount_amount=5.0,
        status=OrderStatus.PENDING,
        created_at=datetime(2023, 1, 1, 12, 0, 0),
    )
    # Act & Assert
    assert order1 == order2
    assert "Order" in repr(order1)
    assert "order-10000" in repr(order1)
    assert "OrderStatus.PENDING" in repr(order1)
    assert "2023" in repr(order1)
