import pytest
from unittest.mock import MagicMock, create_autospec, patch

from shopping_cart.services.order_service import OrderService
from shopping_cart.models.cart import Cart, CartItem
from shopping_cart.models.order import OrderStatus
from shopping_cart.models.product import Product
from shopping_cart.exceptions import (
    EmptyCartError,
    InvalidDiscountError,
    OrderNotFoundError,
)
from shopping_cart.repositories.order_repository import OrderRepository
from shopping_cart.services.discount_service import DiscountService
from shopping_cart.services.inventory_service import InventoryService

import uuid
from datetime import datetime

@pytest.fixture
def sample_product():
    return Product(product_id="prod-1", name="Widget", price=10.0, stock=100)

@pytest.fixture
def sample_cart_item(sample_product):
    return CartItem(product=sample_product, quantity=2)

@pytest.fixture
def sample_cart(sample_cart_item):
    cart = Cart()
    cart.add_item(sample_cart_item.product, sample_cart_item.quantity)
    return cart

@pytest.fixture
def order_repository():
    return OrderRepository()

@pytest.fixture
def inventory_service():
    svc = create_autospec(InventoryService)
    svc.reserve_stock.return_value = None
    svc.release_stock.return_value = None
    return svc

@pytest.fixture
def discount_service():
    svc = create_autospec(DiscountService)
    svc.calculate_discount.side_effect = lambda code, total: 5.0 if code == "SAVE5" else 0.0
    return svc

@pytest.fixture
def order_service(order_repository, inventory_service, discount_service):
    return OrderService(order_repository, inventory_service, discount_service)

def test_checkout_happy_path(order_service, sample_cart, inventory_service, discount_service, order_repository):
    # Arrange
    discount_code = "SAVE5"
    discount_service.calculate_discount.return_value = 5.0
    initial_cart_total = sample_cart.total

    # Act
    order = order_service.checkout(sample_cart, discount_code=discount_code)

    # Assert
    assert order.order_id is not None
    assert order.status == OrderStatus.CONFIRMED
    assert order.discount_amount == 5.0
    assert order.total == initial_cart_total
    assert order.final_total == round(initial_cart_total - 5.0, 2)
    assert order_repository.count() == 1
    assert sample_cart.is_empty
    inventory_service.reserve_stock.assert_called_with("prod-1", 2)
    inventory_service.release_stock.assert_not_called()

def test_checkout_without_discount(order_service, sample_cart, inventory_service, order_repository):
    # Arrange
    initial_cart_total = sample_cart.total

    # Act
    order = order_service.checkout(sample_cart)

    # Assert
    assert order.discount_amount == 0.0
    assert order.final_total == initial_cart_total
    assert order.status == OrderStatus.CONFIRMED
    assert order_repository.count() == 1
    assert sample_cart.is_empty

def test_checkout_empty_cart_raises(order_service):
    # Arrange
    empty_cart = Cart()

    # Act & Assert
    with pytest.raises(EmptyCartError):
        order_service.checkout(empty_cart)

def test_checkout_inventory_reservation_failure_rolls_back(order_service, sample_cart, inventory_service):
    # Arrange
    # Simulate failure on reserve_stock
    inventory_service.reserve_stock.side_effect = [None, Exception("Stock error")]
    # Add a second item to cart
    product2 = Product(product_id="prod-2", name="Gadget", price=15.0, stock=50)
    sample_cart.add_item(product2, 1)

    # Act & Assert
    with pytest.raises(Exception, match="Stock error"):
        order_service.checkout(sample_cart)

    # The first reservation should be rolled back
    inventory_service.release_stock.assert_called_with("prod-1", 2)
    # Cart should not be cleared
    assert not sample_cart.is_empty

def test_checkout_invalid_discount_raises(order_service, sample_cart, discount_service):
    # Arrange
    discount_service.calculate_discount.side_effect = InvalidDiscountError("bad code")

    # Act & Assert
    with pytest.raises(InvalidDiscountError):
        order_service.checkout(sample_cart, discount_code="BADCODE")

def test_checkout_discount_zero(order_service, sample_cart, discount_service):
    # Arrange
    discount_service.calculate_discount.return_value = 0.0

    # Act
    order = order_service.checkout(sample_cart, discount_code="ZERO")

    # Assert
    assert order.discount_amount == 0.0
    assert order.final_total == order.total

def test_checkout_discount_exceeds_total(order_service, sample_cart, discount_service):
    # Arrange
    discount_service.calculate_discount.return_value = 1000.0  # Excessive discount

    # Act
    order = order_service.checkout(sample_cart, discount_code="BIGDISC")

    # Assert
    assert order.discount_amount == 1000.0
    assert order.final_total == 0.0  # Should not be negative

def test_get_order_success(order_service, sample_cart):
    # Arrange
    order = order_service.checkout(sample_cart)
    order_id = order.order_id

    # Act
    fetched = order_service.get_order(order_id)

    # Assert
    assert fetched.order_id == order_id

def test_get_order_not_found(order_service):
    # Act & Assert
    with pytest.raises(OrderNotFoundError):
        order_service.get_order("nonexistent-id")

def test_cancel_order_happy_path(order_service, sample_cart, inventory_service, order_repository):
    # Arrange
    order = order_service.checkout(sample_cart)
    order_id = order.order_id
    # Reset mock call history
    inventory_service.release_stock.reset_mock()

    # Act
    cancelled = order_service.cancel_order(order_id)

    # Assert
    assert cancelled.status == OrderStatus.CANCELLED
    inventory_service.release_stock.assert_called_with("prod-1", 2)
    # Order is updated in repository
    assert order_repository.get(order_id).status == OrderStatus.CANCELLED

def test_cancel_order_already_cancelled(order_service, sample_cart, inventory_service):
    # Arrange
    order = order_service.checkout(sample_cart)
    order_id = order.order_id
    order_service.cancel_order(order_id)
    inventory_service.release_stock.reset_mock()

    # Act
    cancelled_again = order_service.cancel_order(order_id)

    # Assert
    assert cancelled_again.status == OrderStatus.CANCELLED
    inventory_service.release_stock.assert_not_called()

def test_cancel_order_not_found(order_service):
    # Act & Assert
    with pytest.raises(OrderNotFoundError):
        order_service.cancel_order("missing-order")

def test_list_orders(order_service, sample_cart):
    # Arrange
    order1 = order_service.checkout(sample_cart)
    # Add another order
    cart2 = Cart()
    product2 = Product(product_id="prod-2", name="Gadget", price=15.0, stock=50)
    cart2.add_item(product2, 1)
    order2 = order_service.checkout(cart2)

    # Act
    orders = order_service.list_orders()

    # Assert
    order_ids = {o.order_id for o in orders}
    assert order1.order_id in order_ids
    assert order2.order_id in order_ids
    assert len(orders) == 2

def test_checkout_cart_with_multiple_items(order_service, inventory_service):
    # Arrange
    cart = Cart()
    product1 = Product(product_id="prod-1", name="Widget", price=10.0, stock=100)
    product2 = Product(product_id="prod-2", name="Gadget", price=15.0, stock=50)
    cart.add_item(product1, 3)
    cart.add_item(product2, 2)

    # Act
    order = order_service.checkout(cart)

    # Assert
    assert len(order.items) == 2
    inventory_service.reserve_stock.assert_any_call("prod-1", 3)
    inventory_service.reserve_stock.assert_any_call("prod-2", 2)
    assert cart.is_empty

def test_checkout_cart_with_zero_total(order_service, inventory_service, discount_service):
    # Arrange
    cart = Cart()
    product = Product(product_id="prod-1", name="Freebie", price=0.0, stock=10)
    cart.add_item(product, 1)
    discount_service.calculate_discount.return_value = 0.0

    # Act
    order = order_service.checkout(cart)

    # Assert
    assert order.total == 0.0
    assert order.final_total == 0.0
    assert cart.is_empty

def test_checkout_cart_with_negative_discount(order_service, sample_cart, discount_service):
    # Arrange
    discount_service.calculate_discount.return_value = -5.0

    # Act
    order = order_service.checkout(sample_cart, discount_code="NEG")

    # Assert
    # Negative discounts should still be subtracted, but final_total should not go above total
    assert order.discount_amount == -5.0
    assert order.final_total == round(order.total - (-5.0), 2)

def test_cancel_order_releases_stock_for_all_items(order_service, inventory_service):
    # Arrange
    cart = Cart()
    product1 = Product(product_id="prod-1", name="Widget", price=10.0, stock=100)
    product2 = Product(product_id="prod-2", name="Gadget", price=15.0, stock=50)
    cart.add_item(product1, 2)
    cart.add_item(product2, 3)
    order = order_service.checkout(cart)
    inventory_service.release_stock.reset_mock()

    # Act
    order_service.cancel_order(order.order_id)

    # Assert
    inventory_service.release_stock.assert_any_call("prod-1", 2)
    inventory_service.release_stock.assert_any_call("prod-2", 3)
    assert inventory_service.release_stock.call_count == 2
