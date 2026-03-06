import pytest
from unittest.mock import MagicMock, patch

from shopping_cart.models.cart import Cart, CartItem
from shopping_cart.models.product import Product
from shopping_cart.models.order import OrderStatus
from shopping_cart.services.order_service import OrderService
from shopping_cart.exceptions import (
    EmptyCartError,
    InsufficientStockError,
    InvalidDiscountError,
)
from shopping_cart.services.discount_service import Discount, DiscountType

@pytest.fixture
def sample_products():
    return [
        Product(product_id="p1", name="Widget", price=10.0, category="gadgets"),
        Product(product_id="p2", name="Gizmo", price=20.0, category="gadgets"),
    ]

@pytest.fixture
def cart_with_items(sample_products):
    cart = Cart()
    cart.add_item(sample_products[0], 2)  # 2 x $10 = $20
    cart.add_item(sample_products[1], 1)  # 1 x $20 = $20
    return cart

@pytest.fixture
def empty_cart():
    return Cart()

@pytest.fixture
def mock_inventory_service():
    svc = MagicMock()
    svc.reserve_stock.side_effect = lambda pid, qty: None
    svc.release_stock.side_effect = lambda pid, qty: None
    return svc

@pytest.fixture
def mock_order_repository():
    repo = MagicMock()
    repo.save.side_effect = lambda order: order
    repo.get_all.return_value = []
    return repo

@pytest.fixture
def mock_discount_service():
    svc = MagicMock()
    svc.calculate_discount.side_effect = lambda code, total: 5.0 if code == "SAVE5" else 0.0
    return svc

@pytest.fixture
def order_service(mock_order_repository, mock_inventory_service, mock_discount_service):
    return OrderService(
        order_repository=mock_order_repository,
        inventory_service=mock_inventory_service,
        discount_service=mock_discount_service,
    )

def test_checkout_happy_path(order_service, cart_with_items, mock_inventory_service, mock_order_repository):
    # Arrange
    cart = cart_with_items
    # Act
    order = order_service.checkout(cart)
    # Assert
    assert order.status == OrderStatus.CONFIRMED
    assert order.total == 40.0
    assert order.discount_amount == 0.0
    assert order.final_total == 40.0
    assert len(order.items) == 2
    assert cart.is_empty
    # Inventory reserved for each item
    calls = [((item.product.product_id, item.quantity),) for item in order.items]
    actual_calls = [call.args for call in mock_inventory_service.reserve_stock.call_args_list]
    assert all(call in actual_calls for call in calls)
    # Order saved
    assert mock_order_repository.save.called

def test_checkout_with_discount(order_service, cart_with_items, mock_discount_service):
    # Arrange
    cart = cart_with_items
    # Act
    order = order_service.checkout(cart, discount_code="SAVE5")
    # Assert
    assert order.discount_amount == 5.0
    assert order.final_total == 35.0
    mock_discount_service.calculate_discount.assert_called_once_with("SAVE5", 40.0)

def test_checkout_empty_cart_raises(order_service, empty_cart):
    # Arrange
    cart = empty_cart
    # Act / Assert
    with pytest.raises(EmptyCartError):
        order_service.checkout(cart)

def test_checkout_reserves_and_rolls_back_on_stock_failure(order_service, cart_with_items, mock_inventory_service):
    # Arrange
    cart = cart_with_items
    # Simulate stock failure on second item
    def reserve_side_effect(pid, qty):
        if pid == "p2":
            raise InsufficientStockError(pid, qty, 0)
    mock_inventory_service.reserve_stock.side_effect = reserve_side_effect
    # Act / Assert
    with pytest.raises(InsufficientStockError):
        order_service.checkout(cart)
    # First item reserved, then rolled back
    mock_inventory_service.reserve_stock.assert_any_call("p1", 2)
    mock_inventory_service.reserve_stock.assert_any_call("p2", 1)
    mock_inventory_service.release_stock.assert_any_call("p1", 2)
    # Cart not cleared
    assert not cart.is_empty

def test_checkout_discount_invalid(order_service, cart_with_items, mock_discount_service):
    # Arrange
    cart = cart_with_items
    mock_discount_service.calculate_discount.side_effect = InvalidDiscountError("bad code")
    # Act / Assert
    with pytest.raises(InvalidDiscountError):
        order_service.checkout(cart, discount_code="BADCODE")
    # Cart not cleared
    assert not cart.is_empty

def test_checkout_discount_min_order_not_met(order_service, cart_with_items, mock_discount_service):
    # Arrange
    cart = cart_with_items
    # Simulate discount service raising for min order not met
    mock_discount_service.calculate_discount.side_effect = InvalidDiscountError("Order total $40.00 does not meet minimum $50.00 for code 'BIGSALE'")
    # Act / Assert
    with pytest.raises(InvalidDiscountError):
        order_service.checkout(cart, discount_code="BIGSALE")
    assert not cart.is_empty

def test_checkout_discount_zero_amount(order_service, cart_with_items, mock_discount_service):
    # Arrange
    cart = cart_with_items
    mock_discount_service.calculate_discount.side_effect = lambda code, total: 0.0
    # Act
    order = order_service.checkout(cart, discount_code="ZERO")
    # Assert
    assert order.discount_amount == 0.0
    assert order.final_total == 40.0

def test_checkout_discount_greater_than_total(order_service, cart_with_items, mock_discount_service):
    # Arrange
    cart = cart_with_items
    mock_discount_service.calculate_discount.side_effect = lambda code, total: 100.0
    # Act
    order = order_service.checkout(cart, discount_code="BIG")
    # Assert
    assert order.discount_amount == 100.0
    assert order.final_total == 0.0

def test_checkout_cart_cleared_on_success(order_service, cart_with_items):
    # Arrange
    cart = cart_with_items
    # Act
    order_service.checkout(cart)
    # Assert
    assert cart.is_empty

def test_checkout_cart_not_cleared_on_failure(order_service, cart_with_items, mock_inventory_service):
    # Arrange
    cart = cart_with_items
    mock_inventory_service.reserve_stock.side_effect = InsufficientStockError("p1", 2, 0)
    # Act / Assert
    with pytest.raises(InsufficientStockError):
        order_service.checkout(cart)
    assert not cart.is_empty

def test_checkout_multiple_items_reserve_and_rollback(order_service, mock_inventory_service, sample_products):
    # Arrange
    cart = Cart()
    cart.add_item(sample_products[0], 1)
    cart.add_item(sample_products[1], 2)
    # Simulate failure on second reserve
    def reserve_side_effect(pid, qty):
        if pid == "p2":
            raise InsufficientStockError(pid, qty, 1)
    mock_inventory_service.reserve_stock.side_effect = reserve_side_effect
    # Act / Assert
    with pytest.raises(InsufficientStockError):
        order_service.checkout(cart)
    # First item reserved, then rolled back
    mock_inventory_service.reserve_stock.assert_any_call("p1", 1)
    mock_inventory_service.reserve_stock.assert_any_call("p2", 2)
    mock_inventory_service.release_stock.assert_any_call("p1", 1)
    assert not cart.is_empty

def test_checkout_order_saved(order_service, cart_with_items, mock_order_repository):
    # Arrange
    cart = cart_with_items
    # Act
    order = order_service.checkout(cart)
    # Assert
    mock_order_repository.save.assert_called_once()
    saved_order = mock_order_repository.save.call_args[0][0]
    assert saved_order.order_id == order.order_id
    assert saved_order.status == OrderStatus.CONFIRMED

def test_checkout_order_fields(order_service, cart_with_items):
    # Arrange
    cart = cart_with_items
    # Act
    order = order_service.checkout(cart)
    # Assert
    assert order.order_id
    assert order.status == OrderStatus.CONFIRMED
    assert order.total == 40.0
    assert order.discount_amount == 0.0
    assert order.final_total == 40.0
    assert len(order.items) == 2
    assert all(isinstance(item, CartItem) for item in order.items)
    assert hasattr(order, "created_at")
    assert cart.is_empty

def test_checkout_cart_with_one_item(order_service, sample_products):
    # Arrange
    cart = Cart()
    cart.add_item(sample_products[0], 1)
    # Act
    order = order_service.checkout(cart)
    # Assert
    assert order.total == 10.0
    assert len(order.items) == 1
    assert cart.is_empty

def test_checkout_cart_with_large_quantity(order_service, sample_products, mock_inventory_service):
    # Arrange
    cart = Cart()
    cart.add_item(sample_products[0], 100)
    # Act
    order = order_service.checkout(cart)
    # Assert
    assert order.total == 1000.0
    assert len(order.items) == 1
    assert cart.is_empty
    mock_inventory_service.reserve_stock.assert_called_once_with("p1", 100)

def test_checkout_cart_with_zero_price_product(order_service, mock_inventory_service):
    # Arrange
    product = Product(product_id="freebie", name="Freebie", price=0.0)
    cart = Cart()
    cart.add_item(product, 3)
    # Act
    order = order_service.checkout(cart)
    # Assert
    assert order.total == 0.0
    assert order.final_total == 0.0
    assert len(order.items) == 1
    assert cart.is_empty
    mock_inventory_service.reserve_stock.assert_called_once_with("freebie", 3)
