import pytest
from unittest.mock import MagicMock, patch

from shopping_cart.services.order_service import OrderService
from shopping_cart.models.cart import Cart, CartItem
from shopping_cart.models.order import OrderStatus
from shopping_cart.exceptions import (
    EmptyCartError,
    InvalidDiscountError,
    OrderNotFoundError,
)
from shopping_cart.models.product import Product

@pytest.fixture
def sample_product():
    return Product(product_id="prod-1", name="Widget", price=10.0, stock=100)

@pytest.fixture
def sample_cart(sample_product):
    cart = Cart()
    cart.add_item(sample_product, 2)
    return cart

@pytest.fixture
def empty_cart():
    return Cart()

@pytest.fixture
def mock_inventory_service():
    svc = MagicMock()
    svc.reserve_stock = MagicMock()
    svc.release_stock = MagicMock()
    return svc

@pytest.fixture
def mock_discount_service():
    svc = MagicMock()
    svc.calculate_discount = MagicMock(return_value=0.0)
    return svc

@pytest.fixture
def mock_order_repository():
    class DummyOrderRepo:
        def __init__(self):
            self._orders = {}
        def save(self, order):
            self._orders[order.order_id] = order
            return order
        def get(self, order_id):
            if order_id not in self._orders:
                raise OrderNotFoundError(order_id)
            return self._orders[order_id]
        def get_all(self):
            return list(self._orders.values())
        def delete(self, order_id):
            if order_id not in self._orders:
                raise OrderNotFoundError(order_id)
            del self._orders[order_id]
        def count(self):
            return len(self._orders)
        def clear(self):
            self._orders.clear()
    return DummyOrderRepo()

@pytest.fixture
def order_service(mock_order_repository, mock_inventory_service, mock_discount_service):
    return OrderService(
        order_repository=mock_order_repository,
        inventory_service=mock_inventory_service,
        discount_service=mock_discount_service,
    )

def test_checkout_happy_path(order_service, sample_cart, mock_inventory_service, mock_discount_service, mock_order_repository):
    # Arrange
    mock_discount_service.calculate_discount.return_value = 5.0
    cart = sample_cart
    total = cart.total

    # Act
    order = order_service.checkout(cart, discount_code="SAVE5")

    # Assert
    assert order.total == total
    assert order.discount_amount == 5.0
    assert order.status == OrderStatus.CONFIRMED
    assert order.final_total == round(total - 5.0, 2)
    assert mock_inventory_service.reserve_stock.call_count == len(cart.items)
    assert mock_discount_service.calculate_discount.called
    assert cart.is_empty
    # Order is persisted
    assert mock_order_repository.get(order.order_id) == order

def test_checkout_without_discount(order_service, sample_cart, mock_inventory_service, mock_order_repository):
    # Arrange
    cart = sample_cart
    total = cart.total

    # Act
    order = order_service.checkout(cart)

    # Assert
    assert order.discount_amount == 0.0
    assert order.final_total == total
    assert order.status == OrderStatus.CONFIRMED
    assert cart.is_empty
    assert mock_order_repository.get(order.order_id) == order

def test_checkout_empty_cart_raises(order_service, empty_cart):
    # Arrange/Act/Assert
    with pytest.raises(EmptyCartError):
        order_service.checkout(empty_cart)

def test_checkout_inventory_reservation_failure_rolls_back(order_service, sample_cart, mock_inventory_service):
    # Arrange
    # Simulate failure on second item reservation
    def reserve_side_effect(product_id, quantity):
        if mock_inventory_service.reserve_stock.call_count == 1:
            raise Exception("Inventory error")
    mock_inventory_service.reserve_stock.side_effect = reserve_side_effect

    # Add a second item to cart
    product2 = Product(product_id="prod-2", name="Gadget", price=20.0, stock=50)
    sample_cart.add_item(product2, 1)

    # Act/Assert
    with pytest.raises(Exception, match="Inventory error"):
        order_service.checkout(sample_cart)

    # Assert rollback: release_stock called for first item only
    assert mock_inventory_service.release_stock.call_count == 1
    args, kwargs = mock_inventory_service.release_stock.call_args
    assert args[0] == "prod-1"
    assert args[1] == 2

def test_checkout_invalid_discount_propagates(order_service, sample_cart, mock_discount_service):
    # Arrange
    mock_discount_service.calculate_discount.side_effect = InvalidDiscountError("bad code")

    # Act/Assert
    with pytest.raises(InvalidDiscountError):
        order_service.checkout(sample_cart, discount_code="BADCODE")

def test_cancel_order_happy_path(order_service, sample_cart, mock_inventory_service, mock_order_repository):
    # Arrange
    order = order_service.checkout(sample_cart)
    order_id = order.order_id
    # Confirm order is in repo
    assert mock_order_repository.get(order_id).status == OrderStatus.CONFIRMED

    # Act
    cancelled_order = order_service.cancel_order(order_id)

    # Assert
    assert cancelled_order.status == OrderStatus.CANCELLED
    # Stock released for each item
    for item in cancelled_order.items:
        mock_inventory_service.release_stock.assert_any_call(item.product.product_id, item.quantity)
    # Order status updated in repo
    assert mock_order_repository.get(order_id).status == OrderStatus.CANCELLED

def test_cancel_order_already_cancelled(order_service, sample_cart, mock_inventory_service, mock_order_repository):
    # Arrange
    order = order_service.checkout(sample_cart)
    order_id = order.order_id
    # Cancel once
    order_service.cancel_order(order_id)
    # Reset mock to check no further release_stock calls
    mock_inventory_service.release_stock.reset_mock()

    # Act
    cancelled_order = order_service.cancel_order(order_id)

    # Assert
    assert cancelled_order.status == OrderStatus.CANCELLED
    mock_inventory_service.release_stock.assert_not_called()

def test_cancel_order_not_found(order_service):
    # Arrange/Act/Assert
    with pytest.raises(OrderNotFoundError):
        order_service.cancel_order("nonexistent-order-id")

def test_get_order_found(order_service, sample_cart):
    # Arrange
    order = order_service.checkout(sample_cart)
    # Act
    fetched = order_service.get_order(order.order_id)
    # Assert
    assert fetched.order_id == order.order_id

def test_get_order_not_found(order_service):
    # Arrange/Act/Assert
    with pytest.raises(OrderNotFoundError):
        order_service.get_order("missing-order")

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

def test_checkout_discount_boundary(order_service, sample_cart, mock_discount_service):
    # Arrange
    # Discount exactly equals cart total
    mock_discount_service.calculate_discount.return_value = sample_cart.total
    # Act
    order = order_service.checkout(sample_cart, discount_code="FREE")
    # Assert
    assert order.final_total == 0.0

def test_checkout_discount_exceeds_total(order_service, sample_cart, mock_discount_service):
    # Arrange
    mock_discount_service.calculate_discount.return_value = sample_cart.total + 100
    # Act
    order = order_service.checkout(sample_cart, discount_code="OVER")
    # Assert
    assert order.final_total == 0.0

def test_checkout_multiple_items_inventory_reservation(order_service, mock_inventory_service, mock_discount_service, mock_order_repository):
    # Arrange
    product1 = Product(product_id="prod-1", name="Widget", price=10.0, stock=100)
    product2 = Product(product_id="prod-2", name="Gadget", price=20.0, stock=50)
    cart = Cart()
    cart.add_item(product1, 1)
    cart.add_item(product2, 3)
    # Act
    order = order_service.checkout(cart)
    # Assert
    mock_inventory_service.reserve_stock.assert_any_call("prod-1", 1)
    mock_inventory_service.reserve_stock.assert_any_call("prod-2", 3)
    assert order.total == 10.0 + 20.0 * 3
    assert order.status == OrderStatus.CONFIRMED
    assert cart.is_empty

def test_checkout_cart_cleared_on_success(order_service, sample_cart):
    # Arrange
    cart = sample_cart
    # Act
    order = order_service.checkout(cart)
    # Assert
    assert cart.is_empty

def test_checkout_cart_not_cleared_on_failure(order_service, sample_cart, mock_inventory_service):
    # Arrange
    mock_inventory_service.reserve_stock.side_effect = Exception("fail")
    cart = sample_cart
    # Act
    with pytest.raises(Exception):
        order_service.checkout(cart)
    # Assert
    assert not cart.is_empty
