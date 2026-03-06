import pytest
from unittest.mock import MagicMock, patch, call

from shopping_cart.services.order_service import OrderService
from shopping_cart.exceptions import EmptyCartError, OrderNotFoundError
from shopping_cart.models.cart import Cart
from shopping_cart.models.order import Order, OrderStatus
from shopping_cart.repositories.order_repository import OrderRepository
from shopping_cart.services.discount_service import DiscountService
from shopping_cart.services.inventory_service import InventoryService

class DummyProduct:
    def __init__(self, product_id):
        self.product_id = product_id

class DummyCartItem:
    def __init__(self, product_id, quantity):
        self.product = DummyProduct(product_id)
        self.quantity = quantity

@pytest.fixture
def mock_order_repo():
    return MagicMock(spec=OrderRepository)

@pytest.fixture
def mock_inventory():
    return MagicMock(spec=InventoryService)

@pytest.fixture
def mock_discount():
    return MagicMock(spec=DiscountService)

@pytest.fixture
def order_service(mock_order_repo, mock_inventory, mock_discount):
    return OrderService(
        order_repository=mock_order_repo,
        inventory_service=mock_inventory,
        discount_service=mock_discount,
    )

@pytest.fixture
def cart_with_items():
    cart = MagicMock(spec=Cart)
    cart.is_empty = False
    cart.items = [
        DummyCartItem("prod-1", 2),
        DummyCartItem("prod-2", 1),
    ]
    cart.total = 100.0
    return cart

@pytest.fixture
def empty_cart():
    cart = MagicMock(spec=Cart)
    cart.is_empty = True
    cart.items = []
    cart.total = 0.0
    return cart

def test_checkout_happy_path(order_service, cart_with_items, mock_inventory, mock_discount, mock_order_repo):
    # Arrange
    mock_discount.calculate_discount.return_value = 10.0
    cart_with_items.total = 100.0

    # Act
    order = order_service.checkout(cart_with_items, discount_code="SAVE10")

    # Assert
    assert isinstance(order, Order)
    assert order.discount_amount == 10.0
    assert order.total == 100.0
    assert order.status == OrderStatus.CONFIRMED
    assert len(order.items) == 2
    mock_inventory.reserve_stock.assert_has_calls([
        call("prod-1", 2),
        call("prod-2", 1),
    ])
    mock_discount.calculate_discount.assert_called_once_with("SAVE10", 100.0)
    mock_order_repo.save.assert_called_once_with(order)
    cart_with_items.clear.assert_called_once()

def test_checkout_without_discount(order_service, cart_with_items, mock_inventory, mock_discount, mock_order_repo):
    # Arrange
    cart_with_items.total = 50.0

    # Act
    order = order_service.checkout(cart_with_items)

    # Assert
    assert order.discount_amount == 0.0
    mock_discount.calculate_discount.assert_not_called()
    mock_order_repo.save.assert_called_once_with(order)
    cart_with_items.clear.assert_called_once()

def test_checkout_empty_cart_raises(order_service, empty_cart):
    # Arrange/Act/Assert
    with pytest.raises(EmptyCartError):
        order_service.checkout(empty_cart)

def test_checkout_inventory_reservation_failure_rolls_back(order_service, cart_with_items, mock_inventory):
    # Arrange
    # Simulate failure on second item reservation
    def reserve_side_effect(product_id, quantity):
        if product_id == "prod-2":
            raise Exception("Inventory error")
    mock_inventory.reserve_stock.side_effect = reserve_side_effect

    # Act/Assert
    with pytest.raises(Exception, match="Inventory error"):
        order_service.checkout(cart_with_items)

    # Assert rollback for first item
    mock_inventory.release_stock.assert_called_once_with("prod-1", 2)
    # No call for prod-2 since it failed on reservation

def test_checkout_inventory_reservation_failure_no_reservations(order_service, cart_with_items, mock_inventory):
    # Arrange
    # Simulate failure on first item reservation
    mock_inventory.reserve_stock.side_effect = Exception("Inventory error")

    # Act/Assert
    with pytest.raises(Exception, match="Inventory error"):
        order_service.checkout(cart_with_items)

    # Assert no rollback since nothing reserved
    mock_inventory.release_stock.assert_not_called()

def test_checkout_discount_zero(order_service, cart_with_items, mock_discount):
    # Arrange
    mock_discount.calculate_discount.return_value = 0.0

    # Act
    order = order_service.checkout(cart_with_items, discount_code="ZERO")

    # Assert
    assert order.discount_amount == 0.0

def test_checkout_cart_with_one_item(order_service, mock_inventory, mock_discount, mock_order_repo):
    # Arrange
    cart = MagicMock(spec=Cart)
    cart.is_empty = False
    cart.items = [DummyCartItem("prod-3", 1)]
    cart.total = 20.0
    mock_discount.calculate_discount.return_value = 5.0

    # Act
    order = order_service.checkout(cart, discount_code="FIVE")

    # Assert
    assert order.discount_amount == 5.0
    assert order.total == 20.0
    assert len(order.items) == 1
    mock_inventory.reserve_stock.assert_called_once_with("prod-3", 1)
    mock_order_repo.save.assert_called_once_with(order)
    cart.clear.assert_called_once()

def test_get_order_returns_order(order_service, mock_order_repo):
    # Arrange
    order = MagicMock(spec=Order)
    mock_order_repo.get.return_value = order

    # Act
    result = order_service.get_order("order-123")

    # Assert
    assert result is order
    mock_order_repo.get.assert_called_once_with("order-123")

def test_cancel_order_happy_path(order_service, mock_order_repo, mock_inventory):
    # Arrange
    item1 = DummyCartItem("prod-1", 2)
    item2 = DummyCartItem("prod-2", 1)
    order = MagicMock(spec=Order)
    order.status = OrderStatus.CONFIRMED
    order.items = [item1, item2]
    mock_order_repo.get.return_value = order

    # Act
    result = order_service.cancel_order("order-abc")

    # Assert
    assert result is order
    mock_order_repo.get.assert_called_once_with("order-abc")
    mock_inventory.release_stock.assert_has_calls([
        call("prod-1", 2),
        call("prod-2", 1),
    ])
    order.cancel.assert_called_once()
    mock_order_repo.save.assert_called_once_with(order)

def test_cancel_order_already_cancelled(order_service, mock_order_repo, mock_inventory):
    # Arrange
    order = MagicMock(spec=Order)
    order.status = OrderStatus.CANCELLED
    order.items = [DummyCartItem("prod-1", 2)]
    mock_order_repo.get.return_value = order

    # Act
    result = order_service.cancel_order("order-cancelled")

    # Assert
    assert result is order
    mock_inventory.release_stock.assert_not_called()
    order.cancel.assert_not_called()
    mock_order_repo.save.assert_not_called()

def test_list_orders_returns_all_orders(order_service, mock_order_repo):
    # Arrange
    orders = [MagicMock(spec=Order), MagicMock(spec=Order)]
    mock_order_repo.get_all.return_value = orders

    # Act
    result = order_service.list_orders()

    # Assert
    assert result == orders
    mock_order_repo.get_all.assert_called_once()

def test_cancel_order_releases_stock_for_each_item(order_service, mock_order_repo, mock_inventory):
    # Arrange
    items = [DummyCartItem(f"prod-{i}", i) for i in range(1, 6)]
    order = MagicMock(spec=Order)
    order.status = OrderStatus.CONFIRMED
    order.items = items
    mock_order_repo.get.return_value = order

    # Act
    order_service.cancel_order("order-bulk")

    # Assert
    expected_calls = [call(f"prod-{i}", i) for i in range(1, 6)]
    mock_inventory.release_stock.assert_has_calls(expected_calls, any_order=False)

def test_checkout_cart_boundary_conditions(order_service, mock_inventory, mock_discount, mock_order_repo):
    # Arrange
    # Cart with maximum allowed items (simulate boundary)
    max_items = 100
    cart = MagicMock(spec=Cart)
    cart.is_empty = False
    cart.items = [DummyCartItem(f"prod-{i}", 1) for i in range(max_items)]
    cart.total = 1000.0
    mock_discount.calculate_discount.return_value = 100.0

    # Act
    order = order_service.checkout(cart, discount_code="BIGSALE")

    # Assert
    assert len(order.items) == max_items
    assert order.discount_amount == 100.0
    assert order.total == 1000.0
    assert order.status == OrderStatus.CONFIRMED
    assert mock_inventory.reserve_stock.call_count == max_items
    mock_order_repo.save.assert_called_once_with(order)
    cart.clear.assert_called_once()
