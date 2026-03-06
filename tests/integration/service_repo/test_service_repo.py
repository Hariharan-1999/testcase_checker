import pytest
from unittest.mock import MagicMock, create_autospec, patch

from shopping_cart.services.cart_service import CartService
from shopping_cart.services.inventory_service import InventoryService
from shopping_cart.services.order_service import OrderService
from shopping_cart.services.discount_service import DiscountService, Discount, DiscountType
from shopping_cart.repositories.product_repository import ProductRepository
from shopping_cart.repositories.order_repository import OrderRepository
from shopping_cart.models.cart import Cart, CartItem
from shopping_cart.models.product import Product
from shopping_cart.models.order import Order, OrderStatus
from shopping_cart.exceptions import (
    InsufficientStockError,
    InvalidQuantityError,
    ProductNotFoundError,
    EmptyCartError,
    InvalidDiscountError,
    OrderNotFoundError,
)

# --------------------------
# Fixtures and test data
# --------------------------

@pytest.fixture
def sample_products():
    return [
        Product(product_id="p1", name="Widget", price=10.0, category="gadgets"),
        Product(product_id="p2", name="Gizmo", price=20.0, category="gadgets"),
        Product(product_id="p3", name="Book", price=15.0, category="books"),
    ]

@pytest.fixture
def product_repo(sample_products):
    repo = ProductRepository()
    for p in sample_products:
        repo.add(p)
    return repo

@pytest.fixture
def inventory_service(sample_products):
    inv = InventoryService()
    for p in sample_products:
        inv.add_stock(p.product_id, 10)
    return inv

@pytest.fixture
def cart():
    return Cart()

@pytest.fixture
def cart_service(cart, product_repo, inventory_service):
    return CartService(cart, product_repo, inventory_service)

@pytest.fixture
def order_repo():
    return OrderRepository()

@pytest.fixture
def discount_service():
    ds = DiscountService()
    ds.add_discount(Discount(
        code="PERC10",
        discount_type=DiscountType.PERCENTAGE,
        value=10.0,
        min_order_amount=0.0,
        max_discount_amount=5.0
    ))
    ds.add_discount(Discount(
        code="FIXED5",
        discount_type=DiscountType.FIXED_AMOUNT,
        value=5.0,
        min_order_amount=0.0
    ))
    return ds

@pytest.fixture
def order_service(order_repo, inventory_service, discount_service):
    return OrderService(order_repo, inventory_service, discount_service)

# --------------------------
# CartService <-> InventoryService/ProductRepository
# --------------------------

def test_add_to_cart_success(cart_service, product_repo, inventory_service):
    # Arrange
    product_id = "p1"
    quantity = 2
    initial_stock = inventory_service.get_stock(product_id)
    # Act
    item = cart_service.add_to_cart(product_id, quantity)
    # Assert
    assert item.product.product_id == product_id
    assert item.quantity == quantity
    assert cart_service.cart.item_count == quantity
    assert inventory_service.get_stock(product_id) == initial_stock  # Stock not reserved yet

def test_add_to_cart_accumulates_quantity(cart_service, product_repo, inventory_service):
    product_id = "p1"
    cart_service.add_to_cart(product_id, 2)
    item = cart_service.add_to_cart(product_id, 3)
    assert item.quantity == 5
    assert cart_service.cart.item_count == 5

def test_add_to_cart_insufficient_stock(cart_service, product_repo, inventory_service):
    product_id = "p1"
    inventory_service._stock[product_id] = 3
    cart_service.add_to_cart(product_id, 2)
    with pytest.raises(InsufficientStockError):
        cart_service.add_to_cart(product_id, 2)  # Would require 4, only 3 in stock

def test_add_to_cart_invalid_quantity(cart_service):
    with pytest.raises(InvalidQuantityError):
        cart_service.add_to_cart("p1", 0)
    with pytest.raises(InvalidQuantityError):
        cart_service.add_to_cart("p1", -1)

def test_add_to_cart_product_not_found(cart_service):
    with pytest.raises(ProductNotFoundError):
        cart_service.add_to_cart("doesnotexist", 1)

def test_update_cart_quantity_success(cart_service, product_repo, inventory_service):
    product_id = "p2"
    cart_service.add_to_cart(product_id, 2)
    item = cart_service.update_cart_quantity(product_id, 5)
    assert item.quantity == 5
    assert cart_service.cart.item_count == 5

def test_update_cart_quantity_insufficient_stock(cart_service, product_repo, inventory_service):
    product_id = "p2"
    inventory_service._stock[product_id] = 3
    cart_service.add_to_cart(product_id, 2)
    with pytest.raises(InsufficientStockError):
        cart_service.update_cart_quantity(product_id, 4)

def test_update_cart_quantity_invalid(cart_service, product_repo):
    product_id = "p2"
    cart_service.add_to_cart(product_id, 2)
    with pytest.raises(InvalidQuantityError):
        cart_service.update_cart_quantity(product_id, 0)
    with pytest.raises(InvalidQuantityError):
        cart_service.update_cart_quantity(product_id, -2)

def test_remove_from_cart_success(cart_service, product_repo):
    product_id = "p3"
    cart_service.add_to_cart(product_id, 1)
    item = cart_service.remove_from_cart(product_id)
    assert item.product.product_id == product_id
    assert cart_service.cart.is_empty

def test_remove_from_cart_not_found(cart_service):
    with pytest.raises(ProductNotFoundError):
        cart_service.remove_from_cart("notincart")

def test_clear_cart(cart_service, product_repo):
    cart_service.add_to_cart("p1", 1)
    cart_service.add_to_cart("p2", 2)
    cart_service.clear_cart()
    assert cart_service.cart.is_empty

# --------------------------
# OrderService <-> InventoryService/OrderRepository/DiscountService
# --------------------------

def test_checkout_success(order_service, cart, product_repo, inventory_service):
    # Arrange
    product = product_repo.get("p1")
    cart.add_item(product, 3)
    initial_stock = inventory_service.get_stock("p1")
    # Act
    order = order_service.checkout(cart)
    # Assert
    assert order.status == OrderStatus.CONFIRMED
    assert order.items[0].product.product_id == "p1"
    assert order.items[0].quantity == 3
    assert inventory_service.get_stock("p1") == initial_stock - 3
    assert cart.is_empty

def test_checkout_with_discount(order_service, cart, product_repo, inventory_service, discount_service):
    product = product_repo.get("p2")
    cart.add_item(product, 2)
    order = order_service.checkout(cart, discount_code="PERC10")
    assert order.discount_amount == 4.0  # 10% of $40, capped at $5
    assert order.final_total == 36.0

def test_checkout_with_fixed_discount(order_service, cart, product_repo, inventory_service, discount_service):
    product = product_repo.get("p2")
    cart.add_item(product, 1)
    order = order_service.checkout(cart, discount_code="FIXED5")
    assert order.discount_amount == 5.0
    assert order.final_total == 15.0

def test_checkout_discount_invalid(order_service, cart, product_repo):
    product = product_repo.get("p1")
    cart.add_item(product, 1)
    with pytest.raises(InvalidDiscountError):
        order_service.checkout(cart, discount_code="BADCODE")

def test_checkout_empty_cart(order_service, cart):
    with pytest.raises(EmptyCartError):
        order_service.checkout(cart)

def test_checkout_insufficient_stock_rollback(order_service, cart, product_repo, inventory_service):
    # Arrange
    product1 = product_repo.get("p1")
    product2 = product_repo.get("p2")
    cart.add_item(product1, 2)
    cart.add_item(product2, 9)
    inventory_service._stock["p2"] = 5  # Not enough for product2
    initial_stock_p1 = inventory_service.get_stock("p1")
    initial_stock_p2 = inventory_service.get_stock("p2")
    # Act & Assert
    with pytest.raises(InsufficientStockError):
        order_service.checkout(cart)
    # Stock for product1 should be rolled back (unchanged)
    assert inventory_service.get_stock("p1") == initial_stock_p1
    assert inventory_service.get_stock("p2") == initial_stock_p2

def test_cancel_order_releases_stock(order_service, order_repo, inventory_service, product_repo):
    # Arrange
    product = product_repo.get("p1")
    order = Order(
        order_id="order123",
        items=[CartItem(product=product, quantity=4)],
        total=40.0,
        status=OrderStatus.CONFIRMED,
    )
    inventory_service._stock[product.product_id] = 1
    order_repo.save(order)
    # Act
    order_service.cancel_order("order123")
    # Assert
    assert inventory_service.get_stock(product.product_id) == 5  # 1 + 4 released
    assert order_repo.get("order123").status == OrderStatus.CANCELLED

def test_cancel_order_already_cancelled(order_service, order_repo, inventory_service, product_repo):
    product = product_repo.get("p2")
    order = Order(
        order_id="order456",
        items=[CartItem(product=product, quantity=2)],
        total=40.0,
        status=OrderStatus.CANCELLED,
    )
    inventory_service._stock[product.product_id] = 3
    order_repo.save(order)
    # Act
    result = order_service.cancel_order("order456")
    # Assert
    assert result.status == OrderStatus.CANCELLED
    assert inventory_service.get_stock(product.product_id) == 3  # No change

def test_get_order_success(order_service, order_repo, product_repo):
    product = product_repo.get("p3")
    order = Order(
        order_id="order789",
        items=[CartItem(product=product, quantity=1)],
        total=15.0,
        status=OrderStatus.CONFIRMED,
    )
    order_repo.save(order)
    fetched = order_service.get_order("order789")
    assert fetched.order_id == "order789"
    assert fetched.status == OrderStatus.CONFIRMED

def test_get_order_not_found(order_service):
    with pytest.raises(OrderNotFoundError):
        order_service.get_order("doesnotexist")

def test_list_orders(order_service, order_repo, product_repo):
    product = product_repo.get("p1")
    order1 = Order(
        order_id="o1",
        items=[CartItem(product=product, quantity=1)],
        total=10.0,
        status=OrderStatus.CONFIRMED,
    )
    order2 = Order(
        order_id="o2",
        items=[CartItem(product=product, quantity=2)],
        total=20.0,
        status=OrderStatus.SHIPPED,
    )
    order_repo.save(order1)
    order_repo.save(order2)
    orders = order_service.list_orders()
    assert len(orders) == 2
    assert set(o.order_id for o in orders) == {"o1", "o2"}
    assert any(o.status == OrderStatus.SHIPPED for o in orders)
    assert any(o.status == OrderStatus.CONFIRMED for o in orders)
