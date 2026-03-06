import pytest

from shopping_cart.services.order_service import OrderService
from shopping_cart.services.inventory_service import InventoryService
from shopping_cart.services.discount_service import DiscountService, Discount, DiscountType
from shopping_cart.repositories.order_repository import OrderRepository
from shopping_cart.models.cart import Cart, CartItem
from shopping_cart.models.product import Product
from shopping_cart.models.order import OrderStatus
from shopping_cart.exceptions import (
    EmptyCartError,
    InsufficientStockError,
    InvalidDiscountError,
    OrderNotFoundError,
)
from unittest.mock import MagicMock, patch

@pytest.fixture
def sample_products():
    return [
        Product(product_id="p1", name="Widget", price=10.0, category="gadgets"),
        Product(product_id="p2", name="Gizmo", price=20.0, category="gadgets"),
    ]

@pytest.fixture
def inventory_service(sample_products):
    inv = InventoryService()
    inv.add_stock("p1", 10)
    inv.add_stock("p2", 5)
    return inv

@pytest.fixture
def order_repository():
    return OrderRepository()

@pytest.fixture
def discount_service():
    ds = DiscountService()
    ds.add_discount(Discount(
        code="PERC10",
        discount_type=DiscountType.PERCENTAGE,
        value=10.0,
        min_order_amount=0.0,
        max_discount_amount=5.0
    ))
    ds.add_discount(Discount(
        code="FIXED5",
        discount_type=DiscountType.FIXED_AMOUNT,
        value=5.0,
        min_order_amount=0.0
    ))
    return ds

@pytest.fixture
def cart(sample_products):
    cart = Cart()
    cart.add_item(sample_products[0], 2)  # 2 x Widget @ $10 = $20
    cart.add_item(sample_products[1], 1)  # 1 x Gizmo @ $20 = $20
    return cart

@pytest.fixture
def order_service(order_repository, inventory_service, discount_service):
    return OrderService(order_repository, inventory_service, discount_service)

def test_checkout_happy_path(order_service, cart, order_repository, inventory_service):
    # Arrange
    initial_stock_p1 = inventory_service.get_stock("p1")
    initial_stock_p2 = inventory_service.get_stock("p2")
    # Act
    order = order_service.checkout(cart)
    # Assert
    assert order.order_id
    assert order.status == OrderStatus.CONFIRMED
    assert order.total == 40.0
    assert order.discount_amount == 0.0
    assert order_repository.get(order.order_id) == order
    assert inventory_service.get_stock("p1") == initial_stock_p1 - 2
    assert inventory_service.get_stock("p2") == initial_stock_p2 - 1
    assert cart.is_empty

def test_checkout_with_percentage_discount(order_service, cart, order_repository, inventory_service, discount_service):
    # Arrange
    # Act
    order = order_service.checkout(cart, discount_code="PERC10")
    # Assert
    assert order.discount_amount == 4.0  # 10% of $40 = $4.0, below max_discount_amount
    assert order.final_total == 36.0

def test_checkout_with_fixed_discount(order_service, cart, order_repository, inventory_service, discount_service):
    # Arrange
    # Act
    order = order_service.checkout(cart, discount_code="FIXED5")
    # Assert
    assert order.discount_amount == 5.0
    assert order.final_total == 35.0

def test_checkout_discount_min_order(order_service, cart, discount_service):
    # Arrange
    discount_service.add_discount(Discount(
        code="MIN50",
        discount_type=DiscountType.FIXED_AMOUNT,
        value=10.0,
        min_order_amount=50.0
    ))
    # Act / Assert
    with pytest.raises(InvalidDiscountError):
        order_service.checkout(cart, discount_code="MIN50")

def test_checkout_empty_cart_raises(order_service):
    # Arrange
    empty_cart = Cart()
    # Act / Assert
    with pytest.raises(EmptyCartError):
        order_service.checkout(empty_cart)

def test_checkout_insufficient_stock_rollback(order_service, cart, inventory_service):
    # Arrange
    inventory_service._stock["p1"] = 1  # Only 1 in stock, but cart wants 2
    # Act / Assert
    with pytest.raises(InsufficientStockError):
        order_service.checkout(cart)
    # Stock should be rolled back (no negative stock)
    assert inventory_service.get_stock("p1") == 1

def test_checkout_partial_reservation_rollback(order_service, cart, inventory_service):
    # Arrange
    inventory_service._stock["p1"] = 2  # Enough for p1
    inventory_service._stock["p2"] = 0  # Not enough for p2
    # Act / Assert
    with pytest.raises(InsufficientStockError):
        order_service.checkout(cart)
    # Both stocks should be unchanged (rollback)
    assert inventory_service.get_stock("p1") == 2
    assert inventory_service.get_stock("p2") == 0

def test_cancel_order_releases_stock(order_service, cart, inventory_service, order_repository):
    # Arrange
    order = order_service.checkout(cart)
    inventory_service._stock["p1"] = 5
    inventory_service._stock["p2"] = 2
    # Act
    cancelled = order_service.cancel_order(order.order_id)
    # Assert
    assert cancelled.status == OrderStatus.CANCELLED
    assert inventory_service.get_stock("p1") == 5 + 2  # released 2
    assert inventory_service.get_stock("p2") == 2 + 1  # released 1

def test_cancel_order_idempotent(order_service, cart, inventory_service):
    # Arrange
    order = order_service.checkout(cart)
    order_service.cancel_order(order.order_id)
    # Act
    cancelled_again = order_service.cancel_order(order.order_id)
    # Assert
    assert cancelled_again.status == OrderStatus.CANCELLED

def test_get_order_success(order_service, cart):
    # Arrange
    order = order_service.checkout(cart)
    # Act
    fetched = order_service.get_order(order.order_id)
    # Assert
    assert fetched.order_id == order.order_id

def test_get_order_not_found(order_service):
    # Act / Assert
    with pytest.raises(OrderNotFoundError):
        order_service.get_order("nonexistent")

def test_list_orders(order_service, cart):
    # Arrange
    order1 = order_service.checkout(cart)
    # Add another order
    cart2 = Cart()
    cart2.add_item(Product(product_id="p3", name="Thing", price=5.0), 3)
    order_service._inventory.add_stock("p3", 10)
    order2 = order_service.checkout(cart2)
    # Act
    orders = order_service.list_orders()
    # Assert
    assert len(orders) == 2
    assert {o.order_id for o in orders} == {order1.order_id, order2.order_id}

def test_checkout_discount_code_not_found(order_service, cart):
    # Act / Assert
    with pytest.raises(InvalidDiscountError):
        order_service.checkout(cart, discount_code="NOPE")

def test_checkout_discount_negative_value(order_service, cart, discount_service):
    # Arrange
    with pytest.raises(InvalidDiscountError):
        discount_service.add_discount(Discount(
            code="NEG",
            discount_type=DiscountType.FIXED_AMOUNT,
            value=-5.0
        ))
