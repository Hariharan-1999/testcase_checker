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
    return create_autospec(InventoryService, instance=True)


@pytest.fixture
def discount_service():
    svc = DiscountService()
    return svc


@pytest.fixture
def order_service(order_repository, inventory_service, discount_service):
    return OrderService(order_repository, inventory_service, discount_service)


def test_checkout_happy_path(
    sample_cart, order_service, inventory_service, discount_service, order_repository
):
    # Arrange
    inventory_service.reserve_stock.return_value = None
    inventory_service.release_stock.return_value = None
    discount_service.calculate_discount = MagicMock(return_value=0.0)
    cart = sample_cart

    # Act
    order = order_service.checkout(cart)

    # Assert
    assert order.order_id is not None
    assert order.status == OrderStatus.CONFIRMED
    assert order.total == 20.0
    assert order.discount_amount == 0.0
    assert order.final_total == 20.0
    assert order_repository.count() == 1
    assert cart.is_empty
    inventory_service.reserve_stock.assert_called_once_with("prod-1", 2)
    inventory_service.release_stock.assert_not_called()


def test_checkout_with_discount(
    sample_cart, order_service, inventory_service, discount_service
):
    # Arrange
    inventory_service.reserve_stock.return_value = None
    discount_service.calculate_discount = MagicMock(return_value=5.0)
    cart = sample_cart

    # Act
    order = order_service.checkout(cart, discount_code="SAVE5")

    # Assert
    assert order.discount_amount == 5.0
    assert order.final_total == 15.0
    discount_service.calculate_discount.assert_called_once_with("SAVE5", 20.0)


def test_checkout_empty_cart_raises(empty_cart, order_service):
    # Arrange
    cart = empty_cart

    # Act & Assert
    with pytest.raises(EmptyCartError):
        order_service.checkout(cart)


def test_checkout_inventory_reservation_failure_rolls_back(
    sample_cart, order_service, inventory_service
):
    # Arrange
    # Simulate failure on reserve_stock for the first item
    inventory_service.reserve_stock.side_effect = Exception("Stock error")
    inventory_service.release_stock.return_value = None
    cart = sample_cart

    # Act & Assert
    with pytest.raises(Exception, match="Stock error"):
        order_service.checkout(cart)

    # Should not clear cart on failure
    assert not cart.is_empty
    # Should not save any order
    assert order_service._order_repo.count() == 0
    # Should not call release_stock since nothing reserved
    inventory_service.release_stock.assert_not_called()

    # Now simulate partial reservation: first call succeeds, second fails
    cart.clear()
    cart.add_item(Product(product_id="prod-1", name="Widget", price=10.0, stock=100), 1)
    cart.add_item(Product(product_id="prod-2", name="Gadget", price=5.0, stock=100), 1)
    inventory_service.reserve_stock.reset_mock()
    inventory_service.release_stock.reset_mock()
    call_count = 0

    def reserve_side_effect(pid, qty):
        nonlocal call_count
        call_count += 1
        if call_count == 2:
            raise Exception("Stock error")

    inventory_service.reserve_stock.side_effect = reserve_side_effect

    with pytest.raises(Exception, match="Stock error"):
        order_service.checkout(cart)

    # Should call release_stock for the first reserved item
    inventory_service.release_stock.assert_called_once_with("prod-1", 1)
    # Cart should not be cleared
    assert not cart.is_empty
    # No order saved
    assert order_service._order_repo.count() == 0


def test_checkout_invalid_discount_raises(
    sample_cart, order_service, inventory_service, discount_service
):
    # Arrange
    inventory_service.reserve_stock.return_value = None
    discount_service.calculate_discount.side_effect = InvalidDiscountError("bad code")
    cart = sample_cart

    # Act & Assert
    with pytest.raises(InvalidDiscountError):
        order_service.checkout(cart, discount_code="BADCODE")

    # Cart should not be cleared
    assert not cart.is_empty
    # No order saved
    assert order_service._order_repo.count() == 0


def test_get_order_success(order_service, sample_cart, inventory_service):
    # Arrange
    inventory_service.reserve_stock.return_value = None
    order = order_service.checkout(sample_cart)
    order_id = order.order_id

    # Act
    fetched = order_service.get_order(order_id)

    # Assert
    assert fetched.order_id == order_id
    assert fetched.status == OrderStatus.CONFIRMED


def test_get_order_not_found(order_service):
    # Act & Assert
    with pytest.raises(OrderNotFoundError):
        order_service.get_order("nonexistent-id")


def test_cancel_order_success(
    order_service, sample_cart, inventory_service, order_repository
):
    # Arrange
    inventory_service.reserve_stock.return_value = None
    inventory_service.release_stock.return_value = None
    order = order_service.checkout(sample_cart)
    order_id = order.order_id

    # Act
    cancelled = order_service.cancel_order(order_id)

    # Assert
    assert cancelled.status == OrderStatus.CANCELLED
    inventory_service.release_stock.assert_called_once_with("prod-1", 2)
    # Order status updated in repo
    assert order_repository.get(order_id).status == OrderStatus.CANCELLED


def test_cancel_order_already_cancelled(
    order_service, sample_cart, inventory_service
):
    # Arrange
    inventory_service.reserve_stock.return_value = None
    inventory_service.release_stock.return_value = None
    order = order_service.checkout(sample_cart)
    order_id = order.order_id
    # Cancel once
    order_service.cancel_order(order_id)
    inventory_service.release_stock.reset_mock()

    # Act
    cancelled = order_service.cancel_order(order_id)

    # Assert
    assert cancelled.status == OrderStatus.CANCELLED
    # Should not release stock again
    inventory_service.release_stock.assert_not_called()


def test_cancel_order_not_found(order_service):
    # Act & Assert
    with pytest.raises(OrderNotFoundError):
        order_service.cancel_order("missing-order-id")


def test_list_orders(order_service, sample_cart, inventory_service):
    # Arrange
    inventory_service.reserve_stock.return_value = None
    cart1 = sample_cart
    cart2 = Cart()
    cart2.add_item(Product(product_id="prod-2", name="Gadget", price=5.0, stock=100), 1)
    order1 = order_service.checkout(cart1)
    order2 = order_service.checkout(cart2)

    # Act
    orders = order_service.list_orders()

    # Assert
    assert len(orders) == 2
    order_ids = {o.order_id for o in orders}
    assert order1.order_id in order_ids
    assert order2.order_id in order_ids


def test_checkout_discount_boundary_conditions(
    sample_cart, order_service, inventory_service, discount_service
):
    # Arrange
    inventory_service.reserve_stock.return_value = None
    # Discount: 100% off, but max_discount_amount=15.0, order total=20.0
    from shopping_cart.services.discount_service import Discount, DiscountType

    discount = Discount(
        code="BIGSALE",
        discount_type=DiscountType.PERCENTAGE,
        value=100.0,
        min_order_amount=0.0,
        max_discount_amount=15.0,
    )
    discount_service.add_discount(discount)
    cart = sample_cart

    # Act
    order = order_service.checkout(cart, discount_code="BIGSALE")

    # Assert
    # Discount should be capped at 15.0, not 20.0
    assert order.discount_amount == 15.0
    assert order.final_total == 5.0

    # Now test fixed amount discount, more than order total
    discount2 = Discount(
        code="FREEALL",
        discount_type=DiscountType.FIXED_AMOUNT,
        value=100.0,
        min_order_amount=0.0,
    )
    discount_service.add_discount(discount2)
    cart2 = Cart()
    cart2.add_item(Product(product_id="prod-3", name="Thing", price=8.0, stock=100), 1)
    order2 = order_service.checkout(cart2, discount_code="FREEALL")
    assert order2.discount_amount == 8.0
    assert order2.final_total == 0.0


def test_checkout_discount_min_order_amount(
    sample_cart, order_service, inventory_service, discount_service
):
    # Arrange
    inventory_service.reserve_stock.return_value = None
    from shopping_cart.services.discount_service import Discount, DiscountType

    discount = Discount(
        code="MIN50",
        discount_type=DiscountType.PERCENTAGE,
        value=10.0,
        min_order_amount=50.0,
    )
    discount_service.add_discount(discount)
    cart = sample_cart  # total is 20.0

    # Act & Assert
    with pytest.raises(InvalidDiscountError):
        order_service.checkout(cart, discount_code="MIN50")

    # Cart should not be cleared
    assert not cart.is_empty
    assert order_service._order_repo.count() == 0
