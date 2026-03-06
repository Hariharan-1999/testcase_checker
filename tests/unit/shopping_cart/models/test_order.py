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
        DummyCartItem(product_id="prod-2", quantity=1, price=25.0),
    ]

def test_order_initialization_defaults(sample_items):
    order = Order(order_id="order-123", items=sample_items, total=55.0)
    assert order.order_id == "order-123"
    assert order.items == sample_items
    assert order.total == 55.0
    assert order.discount_amount == 0.0
    assert order.status == OrderStatus.PENDING
    assert isinstance(order.created_at, datetime)

def test_order_initialization_with_all_fields(sample_items):
    dt = datetime(2023, 1, 1, 12, 0, 0)
    order = Order(
        order_id="order-456",
        items=sample_items,
        total=100.0,
        discount_amount=10.0,
        status=OrderStatus.CONFIRMED,
        created_at=dt,
    )
    assert order.discount_amount == 10.0
    assert order.status == OrderStatus.CONFIRMED
    assert order.created_at == dt

def test_final_total_no_discount(sample_items):
    order = Order(order_id="order-789", items=sample_items, total=40.0)
    assert order.final_total == 40.0

def test_final_total_with_discount(sample_items):
    order = Order(order_id="order-101", items=sample_items, total=50.0, discount_amount=15.0)
    assert order.final_total == 35.0

def test_final_total_discount_equals_total(sample_items):
    order = Order(order_id="order-102", items=sample_items, total=20.0, discount_amount=20.0)
    assert order.final_total == 0.0

def test_final_total_discount_exceeds_total(sample_items):
    order = Order(order_id="order-103", items=sample_items, total=10.0, discount_amount=15.0)
    assert order.final_total == 0.0

def test_final_total_rounding(sample_items):
    order = Order(order_id="order-104", items=sample_items, total=10.005, discount_amount=0.0)
    assert order.final_total == 10.01
    order2 = Order(order_id="order-105", items=sample_items, total=10.004, discount_amount=0.0)
    assert order2.final_total == 10.0

def test_confirm_changes_status(sample_items):
    order = Order(order_id="order-201", items=sample_items, total=30.0)
    order.confirm()
    assert order.status == OrderStatus.CONFIRMED

def test_ship_changes_status(sample_items):
    order = Order(order_id="order-202", items=sample_items, total=30.0)
    order.ship()
    assert order.status == OrderStatus.SHIPPED

def test_deliver_changes_status(sample_items):
    order = Order(order_id="order-203", items=sample_items, total=30.0)
    order.deliver()
    assert order.status == OrderStatus.DELIVERED

def test_cancel_changes_status(sample_items):
    order = Order(order_id="order-204", items=sample_items, total=30.0)
    order.cancel()
    assert order.status == OrderStatus.CANCELLED

def test_status_transitions_are_independent(sample_items):
    order = Order(order_id="order-205", items=sample_items, total=30.0)
    order.confirm()
    assert order.status == OrderStatus.CONFIRMED
    order.ship()
    assert order.status == OrderStatus.SHIPPED
    order.deliver()
    assert order.status == OrderStatus.DELIVERED
    order.cancel()
    assert order.status == OrderStatus.CANCELLED

def test_order_with_empty_items():
    order = Order(order_id="order-301", items=[], total=0.0)
    assert order.items == []
    assert order.total == 0.0
    assert order.final_total == 0.0

def test_order_status_enum_values():
    assert OrderStatus.PENDING.value == "pending"
    assert OrderStatus.CONFIRMED.value == "confirmed"
    assert OrderStatus.SHIPPED.value == "shipped"
    assert OrderStatus.DELIVERED.value == "delivered"
    assert OrderStatus.CANCELLED.value == "cancelled"

def test_order_created_at_is_utcnow(monkeypatch, sample_items):
    fake_now = datetime(2022, 12, 31, 23, 59, 59)
    monkeypatch.setattr("shopping_cart.models.order.datetime", type("dt", (), {"utcnow": staticmethod(lambda: fake_now)}))
    order = Order(order_id="order-401", items=sample_items, total=10.0)
    assert order.created_at == fake_now

def test_order_repr_and_eq(sample_items):
    order1 = Order(order_id="order-501", items=sample_items, total=10.0)
    order2 = Order(order_id="order-501", items=sample_items, total=10.0)
    assert order1 == order2
    assert repr(order1).startswith("Order(")
    assert "order_id='order-501'" in repr(order1)
    assert "total=10.0" in repr(order1)
    assert "status=<OrderStatus.PENDING:" in repr(order1)
