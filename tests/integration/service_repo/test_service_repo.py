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

# ---------------------------
# Fixtures for deterministic data
# ---------------------------

@pytest.fixture
def product():
    return Product(product_id="p1", name="Widget", price=10.0, category="gadgets")

@pytest.fixture
def product2():
    return Product(product_id="p2", name="Gizmo", price=20.0, category="gadgets")

@pytest.fixture
def cart(product):
    c = Cart()
    c.add_item(product, 2)
    return c

@pytest.fixture
def empty_cart():
    return Cart()

@pytest.fixture
def product_repository(product, product2):
    repo = ProductRepository()
    repo.add(product)
    repo.add(product2)
    return repo

@pytest.fixture
def inventory_service(product, product2):
    inv = InventoryService()
    inv.add_stock(product.product_id, 10)
    inv.add_stock(product2.product_id, 5)
    return inv

@pytest.fixture
def order_repository():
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

# ---------------------------
# CartService <-> InventoryService/ProductRepository
# ---------------------------

class TestCartServiceIntegration:
    def test_add_to_cart_success(self, product_repository, inventory_service):
        # Arrange
        cart = Cart()
        service = CartService(cart, product_repository, inventory_service)
        # Act
        item = service.add_to_cart("p1", 2)
        # Assert
        assert item.product.product_id == "p1"
        assert item.quantity == 2
        assert cart.item_count == 2

    def test_add_to_cart_accumulates_quantity(self, product_repository, inventory_service):
        cart = Cart()
        service = CartService(cart, product_repository, inventory_service)
        service.add_to_cart("p1", 2)
        item = service.add_to_cart("p1", 3)
        assert item.quantity == 5
        assert cart.item_count == 5

    def test_add_to_cart_insufficient_stock(self, product_repository, inventory_service):
        cart = Cart()
        service = CartService(cart, product_repository, inventory_service)
        with pytest.raises(InsufficientStockError):
            service.add_to_cart("p1", 11)

    def test_add_to_cart_invalid_quantity(self, product_repository, inventory_service):
        cart = Cart()
        service = CartService(cart, product_repository, inventory_service)
        with pytest.raises(InvalidQuantityError):
            service.add_to_cart("p1", 0)
        with pytest.raises(InvalidQuantityError):
            service.add_to_cart("p1", -1)

    def test_add_to_cart_product_not_found(self, inventory_service):
        cart = Cart()
        repo = ProductRepository()
        service = CartService(cart, repo, inventory_service)
        with pytest.raises(ProductNotFoundError):
            service.add_to_cart("doesnotexist", 1)

    def test_update_cart_quantity_success(self, product_repository, inventory_service):
        cart = Cart()
        service = CartService(cart, product_repository, inventory_service)
        service.add_to_cart("p1", 2)
        item = service.update_cart_quantity("p1", 5)
        assert item.quantity == 5

    def test_update_cart_quantity_insufficient_stock(self, product_repository, inventory_service):
        cart = Cart()
        service = CartService(cart, product_repository, inventory_service)
        service.add_to_cart("p1", 2)
        with pytest.raises(InsufficientStockError):
            service.update_cart_quantity("p1", 20)

    def test_update_cart_quantity_invalid(self, product_repository, inventory_service):
        cart = Cart()
        service = CartService(cart, product_repository, inventory_service)
        service.add_to_cart("p1", 2)
        with pytest.raises(InvalidQuantityError):
            service.update_cart_quantity("p1", 0)

    def test_remove_from_cart_success(self, product_repository, inventory_service):
        cart = Cart()
        service = CartService(cart, product_repository, inventory_service)
        service.add_to_cart("p1", 2)
        item = service.remove_from_cart("p1")
        assert item.product.product_id == "p1"
        assert cart.is_empty

    def test_remove_from_cart_not_found(self, product_repository, inventory_service):
        cart = Cart()
        service = CartService(cart, product_repository, inventory_service)
        with pytest.raises(ProductNotFoundError):
            service.remove_from_cart("p1")

    def test_clear_cart(self, product_repository, inventory_service):
        cart = Cart()
        service = CartService(cart, product_repository, inventory_service)
        service.add_to_cart("p1", 2)
        service.clear_cart()
        assert cart.is_empty

    def test_get_cart_total(self, product_repository, inventory_service):
        cart = Cart()
        service = CartService(cart, product_repository, inventory_service)
        service.add_to_cart("p1", 2)
        service.add_to_cart("p2", 1)
        total = service.get_cart_total()
        assert total == 40.0  # 2*10 + 1*20

# ---------------------------
# OrderService <-> InventoryService/OrderRepository/DiscountService
# ---------------------------

class TestOrderServiceIntegration:
    def test_checkout_success(self, cart, order_repository, inventory_service, discount_service):
        # Arrange
        service = OrderService(order_repository, inventory_service, discount_service)
        # Act
        order = service.checkout(cart)
        # Assert
        assert order.order_id
        assert order.status == OrderStatus.CONFIRMED
        assert order.total == 20.0
        assert order.discount_amount == 0.0
        assert cart.is_empty
        # Inventory reduced
        assert inventory_service.get_stock("p1") == 8

    def test_checkout_with_discount_percentage(self, cart, order_repository, inventory_service, discount_service):
        service = OrderService(order_repository, inventory_service, discount_service)
        order = service.checkout(cart, discount_code="PERC10")
        assert order.discount_amount == 2.0  # 10% of 20.0, capped at 5.0
        assert order.final_total == 18.0

    def test_checkout_with_discount_fixed(self, cart, order_repository, inventory_service, discount_service):
        service = OrderService(order_repository, inventory_service, discount_service)
        order = service.checkout(cart, discount_code="FIXED5")
        assert order.discount_amount == 5.0
        assert order.final_total == 15.0

    def test_checkout_invalid_discount(self, cart, order_repository, inventory_service, discount_service):
        service = OrderService(order_repository, inventory_service, discount_service)
        with pytest.raises(InvalidDiscountError):
            service.checkout(cart, discount_code="BADCODE")

    def test_checkout_empty_cart(self, empty_cart, order_repository, inventory_service, discount_service):
        service = OrderService(order_repository, inventory_service, discount_service)
        with pytest.raises(EmptyCartError):
            service.checkout(empty_cart)

    def test_checkout_insufficient_stock_rollback(self, product, order_repository, discount_service):
        # Arrange
        cart = Cart()
        cart.add_item(product, 2)
        inventory_service = InventoryService()
        inventory_service.add_stock(product.product_id, 1)  # Not enough
        service = OrderService(order_repository, inventory_service, discount_service)
        # Patch release_stock to track calls
        with patch.object(inventory_service, "release_stock", wraps=inventory_service.release_stock) as mock_release:
            with pytest.raises(InsufficientStockError):
                service.checkout(cart)
            # Assert rollback attempted for reserved items (none in this case)
            assert mock_release.call_count == 0

    def test_checkout_partial_reservation_rollback(self, product, product2, order_repository, discount_service):
        # Arrange
        cart = Cart()
        cart.add_item(product, 1)
        cart.add_item(product2, 2)
        inventory_service = InventoryService()
        inventory_service.add_stock(product.product_id, 1)
        inventory_service.add_stock(product2.product_id, 1)  # Not enough for product2
        service = OrderService(order_repository, inventory_service, discount_service)
        with patch.object(inventory_service, "release_stock", wraps=inventory_service.release_stock) as mock_release:
            with pytest.raises(InsufficientStockError):
                service.checkout(cart)
            # Assert rollback for product1
            assert mock_release.call_count == 1
            mock_release.assert_called_with(product.product_id, 1)

    def test_cancel_order_releases_stock(self, cart, order_repository, inventory_service, discount_service):
        service = OrderService(order_repository, inventory_service, discount_service)
        order = service.checkout(cart)
        # Inventory now at 8
        assert inventory_service.get_stock("p1") == 8
        # Cancel order
        cancelled = service.cancel_order(order.order_id)
        assert cancelled.status == OrderStatus.CANCELLED
        # Inventory restored
        assert inventory_service.get_stock("p1") == 10

    def test_cancel_order_already_cancelled(self, cart, order_repository, inventory_service, discount_service):
        service = OrderService(order_repository, inventory_service, discount_service)
        order = service.checkout(cart)
        service.cancel_order(order.order_id)
        # Second cancel should be idempotent
        cancelled = service.cancel_order(order.order_id)
        assert cancelled.status == OrderStatus.CANCELLED

    def test_get_order_success(self, cart, order_repository, inventory_service, discount_service):
        service = OrderService(order_repository, inventory_service, discount_service)
        order = service.checkout(cart)
        fetched = service.get_order(order.order_id)
        assert fetched.order_id == order.order_id

    def test_get_order_not_found(self, order_repository, inventory_service, discount_service):
        service = OrderService(order_repository, inventory_service, discount_service)
        with pytest.raises(OrderNotFoundError):
            service.get_order("doesnotexist")

    def test_list_orders(self, cart, order_repository, inventory_service, discount_service):
        service = OrderService(order_repository, inventory_service, discount_service)
        order1 = service.checkout(cart)
        # Add another order
        cart2 = Cart()
        cart2.add_item(Product(product_id="p2", name="Gizmo", price=20.0), 1)
        inventory_service.add_stock("p2", 1)
        order2 = service.checkout(cart2)
        orders = service.list_orders()
        assert len(orders) == 2
        assert {o.order_id for o in orders} == {order1.order_id, order2.order_id}

# ---------------------------
# InventoryService <-> Internal state
# ---------------------------

class TestInventoryServiceInternal:
    def test_add_and_get_stock(self):
        inv = InventoryService()
        assert inv.get_stock("p1") == 0
        inv.add_stock("p1", 5)
        assert inv.get_stock("p1") == 5

    def test_add_stock_negative(self):
        inv = InventoryService()
        with pytest.raises(ValueError):
            inv.add_stock("p1", -1)

    def test_is_available(self):
        inv = InventoryService()
        inv.add_stock("p1", 3)
        assert inv.is_available("p1", 2)
        assert not inv.is_available("p1", 4)

    def test_reserve_and_release_stock(self):
        inv = InventoryService()
        inv.add_stock("p1", 5)
        inv.reserve_stock("p1", 3)
        assert inv.get_stock("p1") == 2
        inv.release_stock("p1", 2)
        assert inv.get_stock("p1") == 4

    def test_reserve_stock_insufficient(self):
        inv = InventoryService()
        inv.add_stock("p1", 2)
        with pytest.raises(InsufficientStockError):
            inv.reserve_stock("p1", 3)

    def test_clear(self):
        inv = InventoryService()
        inv.add_stock("p1", 2)
        inv.clear()
        assert inv.get_stock("p1") == 0
