import pytest
from unittest.mock import MagicMock, create_autospec, patch

from shopping_cart.services.order_service import OrderService
from shopping_cart.models.order import OrderStatus, Order
from shopping_cart.models.cart import Cart, CartItem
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
def empty_cart():
    return Cart()


@pytest.fixture
def order_repository():
    return OrderRepository()


@pytest.fixture
def inventory_service():
    mock = create_autospec(InventoryService)
    # By default, reserve_stock and release_stock succeed
    mock.reserve_stock.side_effect = None
    mock.release_stock.side_effect = None
    return mock


@pytest.fixture
def discount_service():
    mock = create_autospec(DiscountService)
    mock.calculate_discount.side_effect = lambda code, total: 5.0 if code == "SAVE5" else 0.0
    return mock


@pytest.fixture
def order_service(order_repository, inventory_service, discount_service):
    return OrderService(order_repository, inventory_service, discount_service)


def test_checkout_happy_path(order_service, sample_cart, inventory_service, discount_service, order_repository):
    # Arrange
    discount_code = "SAVE5"
    discount_service.calculate_discount.return_value = 5.0
    cart_total = sample_cart.total

    # Act
    order = order_service.checkout(sample_cart, discount_code=discount_code)

    # Assert
    assert order.order_id is not None
    assert order.status == OrderStatus.CONFIRMED
    assert order.discount_amount == 5.0
    assert order.total == cart_total
    assert order.final_total == round(cart_total - 5.0, 2)
    assert order_repository.count() == 1
    assert sample_cart.is_empty
    inventory_service.reserve_stock.assert_called_with("prod-1", 2)
    inventory_service.release_stock.assert_not_called()


def test_checkout_without_discount(order_service, sample_cart, inventory_service, order_repository):
    # Arrange
    cart_total = sample_cart.total

    # Act
    order = order_service.checkout(sample_cart)

    # Assert
    assert order.discount_amount == 0.0
    assert order.final_total == cart_total
    assert order_repository.count() == 1
    assert sample_cart.is_empty
    inventory_service.reserve_stock.assert_called_with("prod-1", 2)
    inventory_service.release_stock.assert_not_called()


def test_checkout_empty_cart_raises(order_service, empty_cart):
    # Act & Assert
    with pytest.raises(EmptyCartError):
        order_service.checkout(empty_cart)


def test_checkout_inventory_reservation_failure_rolls_back(order_service, sample_cart, inventory_service):
    # Arrange
    # Simulate failure on reserve_stock
    inventory_service.reserve_stock.side_effect = Exception("Stock reservation failed")

    # Act & Assert
    with pytest.raises(Exception, match="Stock reservation failed"):
        order_service.checkout(sample_cart)

    # Should have attempted to rollback reservation for any reserved items (none in this case)
    inventory_service.release_stock.assert_not_called()


def test_checkout_partial_reservation_rollback(order_service, sample_cart, inventory_service):
    # Arrange
    # Add a second item to cart
    product2 = Product(product_id="prod-2", name="Gadget", price=20.0, stock=50)
    sample_cart.add_item(product2, 1)
    # Simulate failure on second reserve_stock call
    def reserve_side_effect(product_id, quantity):
        if product_id == "prod-2":
            raise Exception("Stock reservation failed")
    inventory_service.reserve_stock.side_effect = reserve_side_effect

    # Act & Assert
    with pytest.raises(Exception, match="Stock reservation failed"):
        order_service.checkout(sample_cart)

    # Should have rolled back first reservation
    inventory_service.release_stock.assert_called_once_with("prod-1", 2)


def test_checkout_invalid_discount_raises(order_service, sample_cart, discount_service):
    # Arrange
    discount_service.calculate_discount.side_effect = InvalidDiscountError("bad code")

    # Act & Assert
    with pytest.raises(InvalidDiscountError):
        order_service.checkout(sample_cart, discount_code="BADCODE")


def test_get_order_success(order_service, sample_cart):
    # Arrange
    order = order_service.checkout(sample_cart)
    order_id = order.order_id

    # Act
    fetched = order_service.get_order(order_id)

    # Assert
    assert fetched.order_id == order_id
    assert fetched.status == OrderStatus.CONFIRMED


def test_get_order_not_found_raises(order_service):
    # Act & Assert
    with pytest.raises(OrderNotFoundError):
        order_service.get_order(str(uuid.uuid4()))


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
    # Stock released for each item
    inventory_service.release_stock.assert_called_once_with("prod-1", 2)
    # Order is updated in repository
    assert order_repository.get(order_id).status == OrderStatus.CANCELLED


def test_cancel_order_already_cancelled(order_service, sample_cart, inventory_service):
    # Arrange
    order = order_service.checkout(sample_cart)
    order_id = order.order_id
    # Cancel once
    order_service.cancel_order(order_id)
    inventory_service.release_stock.reset_mock()

    # Act
    cancelled = order_service.cancel_order(order_id)

    # Assert
    assert cancelled.status == OrderStatus.CANCELLED
    # No additional stock release
    inventory_service.release_stock.assert_not_called()


def test_cancel_order_not_found_raises(order_service):
    # Act & Assert
    with pytest.raises(OrderNotFoundError):
        order_service.cancel_order(str(uuid.uuid4()))


def test_list_orders(order_service, sample_cart):
    # Arrange
    order1 = order_service.checkout(sample_cart)
    # Add another order
    product2 = Product(product_id="prod-2", name="Gadget", price=20.0, stock=50)
    cart2 = Cart()
    cart2.add_item(product2, 1)
    order2 = order_service.checkout(cart2)

    # Act
    orders = order_service.list_orders()

    # Assert
    order_ids = {o.order_id for o in orders}
    assert order1.order_id in order_ids
    assert order2.order_id in order_ids
    assert len(orders) == 2


def test_checkout_discount_greater_than_total(order_service, sample_cart, discount_service):
    # Arrange
    discount_service.calculate_discount.return_value = 100.0  # Greater than cart total

    # Act
    order = order_service.checkout(sample_cart, discount_code="BIGDISCOUNT")

    # Assert
    assert order.final_total == 0.0
    assert order.discount_amount == 100.0


def test_checkout_discount_zero(order_service, sample_cart, discount_service):
    # Arrange
    discount_service.calculate_discount.return_value = 0.0

    # Act
    order = order_service.checkout(sample_cart, discount_code="ZERO")

    # Assert
    assert order.final_total == order.total
    assert order.discount_amount == 0.0


def test_checkout_cart_with_multiple_items(order_service, inventory_service):
    # Arrange
    product1 = Product(product_id="prod-1", name="Widget", price=10.0, stock=100)
    product2 = Product(product_id="prod-2", name="Gadget", price=20.0, stock=50)
    cart = Cart()
    cart.add_item(product1, 2)
    cart.add_item(product2, 3)

    # Act
    order = order_service.checkout(cart)

    # Assert
    assert len(order.items) == 2
    inventory_service.reserve_stock.assert_any_call("prod-1", 2)
    inventory_service.reserve_stock.assert_any_call("prod-2", 3)
    assert cart.is_empty
