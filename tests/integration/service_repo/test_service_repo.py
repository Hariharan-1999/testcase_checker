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
def sample_product():
    return Product(
        product_id="P1",
        name="Widget",
        price=10.0,
        category="gadgets",
        description="A useful widget"
    )

@pytest.fixture
def another_product():
    return Product(
        product_id="P2",
        name="Gadget",
        price=20.0,
        category="gadgets",
        description="A fancy gadget"
    )

@pytest.fixture
def product_repository(sample_product, another_product):
    repo = ProductRepository()
    repo.add(sample_product)
    repo.add(another_product)
    return repo

@pytest.fixture
def inventory_service(sample_product, another_product):
    inv = InventoryService()
    inv.add_stock(sample_product.product_id, 5)
    inv.add_stock(another_product.product_id, 2)
    return inv

@pytest.fixture
def cart():
    return Cart()

@pytest.fixture
def cart_service(cart, product_repository, inventory_service):
    return CartService(cart, product_repository, inventory_service)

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

@pytest.fixture
def order_service(order_repository, inventory_service, discount_service):
    return OrderService(order_repository, inventory_service, discount_service)

# ---------------------------
# CartService <-> InventoryService <-> ProductRepository
# ---------------------------

class TestCartServiceInventoryRepoInteraction:
    def test_add_to_cart_success(self, cart_service, sample_product):
        # Arrange
        product_id = sample_product.product_id
        # Act
        item = cart_service.add_to_cart(product_id, 2)
        # Assert
        assert item.product.product_id == product_id
        assert item.quantity == 2
        assert cart_service.cart.item_count == 2

    def test_add_to_cart_accumulates_quantity(self, cart_service, sample_product):
        product_id = sample_product.product_id
        cart_service.add_to_cart(product_id, 1)
        item = cart_service.add_to_cart(product_id, 2)
        assert item.quantity == 3
        assert cart_service.cart.item_count == 3

    def test_add_to_cart_insufficient_stock(self, cart_service, sample_product):
        product_id = sample_product.product_id
        cart_service.add_to_cart(product_id, 5)
        with pytest.raises(InsufficientStockError):
            cart_service.add_to_cart(product_id, 1)

    def test_add_to_cart_invalid_quantity(self, cart_service, sample_product):
        with pytest.raises(InvalidQuantityError):
            cart_service.add_to_cart(sample_product.product_id, 0)
        with pytest.raises(InvalidQuantityError):
            cart_service.add_to_cart(sample_product.product_id, -2)

    def test_add_to_cart_product_not_found(self, cart_service):
        with pytest.raises(ProductNotFoundError):
            cart_service.add_to_cart("NON_EXISTENT", 1)

    def test_update_cart_quantity_success(self, cart_service, sample_product):
        cart_service.add_to_cart(sample_product.product_id, 2)
        item = cart_service.update_cart_quantity(sample_product.product_id, 3)
        assert item.quantity == 3
        assert cart_service.cart.item_count == 3

    def test_update_cart_quantity_insufficient_stock(self, cart_service, sample_product):
        cart_service.add_to_cart(sample_product.product_id, 2)
        with pytest.raises(InsufficientStockError):
            cart_service.update_cart_quantity(sample_product.product_id, 10)

    def test_update_cart_quantity_invalid(self, cart_service, sample_product):
        cart_service.add_to_cart(sample_product.product_id, 2)
        with pytest.raises(InvalidQuantityError):
            cart_service.update_cart_quantity(sample_product.product_id, 0)

    def test_remove_from_cart_success(self, cart_service, sample_product):
        cart_service.add_to_cart(sample_product.product_id, 2)
        item = cart_service.remove_from_cart(sample_product.product_id)
        assert item.product.product_id == sample_product.product_id
        assert cart_service.cart.is_empty

    def test_remove_from_cart_not_found(self, cart_service):
        with pytest.raises(ProductNotFoundError):
            cart_service.remove_from_cart("NON_EXISTENT")

    def test_clear_cart(self, cart_service, sample_product, another_product):
        cart_service.add_to_cart(sample_product.product_id, 1)
        cart_service.add_to_cart(another_product.product_id, 1)
        cart_service.clear_cart()
        assert cart_service.cart.is_empty

# ---------------------------
# OrderService <-> InventoryService <-> OrderRepository <-> DiscountService
# ---------------------------

class TestOrderServiceRepoInventoryDiscountInteraction:
    def test_checkout_success_no_discount(self, order_service, cart, sample_product, order_repository, inventory_service):
        # Arrange
        cart.add_item(sample_product, 2)
        initial_stock = inventory_service.get_stock(sample_product.product_id)
        # Act
        order = order_service.checkout(cart)
        # Assert
        assert order.order_id in order_repository._orders
        assert order.status == OrderStatus.CONFIRMED
        assert order.discount_amount == 0.0
        assert inventory_service.get_stock(sample_product.product_id) == initial_stock - 2
        assert cart.is_empty

    def test_checkout_success_with_percentage_discount(self, order_service, cart, sample_product, order_repository, inventory_service):
        cart.add_item(sample_product, 3)
        order = order_service.checkout(cart, discount_code="PERC10")
        assert order.discount_amount == 3.0  # 10% of $30, capped at $5.0
        assert order.final_total == 27.0
        assert order.status == OrderStatus.CONFIRMED

    def test_checkout_success_with_fixed_discount(self, order_service, cart, sample_product):
        cart.add_item(sample_product, 1)
        order = order_service.checkout(cart, discount_code="FIXED5")
        assert order.discount_amount == 5.0
        assert order.final_total == 5.0

    def test_checkout_empty_cart(self, order_service, cart):
        with pytest.raises(EmptyCartError):
            order_service.checkout(cart)

    def test_checkout_insufficient_stock_rollback(self, order_service, cart, sample_product, another_product, inventory_service):
        # Arrange
        cart.add_item(sample_product, 2)
        cart.add_item(another_product, 3)  # only 2 in stock, will fail
        orig_stock_p1 = inventory_service.get_stock(sample_product.product_id)
        orig_stock_p2 = inventory_service.get_stock(another_product.product_id)
        # Act
        with pytest.raises(InsufficientStockError):
            order_service.checkout(cart)
        # Assert: stock for both products unchanged (rollback)
        assert inventory_service.get_stock(sample_product.product_id) == orig_stock_p1
        assert inventory_service.get_stock(another_product.product_id) == orig_stock_p2

    def test_checkout_invalid_discount(self, order_service, cart, sample_product):
        cart.add_item(sample_product, 1)
        with pytest.raises(InvalidDiscountError):
            order_service.checkout(cart, discount_code="BADCODE")

    def test_checkout_discount_min_order(self, order_service, cart, sample_product, discount_service):
        # Add a discount with min_order_amount
        discount_service.add_discount(Discount(
            code="MIN50",
            discount_type=DiscountType.FIXED_AMOUNT,
            value=10.0,
            min_order_amount=50.0
        ))
        cart.add_item(sample_product, 2)  # $20 total
        with pytest.raises(InvalidDiscountError):
            order_service.checkout(cart, discount_code="MIN50")

    def test_cancel_order_releases_stock(self, order_service, cart, sample_product, order_repository, inventory_service):
        cart.add_item(sample_product, 2)
        order = order_service.checkout(cart)
        stock_after_checkout = inventory_service.get_stock(sample_product.product_id)
        # Act
        cancelled_order = order_service.cancel_order(order.order_id)
        # Assert
        assert cancelled_order.status == OrderStatus.CANCELLED
        assert inventory_service.get_stock(sample_product.product_id) == stock_after_checkout + 2
        # Cancelling again is idempotent
        cancelled_again = order_service.cancel_order(order.order_id)
        assert cancelled_again.status == OrderStatus.CANCELLED

    def test_get_order_success(self, order_service, cart, sample_product):
        cart.add_item(sample_product, 1)
        order = order_service.checkout(cart)
        fetched = order_service.get_order(order.order_id)
        assert fetched.order_id == order.order_id

    def test_get_order_not_found(self, order_service):
        with pytest.raises(OrderNotFoundError):
            order_service.get_order("NON_EXISTENT")

    def test_list_orders(self, order_service, cart, sample_product):
        cart.add_item(sample_product, 1)
        order1 = order_service.checkout(cart)
        cart.add_item(sample_product, 1)
        order2 = order_service.checkout(cart)
        orders = order_service.list_orders()
        assert len(orders) >= 2
        assert order1 in orders and order2 in orders

    def test_cancel_order_not_found(self, order_service):
        with pytest.raises(OrderNotFoundError):
            order_service.cancel_order("NON_EXISTENT")

    def test_cancel_order_already_cancelled(self, order_service, cart, sample_product):
        cart.add_item(sample_product, 1)
        order = order_service.checkout(cart)
        order_service.cancel_order(order.order_id)
        # Should not raise, should return same order
        cancelled = order_service.cancel_order(order.order_id)
        assert cancelled.status == OrderStatus.CANCELLED

# ---------------------------
# DiscountService <-> OrderService (integration via calculate_discount)
# ---------------------------

class TestDiscountServiceIntegration:
    def test_percentage_discount_capped(self, discount_service):
        amount = discount_service.calculate_discount("PERC10", 100.0)
        assert amount == 5.0  # capped at max_discount_amount

    def test_percentage_discount_not_capped(self, discount_service):
        amount = discount_service.calculate_discount("PERC10", 30.0)
        assert amount == 3.0

    def test_fixed_discount(self, discount_service):
        amount = discount_service.calculate_discount("FIXED5", 20.0)
        assert amount == 5.0

    def test_fixed_discount_cannot_exceed_total(self, discount_service):
        amount = discount_service.calculate_discount("FIXED5", 3.0)
        assert amount == 3.0

    def test_invalid_discount_code(self, discount_service):
        with pytest.raises(InvalidDiscountError):
            discount_service.calculate_discount("NOPE", 10.0)

    def test_negative_discount_value(self):
        with pytest.raises(InvalidDiscountError):
            Discount(
                code="BAD",
                discount_type=DiscountType.FIXED_AMOUNT,
                value=-1.0
            )

    def test_min_order_amount(self, discount_service):
        # Add a discount with min_order_amount
        discount_service.add_discount(Discount(
            code="MIN100",
            discount_type=DiscountType.FIXED_AMOUNT,
            value=10.0,
            min_order_amount=100.0
        ))
        with pytest.raises(InvalidDiscountError):
            discount_service.calculate_discount("MIN100", 50.0)
        assert discount_service.calculate_discount("MIN100", 150.0) == 10.0

# ---------------------------
# InventoryService <-> CartService (edge: release_stock, reserve_stock)
# ---------------------------

class TestInventoryServiceEdgeCases:
    def test_add_negative_stock_raises(self, inventory_service):
        with pytest.raises(ValueError):
            inventory_service.add_stock("P1", -1)

    def test_reserve_stock_success_and_release(self, inventory_service):
        inventory_service.add_stock("P3", 3)
        assert inventory_service.reserve_stock("P3", 2) == 1
        assert inventory_service.get_stock("P3") == 1
        assert inventory_service.release_stock("P3", 2) == 3

    def test_reserve_stock_insufficient(self, inventory_service):
        with pytest.raises(InsufficientStockError):
            inventory_service.reserve_stock("P1", 100)

    def test_release_stock_for_untracked_product(self, inventory_service):
        assert inventory_service.release_stock("UNTRACKED", 2) == 2
        assert inventory_service.get_stock("UNTRACKED") == 2

    def test_clear_inventory(self, inventory_service):
        inventory_service.clear()
        assert inventory_service.get_stock("P1") == 0
        assert inventory_service.get_stock("P2") == 0

# ---------------------------
# ProductRepository <-> CartService (integration: get, add, update, delete)
# ---------------------------

class TestProductRepositoryIntegration:
    def test_add_and_get_product(self, product_repository, sample_product):
        fetched = product_repository.get(sample_product.product_id)
        assert fetched == sample_product

    def test_update_product(self, product_repository, sample_product):
        updated = Product(
            product_id=sample_product.product_id,
            name="Widget Pro",
            price=15.0,
            category="gadgets"
        )
        product_repository.update(updated)
        fetched = product_repository.get(sample_product.product_id)
        assert fetched.name == "Widget Pro"
        assert fetched.price == 15.0

    def test_delete_product(self, product_repository, sample_product):
        product_repository.delete(sample_product.product_id)
        with pytest.raises(ProductNotFoundError):
            product_repository.get(sample_product.product_id)

    def test_exists_and_count(self, product_repository, sample_product, another_product):
        assert product_repository.exists(sample_product.product_id)
        assert product_repository.count() == 2

    def test_get_by_category(self, product_repository, sample_product, another_product):
        gadgets = product_repository.get_by_category("gadgets")
        assert sample_product in gadgets and another_product in gadgets

    def test_clear_repository(self, product_repository):
        product_repository.clear()
        assert product_repository.count() == 0

# ---------------------------
# OrderRepository <-> OrderService (integration: save, get, delete)
# ---------------------------

class TestOrderRepositoryIntegration:
    def test_save_and_get_order(self, order_repository, sample_product):
        order = Order(
            order_id="O1",
            items=[CartItem(product=sample_product, quantity=1)],
            total=10.0,
            status=OrderStatus.CONFIRMED
        )
        order_repository.save(order)
        fetched = order_repository.get("O1")
        assert fetched == order

    def test_delete_order(self, order_repository, sample_product):
        order = Order(
            order_id="O2",
            items=[CartItem(product=sample_product, quantity=1)],
            total=10.0,
            status=OrderStatus.CONFIRMED
        )
        order_repository.save(order)
        order_repository.delete("O2")
        with pytest.raises(OrderNotFoundError):
            order_repository.get("O2")

    def test_get_all_and_by_status(self, order_repository, sample_product):
        order1 = Order(
            order_id="O3",
            items=[CartItem(product=sample_product, quantity=1)],
            total=10.0,
            status=OrderStatus.CONFIRMED
        )
        order2 = Order(
            order_id="O4",
            items=[CartItem(product=sample_product, quantity=2)],
            total=20.0,
            status=OrderStatus.CANCELLED
        )
        order_repository.save(order1)
        order_repository.save(order2)
        all_orders = order_repository.get_all()
        assert order1 in all_orders and order2 in all_orders
        confirmed = order_repository.get_by_status(OrderStatus.CONFIRMED)
        assert order1 in confirmed and order2 not in confirmed
        cancelled = order_repository.get_by_status(OrderStatus.CANCELLED)
        assert order2 in cancelled and order1 not in cancelled

    def test_count_and_clear(self, order_repository, sample_product):
        order_repository.save(Order(
            order_id="O5",
            items=[CartItem(product=sample_product, quantity=1)],
            total=10.0,
            status=OrderStatus.CONFIRMED
        ))
        assert order_repository.count() == 1
        order_repository.clear()
        assert order_repository.count() == 0
