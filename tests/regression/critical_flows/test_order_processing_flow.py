import pytest
from unittest.mock import MagicMock, create_autospec, patch

from shopping_cart.services.order_service import OrderService
from shopping_cart.models.order import OrderStatus
from shopping_cart.exceptions import (
    EmptyCartError,
    InvalidDiscountError,
    OrderNotFoundError,
)
from shopping_cart.models.cart import Cart, CartItem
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
    repo = MagicMock()
    repo.save = MagicMock(side_effect=lambda order: order)
    repo.get = MagicMock()
    repo.get_all = MagicMock(return_value=[])
    return repo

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
    cart_total = sample_cart.total
    # Act
    order = order_service.checkout(sample_cart, discount_code="SAVE5")
    # Assert
    assert order.status == OrderStatus.CONFIRMED
    assert order.discount_amount == 5.0
    assert order.total == cart_total
    assert order.final_total == round(cart_total - 5.0, 2)
    assert len(order.items) == 1
    mock_inventory_service.reserve_stock.assert_called_with("prod-1", 2)
    mock_order_repository.save.assert_called_once()
    assert sample_cart.is_empty

def test_checkout_empty_cart_raises(order_service, empty_cart):
    # Arrange/Act/Assert
    with pytest.raises(EmptyCartError):
        order_service.checkout(empty_cart)

def test_checkout_inventory_reservation_failure_rolls_back(order_service, sample_cart, mock_inventory_service):
    # Arrange
    # Simulate failure on reserve_stock for the second call
    def reserve_side_effect(product_id, quantity):
        if product_id == "prod-1":
            raise Exception("Stock reservation failed")
    mock_inventory_service.reserve_stock.side_effect = reserve_side_effect
    # Act/Assert
    with pytest.raises(Exception, match="Stock reservation failed"):
        order_service.checkout(sample_cart)
    # Should have called release_stock to roll back
    mock_inventory_service.release_stock.assert_called_with("prod-1", 2)

def test_checkout_discount_invalid(order_service, sample_cart, mock_discount_service):
    # Arrange
    mock_discount_service.calculate_discount.side_effect = InvalidDiscountError("bad code")
    # Act/Assert
    with pytest.raises(InvalidDiscountError):
        order_service.checkout(sample_cart, discount_code="BADCODE")

def test_checkout_discount_min_order_not_met(order_service, sample_cart, mock_discount_service):
    # Arrange
    mock_discount_service.calculate_discount.side_effect = InvalidDiscountError("Order total $20.00 does not meet minimum $50.00 for code 'BIGSALE'")
    # Act/Assert
    with pytest.raises(InvalidDiscountError):
        order_service.checkout(sample_cart, discount_code="BIGSALE")

def test_checkout_discount_zero(order_service, sample_cart, mock_discount_service):
    # Arrange
    mock_discount_service.calculate_discount.return_value = 0.0
    # Act
    order = order_service.checkout(sample_cart, discount_code="NODEAL")
    # Assert
    assert order.discount_amount == 0.0
    assert order.final_total == order.total

def test_checkout_discount_full(order_service, sample_cart, mock_discount_service):
    # Arrange
    mock_discount_service.calculate_discount.return_value = sample_cart.total
    # Act
    order = order_service.checkout(sample_cart, discount_code="FREE")
    # Assert
    assert order.discount_amount == sample_cart.total
    assert order.final_total == 0.0

def test_cancel_order_happy_path(order_service, mock_order_repository, mock_inventory_service, sample_product):
    # Arrange
    cart_item = CartItem(product=sample_product, quantity=3)
    order = MagicMock()
    order.order_id = "order-1"
    order.items = [cart_item]
    order.status = OrderStatus.CONFIRMED
    order.cancel = MagicMock()
    mock_order_repository.get.return_value = order
    mock_order_repository.save.side_effect = lambda o: o
    # Act
    cancelled_order = order_service.cancel_order("order-1")
    # Assert
    mock_inventory_service.release_stock.assert_called_with("prod-1", 3)
    order.cancel.assert_called_once()
    mock_order_repository.save.assert_called_with(order)
    assert cancelled_order == order

def test_cancel_order_already_cancelled(order_service, mock_order_repository, mock_inventory_service, sample_product):
    # Arrange
    cart_item = CartItem(product=sample_product, quantity=1)
    order = MagicMock()
    order.order_id = "order-2"
    order.items = [cart_item]
    order.status = OrderStatus.CANCELLED
    order.cancel = MagicMock()
    mock_order_repository.get.return_value = order
    # Act
    result = order_service.cancel_order("order-2")
    # Assert
    mock_inventory_service.release_stock.assert_not_called()
    order.cancel.assert_not_called()
    assert result == order

def test_cancel_order_not_found(order_service, mock_order_repository):
    # Arrange
    mock_order_repository.get.side_effect = OrderNotFoundError("order-404")
    # Act/Assert
    with pytest.raises(OrderNotFoundError):
        order_service.cancel_order("order-404")

def test_get_order_success(order_service, mock_order_repository):
    # Arrange
    order = MagicMock()
    mock_order_repository.get.return_value = order
    # Act
    result = order_service.get_order("order-123")
    # Assert
    assert result == order
    mock_order_repository.get.assert_called_with("order-123")

def test_get_order_not_found(order_service, mock_order_repository):
    # Arrange
    mock_order_repository.get.side_effect = OrderNotFoundError("order-999")
    # Act/Assert
    with pytest.raises(OrderNotFoundError):
        order_service.get_order("order-999")

def test_list_orders(order_service, mock_order_repository):
    # Arrange
    orders = [MagicMock(), MagicMock()]
    mock_order_repository.get_all.return_value = orders
    # Act
    result = order_service.list_orders()
    # Assert
    assert result == orders
    mock_order_repository.get_all.assert_called_once()
