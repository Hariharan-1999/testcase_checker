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
from shopping_cart.models.order import Order

@pytest.fixture
def sample_products():
    return [
        Product(product_id="p1", name="Widget", price=10.0, category="gadgets"),
        Product(product_id="p2", name="Gizmo", price=20.0, category="gadgets"),
    ]

@pytest.fixture
def cart_with_items(sample_products):
    cart = Cart()
    cart.add_item(sample_products[0], 2)
    cart.add_item(sample_products[1], 1)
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
def mock_order_repository():
    repo = MagicMock()
    repo.save = MagicMock()
    repo.get = MagicMock()
    repo.get_all = MagicMock(return_value=[])
    return repo

@pytest.fixture
def mock_discount_service():
    svc = MagicMock()
    svc.calculate_discount = MagicMock(return_value=0.0)
    return svc

@pytest.fixture
def order_service(mock_order_repository, mock_inventory_service, mock_discount_service):
    return OrderService(
        order_repository=mock_order_repository,
        inventory_service=mock_inventory_service,
        discount_service=mock_discount_service,
    )

def test_checkout_happy_path(cart_with_items, order_service, mock_inventory_service, mock_order_repository, mock_discount_service):
    # Arrange
    cart = cart_with_items
    mock_discount_service.calculate_discount.return_value = 5.0

    # Act
    order = order_service.checkout(cart, discount_code="SAVE5")

    # Assert
    assert order.total == 40.0
    assert order.discount_amount == 5.0
    assert order.final_total == 35.0
    assert order.status == OrderStatus.CONFIRMED
    assert len(order.items) == 2
    assert cart.is_empty
    # Inventory reserved for each item
    calls = [((item.product.product_id, item.quantity),) for item in order.items]
    mock_inventory_service.reserve_stock.assert_any_call("p1", 2)
    mock_inventory_service.reserve_stock.assert_any_call("p2", 1)
    # Order saved
    mock_order_repository.save.assert_called_once()
    # Discount applied
    mock_discount_service.calculate_discount.assert_called_once_with("SAVE5", 40.0)

def test_checkout_without_discount(cart_with_items, order_service, mock_inventory_service, mock_order_repository):
    # Arrange
    cart = cart_with_items

    # Act
    order = order_service.checkout(cart)

    # Assert
    assert order.discount_amount == 0.0
    assert order.final_total == order.total
    assert order.status == OrderStatus.CONFIRMED
    assert cart.is_empty

def test_checkout_empty_cart_raises(empty_cart, order_service):
    # Arrange
    cart = empty_cart

    # Act & Assert
    with pytest.raises(EmptyCartError):
        order_service.checkout(cart)

def test_checkout_inventory_reservation_failure(cart_with_items, order_service, mock_inventory_service):
    # Arrange
    cart = cart_with_items
    # Simulate failure on reserving stock for the second item
    def reserve_side_effect(product_id, quantity):
        if product_id == "p2":
            raise InsufficientStockError(product_id, quantity, 0)
    mock_inventory_service.reserve_stock.side_effect = reserve_side_effect

    # Act & Assert
    with pytest.raises(InsufficientStockError):
        order_service.checkout(cart)
    # Ensure rollback: release_stock called for already reserved items
    mock_inventory_service.release_stock.assert_called_once_with("p1", 2)
    # Cart should remain unchanged (not cleared)
    assert not cart.is_empty
    assert cart.item_count == 3

def test_checkout_discount_invalid(cart_with_items, order_service, mock_discount_service):
    # Arrange
    cart = cart_with_items
    mock_discount_service.calculate_discount.side_effect = InvalidDiscountError("bad code")

    # Act & Assert
    with pytest.raises(InvalidDiscountError):
        order_service.checkout(cart, discount_code="BADCODE")
    # Cart should remain unchanged (not cleared)
    assert not cart.is_empty
    assert cart.item_count == 3

def test_checkout_discount_min_order_not_met(cart_with_items, order_service, mock_discount_service):
    # Arrange
    cart = cart_with_items
    mock_discount_service.calculate_discount.side_effect = InvalidDiscountError("Order total too low")

    # Act & Assert
    with pytest.raises(InvalidDiscountError):
        order_service.checkout(cart, discount_code="MIN50")
    assert not cart.is_empty

def test_checkout_inventory_reservation_exception(cart_with_items, order_service, mock_inventory_service):
    # Arrange
    cart = cart_with_items
    # Simulate unexpected exception on first reserve_stock
    mock_inventory_service.reserve_stock.side_effect = Exception("Unexpected error")

    # Act & Assert
    with pytest.raises(Exception, match="Unexpected error"):
        order_service.checkout(cart)
    # No release_stock should be called since nothing reserved
    mock_inventory_service.release_stock.assert_not_called()
    assert not cart.is_empty

def test_checkout_partial_reservation_then_exception(cart_with_items, order_service, mock_inventory_service):
    # Arrange
    cart = cart_with_items
    # First call succeeds, second call fails
    call_count = {"count": 0}
    def reserve_side_effect(product_id, quantity):
        if call_count["count"] == 0:
            call_count["count"] += 1
            return None
        else:
            raise Exception("Stock system failure")
    mock_inventory_service.reserve_stock.side_effect = reserve_side_effect

    # Act & Assert
    with pytest.raises(Exception, match="Stock system failure"):
        order_service.checkout(cart)
    # First item reserved, then released due to failure
    mock_inventory_service.release_stock.assert_called_once_with("p1", 2)
    assert not cart.is_empty

def test_checkout_cart_cleared_on_success(cart_with_items, order_service):
    # Arrange
    cart = cart_with_items
    # Act
    order = order_service.checkout(cart)
    # Assert
    assert cart.is_empty

def test_checkout_order_saved(cart_with_items, order_service, mock_order_repository):
    # Arrange
    cart = cart_with_items
    # Act
    order = order_service.checkout(cart)
    # Assert
    mock_order_repository.save.assert_called_once()
    saved_order = mock_order_repository.save.call_args[0][0]
    assert saved_order.order_id == order.order_id
    assert saved_order.status == OrderStatus.CONFIRMED

def test_checkout_discount_cannot_exceed_total(cart_with_items, order_service, mock_discount_service):
    # Arrange
    cart = cart_with_items
    mock_discount_service.calculate_discount.return_value = 1000.0  # Excessive discount
    # Act
    order = order_service.checkout(cart, discount_code="BIGDISCOUNT")
    # Assert
    assert order.final_total == 0.0

def test_checkout_multiple_orders_unique_ids(cart_with_items, order_service):
    # Arrange
    cart1 = cart_with_items
    cart2 = Cart()
    cart2.add_item(Product(product_id="p3", name="Thing", price=5.0), 1)
    # Act
    order1 = order_service.checkout(cart1)
    order2 = order_service.checkout(cart2)
    # Assert
    assert order1.order_id != order2.order_id
    assert order1.status == OrderStatus.CONFIRMED
    assert order2.status == OrderStatus.CONFIRMED

def test_checkout_discount_zero(cart_with_items, order_service, mock_discount_service):
    # Arrange
    cart = cart_with_items
    mock_discount_service.calculate_discount.return_value = 0.0
    # Act
    order = order_service.checkout(cart, discount_code="NODEAL")
    # Assert
    assert order.discount_amount == 0.0
    assert order.final_total == order.total

def test_checkout_discount_fixed_amount(cart_with_items, order_service, mock_discount_service):
    # Arrange
    cart = cart_with_items
    mock_discount_service.calculate_discount.return_value = 15.0
    # Act
    order = order_service.checkout(cart, discount_code="FIXED15")
    # Assert
    assert order.discount_amount == 15.0
    assert order.final_total == 25.0

def test_checkout_discount_percentage_with_cap(cart_with_items, order_service, mock_discount_service):
    # Arrange
    cart = cart_with_items
    mock_discount_service.calculate_discount.return_value = 10.0  # e.g., capped at $10
    # Act
    order = order_service.checkout(cart, discount_code="PERC10CAP")
    # Assert
    assert order.discount_amount == 10.0
    assert order.final_total == 30.0
