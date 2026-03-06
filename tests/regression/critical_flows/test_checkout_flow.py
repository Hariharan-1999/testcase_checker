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
def product():
    return Product(product_id="p1", name="Widget", price=10.0, category="gadgets")

@pytest.fixture
def product2():
    return Product(product_id="p2", name="Gizmo", price=5.0, category="gadgets")

@pytest.fixture
def cart(product):
    c = Cart()
    return c

@pytest.fixture
def order_repository():
    repo = MagicMock()
    repo.save = MagicMock()
    repo.get = MagicMock()
    repo.get_all = MagicMock(return_value=[])
    return repo

@pytest.fixture
def inventory_service():
    inv = MagicMock()
    inv.reserve_stock = MagicMock()
    inv.release_stock = MagicMock()
    inv.get_stock = MagicMock(return_value=10)
    inv.is_available = MagicMock(return_value=True)
    return inv

@pytest.fixture
def discount_service():
    svc = MagicMock()
    svc.calculate_discount = MagicMock(return_value=0.0)
    return svc

@pytest.fixture
def order_service(order_repository, inventory_service, discount_service):
    return OrderService(order_repository, inventory_service, discount_service)

def test_checkout_happy_path(cart, product, order_service, order_repository, inventory_service, discount_service):
    # Arrange
    cart.add_item(product, 2)
    discount_service.calculate_discount.return_value = 3.0

    # Act
    order = order_service.checkout(cart, discount_code="SAVE3")

    # Assert
    assert order.total == 20.0
    assert order.discount_amount == 3.0
    assert order.status == OrderStatus.CONFIRMED
    assert order.items[0].product.product_id == "p1"
    assert order.items[0].quantity == 2
    assert order.final_total == 17.0
    order_repository.save.assert_called_once()
    inventory_service.reserve_stock.assert_called_once_with("p1", 2)
    assert cart.is_empty

def test_checkout_without_discount(cart, product, order_service, order_repository, inventory_service):
    # Arrange
    cart.add_item(product, 1)

    # Act
    order = order_service.checkout(cart)

    # Assert
    assert order.total == 10.0
    assert order.discount_amount == 0.0
    assert order.status == OrderStatus.CONFIRMED
    assert order.items[0].product.product_id == "p1"
    assert order.items[0].quantity == 1
    assert order.final_total == 10.0
    order_repository.save.assert_called_once()
    inventory_service.reserve_stock.assert_called_once_with("p1", 1)
    assert cart.is_empty

def test_checkout_empty_cart_raises(cart, order_service):
    # Arrange: cart is empty

    # Act & Assert
    with pytest.raises(EmptyCartError):
        order_service.checkout(cart)

def test_checkout_reserves_stock_for_all_items(cart, product, product2, order_service, inventory_service):
    # Arrange
    cart.add_item(product, 2)
    cart.add_item(product2, 3)

    # Act
    order = order_service.checkout(cart)

    # Assert
    inventory_service.reserve_stock.assert_any_call("p1", 2)
    inventory_service.reserve_stock.assert_any_call("p2", 3)
    assert inventory_service.reserve_stock.call_count == 2
    assert cart.is_empty

def test_checkout_rollback_on_reserve_failure(cart, product, product2, order_service, inventory_service):
    # Arrange
    cart.add_item(product, 2)
    cart.add_item(product2, 3)

    # Simulate first reserve succeeds, second fails
    def reserve_side_effect(pid, qty):
        if pid == "p2":
            raise InsufficientStockError(pid, qty, 0)
    inventory_service.reserve_stock.side_effect = reserve_side_effect

    # Act & Assert
    with pytest.raises(InsufficientStockError):
        order_service.checkout(cart)

    # Only p1 should have been reserved, and then released
    inventory_service.reserve_stock.assert_any_call("p1", 2)
    inventory_service.reserve_stock.assert_any_call("p2", 3)
    inventory_service.release_stock.assert_called_once_with("p1", 2)
    assert not cart.is_empty  # Cart should remain unchanged

def test_checkout_discount_invalid_raises(cart, product, order_service, discount_service):
    # Arrange
    cart.add_item(product, 1)
    discount_service.calculate_discount.side_effect = InvalidDiscountError("bad code")

    # Act & Assert
    with pytest.raises(InvalidDiscountError):
        order_service.checkout(cart, discount_code="BADCODE")

def test_checkout_discount_min_order(cart, product, order_service, discount_service):
    # Arrange
    cart.add_item(product, 1)
    discount_service.calculate_discount.side_effect = InvalidDiscountError("min order")

    # Act & Assert
    with pytest.raises(InvalidDiscountError):
        order_service.checkout(cart, discount_code="MINORDER")

def test_checkout_discount_zero_total(cart, product, order_service, discount_service):
    # Arrange
    cart.add_item(product, 1)
    discount_service.calculate_discount.return_value = 10.0  # equal to total

    # Act
    order = order_service.checkout(cart, discount_code="FREE")

    # Assert
    assert order.final_total == 0.0

def test_checkout_discount_cannot_exceed_total(cart, product, order_service, discount_service):
    # Arrange
    cart.add_item(product, 1)
    discount_service.calculate_discount.return_value = 15.0  # more than total

    # Act
    order = order_service.checkout(cart, discount_code="OVER")

    # Assert
    assert order.final_total == 0.0

def test_checkout_multiple_items_and_discount(cart, product, product2, order_service, discount_service):
    # Arrange
    cart.add_item(product, 2)   # 2*10 = 20
    cart.add_item(product2, 1)  # 1*5 = 5
    discount_service.calculate_discount.return_value = 5.0

    # Act
    order = order_service.checkout(cart, discount_code="FIVEOFF")

    # Assert
    assert order.total == 25.0
    assert order.discount_amount == 5.0
    assert order.final_total == 20.0
    assert len(order.items) == 2
    assert cart.is_empty

def test_checkout_cart_cleared_on_success(cart, product, order_service):
    # Arrange
    cart.add_item(product, 1)

    # Act
    order = order_service.checkout(cart)

    # Assert
    assert cart.is_empty

def test_checkout_cart_not_cleared_on_failure(cart, product, product2, order_service, inventory_service):
    # Arrange
    cart.add_item(product, 1)
    cart.add_item(product2, 1)
    # Simulate failure on second reserve
    def reserve_side_effect(pid, qty):
        if pid == "p2":
            raise InsufficientStockError(pid, qty, 0)
    inventory_service.reserve_stock.side_effect = reserve_side_effect

    # Act & Assert
    with pytest.raises(InsufficientStockError):
        order_service.checkout(cart)
    assert not cart.is_empty

def test_checkout_handles_exception_and_rolls_back(cart, product, product2, order_service, inventory_service):
    # Arrange
    cart.add_item(product, 1)
    cart.add_item(product2, 1)
    # Simulate arbitrary exception on second reserve
    def reserve_side_effect(pid, qty):
        if pid == "p2":
            raise RuntimeError("unexpected error")
    inventory_service.reserve_stock.side_effect = reserve_side_effect

    # Act & Assert
    with pytest.raises(RuntimeError):
        order_service.checkout(cart)
    inventory_service.release_stock.assert_called_once_with("p1", 1)
    assert not cart.is_empty

def test_checkout_with_zero_quantity_item_raises(cart, product, order_service):
    # Arrange
    # Directly manipulate cart to add invalid item (should not be possible via API)
    with pytest.raises(Exception):
        cart.add_item(product, 0)
    assert cart.is_empty

def test_checkout_with_negative_quantity_item_raises(cart, product, order_service):
    # Arrange
    with pytest.raises(Exception):
        cart.add_item(product, -1)
    assert cart.is_empty

def test_checkout_with_large_cart(cart, product, order_service, inventory_service):
    # Arrange
    cart.add_item(product, 100)
    inventory_service.reserve_stock.return_value = None

    # Act
    order = order_service.checkout(cart)

    # Assert
    inventory_service.reserve_stock.assert_called_once_with("p1", 100)
    assert order.total == 1000.0
    assert cart.is_empty

def test_checkout_with_multiple_reservations_and_rollback(cart, product, product2, order_service, inventory_service):
    # Arrange
    cart.add_item(product, 1)
    cart.add_item(product2, 1)
    # First reserve succeeds, second fails
    def reserve_side_effect(pid, qty):
        if pid == "p2":
            raise InsufficientStockError(pid, qty, 0)
    inventory_service.reserve_stock.side_effect = reserve_side_effect

    # Act & Assert
    with pytest.raises(InsufficientStockError):
        order_service.checkout(cart)
    inventory_service.release_stock.assert_called_once_with("p1", 1)
    assert not cart.is_empty

def test_checkout_discount_service_called_with_correct_args(cart, product, order_service, discount_service):
    # Arrange
    cart.add_item(product, 2)
    discount_service.calculate_discount.return_value = 2.0

    # Act
    order = order_service.checkout(cart, discount_code="DISCOUNT10")

    # Assert
    discount_service.calculate_discount.assert_called_once_with("DISCOUNT10", 20.0)
    assert order.discount_amount == 2.0

def test_checkout_order_saved(cart, product, order_service, order_repository):
    # Arrange
    cart.add_item(product, 1)

    # Act
    order = order_service.checkout(cart)

    # Assert
    order_repository.save.assert_called_once_with(order)
    assert order.status == OrderStatus.CONFIRMED

def test_checkout_order_id_is_unique(cart, product, order_service):
    # Arrange
    cart.add_item(product, 1)

    # Act
    order1 = order_service.checkout(cart)
    cart.add_item(product, 1)
    order2 = order_service.checkout(cart)

    # Assert
    assert order1.order_id != order2.order_id
    assert cart.is_empty

def test_checkout_discount_zero_and_negative(cart, product, order_service, discount_service):
    # Arrange
    cart.add_item(product, 1)
    discount_service.calculate_discount.return_value = 0.0
    order = order_service.checkout(cart, discount_code="NONE")
    assert order.final_total == 10.0

    cart.add_item(product, 1)
    discount_service.calculate_discount.return_value = -5.0
    order = order_service.checkout(cart, discount_code="NEGATIVE")
    # Negative discounts should not reduce below zero
    assert order.final_total == 10.0

def test_checkout_discount_max_discount_amount(cart, product, order_service, discount_service):
    # Arrange
    cart.add_item(product, 10)
    discount_service.calculate_discount.return_value = 15.0  # e.g. capped at $15

    # Act
    order = order_service.checkout(cart, discount_code="CAP15")

    # Assert
    assert order.discount_amount == 15.0
    assert order.final_total == 85.0
    assert cart.is_empty
