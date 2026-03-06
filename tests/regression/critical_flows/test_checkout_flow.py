import pytest
from unittest.mock import MagicMock, patch

from shopping_cart.models.cart import Cart
from shopping_cart.models.product import Product
from shopping_cart.models.order import OrderStatus
from shopping_cart.services.order_service import OrderService
from shopping_cart.services.discount_service import Discount, DiscountType, DiscountService
from shopping_cart.services.inventory_service import InventoryService
from shopping_cart.repositories.order_repository import OrderRepository
from shopping_cart.exceptions import (
    EmptyCartError,
    InsufficientStockError,
    InvalidDiscountError,
)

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
def inventory_service(sample_products):
    inv = InventoryService()
    inv.add_stock("p1", 10)
    inv.add_stock("p2", 5)
    return inv

@pytest.fixture
def order_repository():
    return OrderRepository()

@pytest.fixture
def discount_service():
    ds = DiscountService()
    ds.add_discount(Discount(
        code="10PERCENT",
        discount_type=DiscountType.PERCENTAGE,
        value=10.0,
        min_order_amount=0.0,
        max_discount_amount=None,
    ))
    ds.add_discount(Discount(
        code="FIXED5",
        discount_type=DiscountType.FIXED_AMOUNT,
        value=5.0,
        min_order_amount=0.0,
        max_discount_amount=None,
    ))
    ds.add_discount(Discount(
        code="MIN50",
        discount_type=DiscountType.PERCENTAGE,
        value=20.0,
        min_order_amount=50.0,
        max_discount_amount=None,
    ))
    return ds

@pytest.fixture
def order_service(order_repository, inventory_service, discount_service):
    return OrderService(
        order_repository=order_repository,
        inventory_service=inventory_service,
        discount_service=discount_service,
    )

def test_checkout_happy_path(order_service, cart_with_items, order_repository, inventory_service):
    # Arrange
    cart = cart_with_items
    initial_stock_p1 = inventory_service.get_stock("p1")
    initial_stock_p2 = inventory_service.get_stock("p2")
    # Act
    order = order_service.checkout(cart)
    # Assert
    assert order.status == OrderStatus.CONFIRMED
    assert order.total == 40.0
    assert order.discount_amount == 0.0
    assert order.final_total == 40.0
    assert len(order.items) == 2
    assert cart.is_empty
    assert inventory_service.get_stock("p1") == initial_stock_p1 - 2
    assert inventory_service.get_stock("p2") == initial_stock_p2 - 1
    # Order is persisted
    assert order_repository.get(order.order_id) == order

def test_checkout_with_percentage_discount(order_service, cart_with_items):
    # Arrange
    cart = cart_with_items
    # Act
    order = order_service.checkout(cart, discount_code="10PERCENT")
    # Assert
    assert order.discount_amount == 4.0  # 10% of $40
    assert order.final_total == 36.0

def test_checkout_with_fixed_discount(order_service, cart_with_items):
    # Arrange
    cart = cart_with_items
    # Act
    order = order_service.checkout(cart, discount_code="FIXED5")
    # Assert
    assert order.discount_amount == 5.0
    assert order.final_total == 35.0

def test_checkout_with_discount_min_order_not_met(order_service, cart_with_items):
    # Arrange
    cart = cart_with_items
    # "MIN50" requires $50 minimum, cart total is $40
    # Act & Assert
    with pytest.raises(InvalidDiscountError) as excinfo:
        order_service.checkout(cart, discount_code="MIN50")
    assert "does not meet minimum" in str(excinfo.value)
    assert not cart.is_empty  # Cart should remain unchanged

def test_checkout_with_invalid_discount_code(order_service, cart_with_items):
    # Arrange
    cart = cart_with_items
    # Act & Assert
    with pytest.raises(InvalidDiscountError) as excinfo:
        order_service.checkout(cart, discount_code="BADCODE")
    assert "Unknown discount code" in str(excinfo.value)
    assert not cart.is_empty

def test_checkout_empty_cart_raises(order_service):
    # Arrange
    cart = Cart()
    # Act & Assert
    with pytest.raises(EmptyCartError):
        order_service.checkout(cart)

def test_checkout_insufficient_stock_raises_and_rolls_back(order_service, cart_with_items, inventory_service):
    # Arrange
    cart = cart_with_items
    # Remove all stock for p2 to force InsufficientStockError
    inventory_service._stock["p2"] = 0
    stock_before_p1 = inventory_service.get_stock("p1")
    stock_before_p2 = inventory_service.get_stock("p2")
    # Act & Assert
    with pytest.raises(InsufficientStockError):
        order_service.checkout(cart)
    # Stock for p1 and p2 should be unchanged (rollback)
    assert inventory_service.get_stock("p1") == stock_before_p1
    assert inventory_service.get_stock("p2") == stock_before_p2
    assert not cart.is_empty

def test_checkout_reserves_all_stock_and_clears_cart(order_service, cart_with_items, inventory_service):
    # Arrange
    cart = cart_with_items
    # Act
    order = order_service.checkout(cart)
    # Assert
    for item in order.items:
        assert inventory_service.get_stock(item.product.product_id) >= 0
    assert cart.is_empty

def test_checkout_multiple_orders_unique_ids(order_service, cart_with_items, inventory_service):
    # Arrange
    cart1 = cart_with_items
    cart2 = Cart()
    # Add different items to cart2
    p = Product(product_id="p3", name="Thing", price=5.0)
    inventory_service.add_stock("p3", 3)
    cart2.add_item(p, 3)
    # Act
    order1 = order_service.checkout(cart1)
    order2 = order_service.checkout(cart2)
    # Assert
    assert order1.order_id != order2.order_id
    assert order1.final_total != order2.final_total
    assert order1.items != order2.items

def test_checkout_discount_cannot_exceed_total(order_service, cart_with_items, discount_service):
    # Arrange
    cart = cart_with_items
    # Add a fixed discount greater than cart total
    discount_service.add_discount(Discount(
        code="BIGDISCOUNT",
        discount_type=DiscountType.FIXED_AMOUNT,
        value=100.0,
        min_order_amount=0.0,
        max_discount_amount=None,
    ))
    # Act
    order = order_service.checkout(cart, discount_code="BIGDISCOUNT")
    # Assert
    assert order.discount_amount == 40.0
    assert order.final_total == 0.0

def test_checkout_handles_inventory_reservation_exception_and_rolls_back(order_service, cart_with_items):
    # Arrange
    cart = cart_with_items
    # Patch inventory_service.reserve_stock to raise on second call
    orig_reserve_stock = order_service._inventory.reserve_stock
    call_count = {"count": 0}
    def flaky_reserve_stock(product_id, quantity):
        call_count["count"] += 1
        if call_count["count"] == 2:
            raise InsufficientStockError(product_id, quantity, 0)
        return orig_reserve_stock(product_id, quantity)
    order_service._inventory.reserve_stock = flaky_reserve_stock
    stock_before_p1 = order_service._inventory.get_stock("p1")
    stock_before_p2 = order_service._inventory.get_stock("p2")
    # Act & Assert
    with pytest.raises(InsufficientStockError):
        order_service.checkout(cart)
    # Assert rollback
    assert order_service._inventory.get_stock("p1") == stock_before_p1
    assert order_service._inventory.get_stock("p2") == stock_before_p2
    assert not cart.is_empty

def test_checkout_cart_cleared_even_with_discount(order_service, cart_with_items):
    # Arrange
    cart = cart_with_items
    # Act
    order = order_service.checkout(cart, discount_code="10PERCENT")
    # Assert
    assert cart.is_empty
    assert order.discount_amount == 4.0
    assert order.final_total == 36.0

def test_checkout_cart_not_cleared_on_failure(order_service, cart_with_items, inventory_service):
    # Arrange
    cart = cart_with_items
    inventory_service._stock["p2"] = 0
    # Act & Assert
    with pytest.raises(InsufficientStockError):
        order_service.checkout(cart)
    assert not cart.is_empty

def test_checkout_discount_service_exception_rolls_back(order_service, cart_with_items, inventory_service):
    # Arrange
    cart = cart_with_items
    # Patch discount_service.calculate_discount to raise
    order_service._discount.calculate_discount = MagicMock(side_effect=InvalidDiscountError("bad"))
    stock_before_p1 = inventory_service.get_stock("p1")
    stock_before_p2 = inventory_service.get_stock("p2")
    # Act & Assert
    with pytest.raises(InvalidDiscountError):
        order_service.checkout(cart, discount_code="ANY")
    # Assert rollback
    assert inventory_service.get_stock("p1") == stock_before_p1
    assert inventory_service.get_stock("p2") == stock_before_p2
    assert not cart.is_empty
