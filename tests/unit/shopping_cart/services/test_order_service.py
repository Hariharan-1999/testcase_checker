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

class DummyCart:
    def __init__(self, items=None, total=0.0):
        self.items = items or []
        self.total = total
        self.is_empty = not bool(self.items)
        self.clear_called = False

    def clear(self):
        self.clear_called = True

class DummyOrder(Order):
    def __init__(self, order_id, items, total, discount_amount, status):
        self.order_id = order_id
        self.items = items
        self.total = total
        self.discount_amount = discount_amount
        self.status = status
        self.cancel_called = False

    def cancel(self):
        self.status = OrderStatus.CANCELLED
        self.cancel_called = True

@pytest.fixture
def mock_inventory():
    return MagicMock(spec=InventoryService)

@pytest.fixture
def mock_discount():
    return MagicMock(spec=DiscountService)

@pytest.fixture
def mock_order_repo():
    return MagicMock(spec=OrderRepository)

@pytest.fixture
def order_service(mock_order_repo, mock_inventory, mock_discount):
    return OrderService(
        order_repository=mock_order_repo,
        inventory_service=mock_inventory,
        discount_service=mock_discount,
    )

def make_cart_with_items(num_items=2, start_id=1, total=100.0):
    items = [DummyCartItem(str(i), i) for i in range(start_id, start_id+num_items)]
    return DummyCart(items=items, total=total)

def make_order(order_id, items, total, discount_amount, status):
    return DummyOrder(order_id, items, total, discount_amount, status)

def test_checkout_happy_path(order_service, mock_inventory, mock_discount, mock_order_repo):
    cart = make_cart_with_items()
    mock_discount.calculate_discount.return_value = 10.0

    # Patch Order to DummyOrder to check fields
    with patch("shopping_cart.services.order_service.Order", DummyOrder):
        order = order_service.checkout(cart, discount_code="PROMO10")

    # Assert inventory reserved for each item
    for item in cart.items:
        mock_inventory.reserve_stock.assert_any_call(item.product.product_id, item.quantity)
    # Assert discount applied
    mock_discount.calculate_discount.assert_called_once_with("PROMO10", cart.total)
    # Assert order saved
    mock_order_repo.save.assert_called_once()
    saved_order = mock_order_repo.save.call_args[0][0]
    assert isinstance(saved_order, DummyOrder)
    assert saved_order.discount_amount == 10.0
    # Assert cart cleared
    assert cart.clear_called
    # Assert returned order matches
    assert order.discount_amount == 10.0
    assert order.status == OrderStatus.CONFIRMED

def test_checkout_without_discount(order_service, mock_inventory, mock_discount, mock_order_repo):
    cart = make_cart_with_items()
    with patch("shopping_cart.services.order_service.Order", DummyOrder):
        order = order_service.checkout(cart)
    mock_discount.calculate_discount.assert_not_called()
    assert order.discount_amount == 0.0

def test_checkout_empty_cart_raises(order_service):
    cart = DummyCart(items=[], total=0.0)
    with pytest.raises(EmptyCartError):
        order_service.checkout(cart)

def test_checkout_inventory_reservation_failure_rolls_back(order_service, mock_inventory, mock_order_repo):
    cart = make_cart_with_items(num_items=3)
    # Fail on reserving the second item
    def reserve_side_effect(product_id, quantity):
        if product_id == cart.items[1].product.product_id:
            raise Exception("Inventory error")
    mock_inventory.reserve_stock.side_effect = reserve_side_effect

    with patch("shopping_cart.services.order_service.Order", DummyOrder):
        with pytest.raises(Exception, match="Inventory error"):
            order_service.checkout(cart)

    # First item reserved, then released after failure
    mock_inventory.reserve_stock.assert_any_call(cart.items[0].product.product_id, cart.items[0].quantity)
    mock_inventory.release_stock.assert_any_call(cart.items[0].product.product_id, cart.items[0].quantity)
    # No order saved, cart not cleared
    mock_order_repo.save.assert_not_called()
    assert not cart.clear_called

def test_checkout_inventory_reservation_failure_on_first_item(order_service, mock_inventory, mock_order_repo):
    cart = make_cart_with_items(num_items=2)
    mock_inventory.reserve_stock.side_effect = Exception("Inventory error")
    with patch("shopping_cart.services.order_service.Order", DummyOrder):
        with pytest.raises(Exception, match="Inventory error"):
            order_service.checkout(cart)
    # No release_stock called since nothing reserved
    mock_inventory.release_stock.assert_not_called()
    mock_order_repo.save.assert_not_called()
    assert not cart.clear_called

def test_checkout_discount_service_raises(order_service, mock_inventory, mock_discount, mock_order_repo):
    cart = make_cart_with_items()
    mock_discount.calculate_discount.side_effect = Exception("Discount error")
    with patch("shopping_cart.services.order_service.Order", DummyOrder):
        with pytest.raises(Exception, match="Discount error"):
            order_service.checkout(cart, discount_code="BADCODE")
    # Inventory reserved, but not released (discount failure is after reservation)
    for item in cart.items:
        mock_inventory.reserve_stock.assert_any_call(item.product.product_id, item.quantity)
    mock_inventory.release_stock.assert_not_called()
    mock_order_repo.save.assert_not_called()
    assert not cart.clear_called

def test_get_order_returns_order(order_service, mock_order_repo):
    order = make_order("order123", [], 0.0, 0.0, OrderStatus.CONFIRMED)
    mock_order_repo.get.return_value = order
    result = order_service.get_order("order123")
    mock_order_repo.get.assert_called_once_with("order123")
    assert result is order

def test_cancel_order_happy_path(order_service, mock_order_repo, mock_inventory):
    items = [DummyCartItem("p1", 2), DummyCartItem("p2", 1)]
    order = make_order("order456", items, 50.0, 0.0, OrderStatus.CONFIRMED)
    mock_order_repo.get.return_value = order

    result = order_service.cancel_order("order456")

    # Stock released for each item
    for item in items:
        mock_inventory.release_stock.assert_any_call(item.product.product_id, item.quantity)
    # Order status updated and saved
    assert order.status == OrderStatus.CANCELLED
    assert order.cancel_called
    mock_order_repo.save.assert_called_once_with(order)
    assert result is order

def test_cancel_order_already_cancelled(order_service, mock_order_repo, mock_inventory):
    items = [DummyCartItem("p1", 2)]
    order = make_order("order789", items, 20.0, 0.0, OrderStatus.CANCELLED)
    mock_order_repo.get.return_value = order

    result = order_service.cancel_order("order789")

    # No stock released, no save called
    mock_inventory.release_stock.assert_not_called()
    mock_order_repo.save.assert_not_called()
    assert result is order

def test_cancel_order_releases_stock_for_each_item(order_service, mock_order_repo, mock_inventory):
    items = [DummyCartItem("p1", 1), DummyCartItem("p2", 2), DummyCartItem("p3", 3)]
    order = make_order("order999", items, 100.0, 0.0, OrderStatus.CONFIRMED)
    mock_order_repo.get.return_value = order

    order_service.cancel_order("order999")

    expected_calls = [call(item.product.product_id, item.quantity) for item in items]
    mock_inventory.release_stock.assert_has_calls(expected_calls, any_order=True)

def test_list_orders_returns_all_orders(order_service, mock_order_repo):
    orders = [
        make_order("o1", [], 0.0, 0.0, OrderStatus.CONFIRMED),
        make_order("o2", [], 0.0, 0.0, OrderStatus.CANCELLED),
    ]
    mock_order_repo.get_all.return_value = orders
    result = order_service.list_orders()
    mock_order_repo.get_all.assert_called_once()
    assert result == orders

def test_checkout_cart_with_one_item(order_service, mock_inventory, mock_discount, mock_order_repo):
    cart = make_cart_with_items(num_items=1, total=15.0)
    mock_discount.calculate_discount.return_value = 0.0
    with patch("shopping_cart.services.order_service.Order", DummyOrder):
        order = order_service.checkout(cart)
    assert order.total == 15.0
    assert len(order.items) == 1
    assert order.discount_amount == 0.0

def test_checkout_cart_with_max_items(order_service, mock_inventory, mock_discount, mock_order_repo):
    # Simulate a large cart (boundary condition)
    max_items = 100
    cart = make_cart_with_items(num_items=max_items, total=1000.0)
    mock_discount.calculate_discount.return_value = 50.0
    with patch("shopping_cart.services.order_service.Order", DummyOrder):
        order = order_service.checkout(cart, discount_code="BIGSALE")
    assert len(order.items) == max_items
    assert order.discount_amount == 50.0
    mock_discount.calculate_discount.assert_called_once_with("BIGSALE", 1000.0)
    assert cart.clear_called

def test_cancel_order_with_no_items(order_service, mock_order_repo, mock_inventory):
    order = make_order("empty", [], 0.0, 0.0, OrderStatus.CONFIRMED)
    mock_order_repo.get.return_value = order
    result = order_service.cancel_order("empty")
    # No stock released
    mock_inventory.release_stock.assert_not_called()
    assert order.status == OrderStatus.CANCELLED
    assert result is order

def test_get_order_not_found(order_service, mock_order_repo):
    mock_order_repo.get.side_effect = OrderNotFoundError("not found")
    with pytest.raises(OrderNotFoundError):
        order_service.get_order("missing")

def test_cancel_order_not_found(order_service, mock_order_repo):
    mock_order_repo.get.side_effect = OrderNotFoundError("not found")
    with pytest.raises(OrderNotFoundError):
        order_service.cancel_order("missing")
