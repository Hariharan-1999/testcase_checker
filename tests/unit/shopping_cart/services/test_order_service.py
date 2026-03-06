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

@pytest.fixture
def order_repository():
    repo = MagicMock(spec=OrderRepository)
    return repo

@pytest.fixture
def inventory_service():
    inv = MagicMock(spec=InventoryService)
    return inv

@pytest.fixture
def discount_service():
    disc = MagicMock(spec=DiscountService)
    return disc

@pytest.fixture
def order_service(order_repository, inventory_service, discount_service):
    return OrderService(order_repository, inventory_service, discount_service)

def test_checkout_happy_path(cart_with_items, order_repository, inventory_service, discount_service, order_service):
    # Arrange
    discount_service.calculate_discount.return_value = 10.0
    cart_with_items.total = 100.0
    cart_with_items.is_empty = False

    # Act
    order = order_service.checkout(cart_with_items, discount_code="SAVE10")

    # Assert
    assert isinstance(order, Order)
    assert order.discount_amount == 10.0
    assert order.status == OrderStatus.CONFIRMED
    assert order.total == 100.0
    order_repository.save.assert_called_once_with(order)
    cart_with_items.clear.assert_called_once()
    inventory_service.reserve_stock.assert_has_calls([
        call("prod-1", 2),
        call("prod-2", 1),
    ])
    # No release_stock should be called in happy path
    inventory_service.release_stock.assert_not_called()

def test_checkout_without_discount(cart_with_items, order_repository, inventory_service, discount_service, order_service):
    # Arrange
    cart_with_items.total = 50.0
    discount_service.calculate_discount.reset_mock()

    # Act
    order = order_service.checkout(cart_with_items)

    # Assert
    assert order.discount_amount == 0.0
    discount_service.calculate_discount.assert_not_called()
    order_repository.save.assert_called_once_with(order)
    cart_with_items.clear.assert_called_once()

def test_checkout_empty_cart_raises(empty_cart, order_service):
    # Arrange/Act/Assert
    with pytest.raises(EmptyCartError):
        order_service.checkout(empty_cart)

def test_checkout_inventory_reservation_failure_rolls_back(cart_with_items, order_repository, inventory_service, discount_service, order_service):
    # Arrange
    # Simulate failure on reserving second item
    def reserve_side_effect(product_id, quantity):
        if product_id == "prod-2":
            raise Exception("Inventory error")
    inventory_service.reserve_stock.side_effect = reserve_side_effect

    # Act
    with pytest.raises(Exception, match="Inventory error"):
        order_service.checkout(cart_with_items)

    # Assert
    # First item reserved, then rollback for first item
    inventory_service.reserve_stock.assert_any_call("prod-1", 2)
    inventory_service.reserve_stock.assert_any_call("prod-2", 1)
    inventory_service.release_stock.assert_called_once_with("prod-1", 2)
    order_repository.save.assert_not_called()
    cart_with_items.clear.assert_not_called()

def test_checkout_inventory_reservation_failure_on_first_item(cart_with_items, order_repository, inventory_service, discount_service, order_service):
    # Arrange
    inventory_service.reserve_stock.side_effect = Exception("First item fail")

    # Act
    with pytest.raises(Exception, match="First item fail"):
        order_service.checkout(cart_with_items)

    # Assert
    inventory_service.release_stock.assert_not_called()
    order_repository.save.assert_not_called()
    cart_with_items.clear.assert_not_called()

def test_checkout_discount_service_exception(cart_with_items, order_repository, inventory_service, discount_service, order_service):
    # Arrange
    discount_service.calculate_discount.side_effect = Exception("Discount error")

    # Act
    with pytest.raises(Exception, match="Discount error"):
        order_service.checkout(cart_with_items, discount_code="BADCODE")

    # Assert
    # Inventory should be reserved, but order not saved, cart not cleared
    inventory_service.reserve_stock.assert_any_call("prod-1", 2)
    inventory_service.reserve_stock.assert_any_call("prod-2", 1)
    order_repository.save.assert_not_called()
    cart_with_items.clear.assert_not_called()

def test_get_order_success(order_repository, order_service):
    # Arrange
    dummy_order = MagicMock(spec=Order)
    order_repository.get.return_value = dummy_order

    # Act
    result = order_service.get_order("order-123")

    # Assert
    assert result is dummy_order
    order_repository.get.assert_called_once_with("order-123")

def test_cancel_order_happy_path(order_repository, inventory_service, order_service):
    # Arrange
    dummy_item1 = DummyCartItem("prod-1", 2)
    dummy_item2 = DummyCartItem("prod-2", 1)
    dummy_order = MagicMock(spec=Order)
    dummy_order.status = OrderStatus.CONFIRMED
    dummy_order.items = [dummy_item1, dummy_item2]
    order_repository.get.return_value = dummy_order

    # Act
    result = order_service.cancel_order("order-abc")

    # Assert
    assert result is dummy_order
    inventory_service.release_stock.assert_has_calls([
        call("prod-1", 2),
        call("prod-2", 1),
    ])
    dummy_order.cancel.assert_called_once()
    order_repository.save.assert_called_once_with(dummy_order)

def test_cancel_order_already_cancelled(order_repository, inventory_service, order_service):
    # Arrange
    dummy_order = MagicMock(spec=Order)
    dummy_order.status = OrderStatus.CANCELLED
    dummy_order.items = []
    order_repository.get.return_value = dummy_order

    # Act
    result = order_service.cancel_order("order-cancelled")

    # Assert
    assert result is dummy_order
    inventory_service.release_stock.assert_not_called()
    dummy_order.cancel.assert_not_called()
    order_repository.save.assert_not_called()

def test_cancel_order_releases_stock_for_all_items(order_repository, inventory_service, order_service):
    # Arrange
    items = [DummyCartItem(f"prod-{i}", i+1) for i in range(5)]
    dummy_order = MagicMock(spec=Order)
    dummy_order.status = OrderStatus.CONFIRMED
    dummy_order.items = items
    order_repository.get.return_value = dummy_order

    # Act
    order_service.cancel_order("order-multi")

    # Assert
    for item in items:
        inventory_service.release_stock.assert_any_call(item.product.product_id, item.quantity)
    assert inventory_service.release_stock.call_count == 5

def test_list_orders_returns_all(order_repository, order_service):
    # Arrange
    orders = [MagicMock(spec=Order) for _ in range(3)]
    order_repository.get_all.return_value = orders

    # Act
    result = order_service.list_orders()

    # Assert
    assert result == orders
    order_repository.get_all.assert_called_once()

def test_checkout_cart_with_zero_total(cart_with_items, order_repository, inventory_service, discount_service, order_service):
    # Arrange
    cart_with_items.total = 0.0
    discount_service.calculate_discount.return_value = 0.0

    # Act
    order = order_service.checkout(cart_with_items)

    # Assert
    assert order.total == 0.0
    assert order.discount_amount == 0.0
    order_repository.save.assert_called_once_with(order)
    cart_with_items.clear.assert_called_once()

def test_checkout_cart_with_one_item(cart_with_items, order_repository, inventory_service, discount_service, order_service):
    # Arrange
    cart_with_items.items = [DummyCartItem("prod-unique", 1)]
    cart_with_items.total = 42.0
    discount_service.calculate_discount.return_value = 5.0

    # Act
    order = order_service.checkout(cart_with_items, discount_code="SINGLE")

    # Assert
    assert order.total == 42.0
    assert order.discount_amount == 5.0
    inventory_service.reserve_stock.assert_called_once_with("prod-unique", 1)
    order_repository.save.assert_called_once_with(order)
    cart_with_items.clear.assert_called_once()

def test_checkout_cart_with_max_items(order_repository, inventory_service, discount_service, order_service):
    # Arrange
    max_items = 100
    cart = MagicMock(spec=Cart)
    cart.is_empty = False
    cart.items = [DummyCartItem(f"prod-{i}", i+1) for i in range(max_items)]
    cart.total = 1000.0
    discount_service.calculate_discount.return_value = 100.0

    # Act
    order = order_service.checkout(cart, discount_code="BIGSALE")

    # Assert
    assert order.discount_amount == 100.0
    assert order.total == 1000.0
    assert inventory_service.reserve_stock.call_count == max_items
    order_repository.save.assert_called_once_with(order)
    cart.clear.assert_called_once()
