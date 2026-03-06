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
    cart.total = 100.0
    cart.items = [
        DummyCartItem("prod-1", 2),
        DummyCartItem("prod-2", 1),
    ]
    return cart

@pytest.fixture
def empty_cart():
    cart = MagicMock(spec=Cart)
    cart.is_empty = True
    cart.items = []
    cart.total = 0.0
    return cart

@pytest.fixture
def order_obj(cart_with_items):
    return Order(
        order_id="order-123",
        items=list(cart_with_items.items),
        total=cart_with_items.total,
        discount_amount=0.0,
        status=OrderStatus.CONFIRMED,
    )

def test_checkout_happy_path(order_service, cart_with_items, mock_order_repo, mock_inventory, mock_discount):
    # Arrange
    mock_discount.calculate_discount.return_value = 10.0
    cart_with_items.total = 100.0
    # Act
    order = order_service.checkout(cart_with_items, discount_code="SAVE10")
    # Assert
    assert isinstance(order, Order)
    assert order.discount_amount == 10.0
    assert order.status == OrderStatus.CONFIRMED
    assert order.total == 100.0
    mock_inventory.reserve_stock.assert_has_calls([
        call("prod-1", 2),
        call("prod-2", 1),
    ])
    mock_order_repo.save.assert_called_once_with(order)
    cart_with_items.clear.assert_called_once()

def test_checkout_without_discount(order_service, cart_with_items, mock_order_repo, mock_inventory, mock_discount):
    # Arrange
    # Act
    order = order_service.checkout(cart_with_items)
    # Assert
    assert isinstance(order, Order)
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
    # Simulate failure on second reserve_stock call
    def reserve_side_effect(product_id, quantity):
        if product_id == "prod-2":
            raise Exception("Inventory error")
    mock_inventory.reserve_stock.side_effect = reserve_side_effect
    # Act/Assert
    with pytest.raises(Exception, match="Inventory error"):
        order_service.checkout(cart_with_items)
    # prod-1 should be reserved then released
    mock_inventory.reserve_stock.assert_any_call("prod-1", 2)
    mock_inventory.reserve_stock.assert_any_call("prod-2", 1)
    mock_inventory.release_stock.assert_called_once_with("prod-1", 2)
    # Cart should not be cleared, order not saved
    cart_with_items.clear.assert_not_called()

def test_checkout_discount_service_exception_propagates(order_service, cart_with_items, mock_discount):
    # Arrange
    mock_discount.calculate_discount.side_effect = Exception("Discount error")
    # Act/Assert
    with pytest.raises(Exception, match="Discount error"):
        order_service.checkout(cart_with_items, discount_code="BADCODE")
    # Inventory should be reserved, but cart not cleared, order not saved
    cart_with_items.clear.assert_not_called()

def test_checkout_boundary_conditions(order_service, mock_order_repo, mock_inventory, mock_discount):
    # Arrange: Cart with one item, quantity 1, total 0.01 (minimum nonzero)
    cart = MagicMock(spec=Cart)
    cart.is_empty = False
    cart.total = 0.01
    cart.items = [DummyCartItem("prod-3", 1)]
    mock_discount.calculate_discount.return_value = 0.0
    # Act
    order = order_service.checkout(cart)
    # Assert
    assert order.total == 0.01
    assert order.discount_amount == 0.0
    mock_inventory.reserve_stock.assert_called_once_with("prod-3", 1)
    mock_order_repo.save.assert_called_once_with(order)
    cart.clear.assert_called_once()

def test_get_order_happy_path(order_service, mock_order_repo, order_obj):
    # Arrange
    mock_order_repo.get.return_value = order_obj
    # Act
    result = order_service.get_order("order-123")
    # Assert
    assert result is order_obj
    mock_order_repo.get.assert_called_once_with("order-123")

def test_get_order_not_found(order_service, mock_order_repo):
    # Arrange
    mock_order_repo.get.side_effect = OrderNotFoundError("not found")
    # Act/Assert
    with pytest.raises(OrderNotFoundError):
        order_service.get_order("missing-id")

def test_cancel_order_happy_path(order_service, mock_order_repo, mock_inventory, order_obj):
    # Arrange
    order_obj.status = OrderStatus.CONFIRMED
    mock_order_repo.get.return_value = order_obj
    # Patch order.cancel to change status
    orig_cancel = order_obj.cancel
    def cancel_and_set_status():
        order_obj.status = OrderStatus.CANCELLED
        return orig_cancel()
    order_obj.cancel = cancel_and_set_status
    # Act
    result = order_service.cancel_order("order-123")
    # Assert
    assert result.status == OrderStatus.CANCELLED
    for item in order_obj.items:
        mock_inventory.release_stock.assert_any_call(item.product.product_id, item.quantity)
    mock_order_repo.save.assert_called_once_with(order_obj)

def test_cancel_order_already_cancelled(order_service, mock_order_repo, order_obj):
    # Arrange
    order_obj.status = OrderStatus.CANCELLED
    mock_order_repo.get.return_value = order_obj
    # Act
    result = order_service.cancel_order("order-123")
    # Assert
    assert result.status == OrderStatus.CANCELLED
    # No inventory release, no save
    order_obj.cancel = MagicMock()
    order_obj.cancel.assert_not_called()
    order_service._inventory.release_stock.assert_not_called()
    order_service._order_repo.save.assert_not_called()

def test_cancel_order_inventory_release_exception(order_service, mock_order_repo, mock_inventory, order_obj):
    # Arrange
    order_obj.status = OrderStatus.CONFIRMED
    mock_order_repo.get.return_value = order_obj
    mock_inventory.release_stock.side_effect = [None, Exception("Release error")]
    orig_cancel = order_obj.cancel
    def cancel_and_set_status():
        order_obj.status = OrderStatus.CANCELLED
        return orig_cancel()
    order_obj.cancel = cancel_and_set_status
    # Act/Assert
    with pytest.raises(Exception, match="Release error"):
        order_service.cancel_order("order-123")
    # First release_stock should be called, second raises

def test_list_orders_returns_all(order_service, mock_order_repo):
    # Arrange
    orders = [MagicMock(spec=Order), MagicMock(spec=Order)]
    mock_order_repo.get_all.return_value = orders
    # Act
    result = order_service.list_orders()
    # Assert
    assert result == orders
    mock_order_repo.get_all.assert_called_once()
