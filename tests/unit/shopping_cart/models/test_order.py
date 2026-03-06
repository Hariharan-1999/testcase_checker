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
def sample_items():
    return [
        DummyCartItem(product_id="prod-1", quantity=2, price=15.0),
        DummyCartItem(product_id="prod-2", quantity=1, price=25.0)
    ]

def test_order_happy_path(sample_items, monkeypatch):
    # Arrange
    now = datetime(2023, 1, 1, 12, 0, 0)
    monkeypatch.setattr("shopping_cart.models.order.datetime", type("dt", (), {"utcnow": staticmethod(lambda: now)}))
    order = Order(
        order_id="order-123",
        items=sample_items,
        total=55.0,
        discount_amount=5.0
    )
    # Assert initial state
    assert order.order_id == "order-123"
    assert order.items == sample_items
    assert order.total == 55.0
    assert order.discount_amount == 5.0
    assert order.status == OrderStatus.PENDING
    assert order.created_at == now
    assert order.final_total == 50.0

    # Act & Assert: confirm
    order.confirm()
    assert order.status == OrderStatus.CONFIRMED

    # Act & Assert: ship
    order.ship()
    assert order.status == OrderStatus.SHIPPED

    # Act & Assert: deliver
    order.deliver()
    assert order.status == OrderStatus.DELIVERED

    # Act & Assert: cancel
    order.cancel()
    assert order.status == OrderStatus.CANCELLED

def test_order_final_total_no_discount(sample_items):
    # Arrange
    order = Order(
        order_id="order-456",
        items=sample_items,
        total=40.0,
        discount_amount=0.0
    )
    # Assert
    assert order.final_total == 40.0

def test_order_final_total_discount_exceeds_total(sample_items):
    # Arrange
    order = Order(
        order_id="order-789",
        items=sample_items,
        total=30.0,
        discount_amount=50.0
    )
    # Assert
    assert order.final_total == 0.0

def test_order_final_total_discount_equals_total(sample_items):
    # Arrange
    order = Order(
        order_id="order-101",
        items=sample_items,
        total=25.0,
        discount_amount=25.0
    )
    # Assert
    assert order.final_total == 0.0

def test_order_final_total_rounding(sample_items):
    # Arrange
    order = Order(
        order_id="order-102",
        items=sample_items,
        total=10.005,
        discount_amount=0.0
    )
    # Assert
    assert order.final_total == 10.01

def test_order_status_transitions(sample_items):
    # Arrange
    order = Order(
        order_id="order-103",
        items=sample_items,
        total=100.0
    )
    # Assert initial
    assert order.status == OrderStatus.PENDING

    # Act & Assert: confirm
    order.confirm()
    assert order.status == OrderStatus.CONFIRMED

    # Act & Assert: ship
    order.ship()
    assert order.status == OrderStatus.SHIPPED

    # Act & Assert: deliver
    order.deliver()
    assert order.status == OrderStatus.DELIVERED

    # Act & Assert: cancel
    order.cancel()
    assert order.status == OrderStatus.CANCELLED

def test_order_empty_items():
    # Arrange
    order = Order(
        order_id="order-104",
        items=[],
        total=0.0
    )
    # Assert
    assert order.items == []
    assert order.final_total == 0.0

def test_order_negative_discount(sample_items):
    # Arrange
    order = Order(
        order_id="order-105",
        items=sample_items,
        total=20.0,
        discount_amount=-5.0
    )
    # Assert: negative discount increases total
    assert order.final_total == 25.0

def test_order_negative_total(sample_items):
    # Arrange
    order = Order(
        order_id="order-106",
        items=sample_items,
        total=-10.0,
        discount_amount=0.0
    )
    # Assert: negative total is preserved, but final_total is not forced to zero unless discount applies
    assert order.final_total == -10.0

def test_order_negative_total_and_discount(sample_items):
    # Arrange
    order = Order(
        order_id="order-107",
        items=sample_items,
        total=-10.0,
        discount_amount=-5.0
    )
    # Assert: negative total and negative discount
    assert order.final_total == -5.0

def test_order_created_at_default(monkeypatch, sample_items):
    # Arrange
    fake_now = datetime(2022, 12, 31, 23, 59, 59)
    monkeypatch.setattr("shopping_cart.models.order.datetime", type("dt", (), {"utcnow": staticmethod(lambda: fake_now)}))
    order = Order(
        order_id="order-108",
        items=sample_items,
        total=10.0
    )
    # Assert
    assert order.created_at == fake_now

def test_order_created_at_explicit(sample_items):
    # Arrange
    explicit_time = datetime(2021, 6, 1, 8, 0, 0)
    order = Order(
        order_id="order-109",
        items=sample_items,
        total=10.0,
        created_at=explicit_time
    )
    # Assert
    assert order.created_at == explicit_time

def test_order_status_enum_values():
    # Assert
    assert OrderStatus.PENDING.value == "pending"
    assert OrderStatus.CONFIRMED.value == "confirmed"
    assert OrderStatus.SHIPPED.value == "shipped"
    assert OrderStatus.DELIVERED.value == "delivered"
    assert OrderStatus.CANCELLED.value == "cancelled"

def test_order_repr_and_eq(sample_items):
    # Arrange
    order1 = Order(
        order_id="order-110",
        items=sample_items,
        total=10.0
    )
    order2 = Order(
        order_id="order-110",
        items=sample_items,
        total=10.0
    )
    # Assert: dataclass __eq__ and __repr__
    assert order1 == order2
    assert "Order(order_id='order-110'" in repr(order1)
    assert "Order(order_id='order-110'" in repr(order2)
