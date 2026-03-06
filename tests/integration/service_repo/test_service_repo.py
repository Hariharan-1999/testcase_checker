import pytest

from shopping_cart.services.cart_service import CartService
from shopping_cart.services.inventory_service import InventoryService
from shopping_cart.repositories.product_repository import ProductRepository
from shopping_cart.models.cart import Cart, CartItem
from shopping_cart.models.product import Product
from shopping_cart.exceptions import (
    InsufficientStockError,
    InvalidQuantityError,
    ProductNotFoundError,
)


@pytest.fixture
def inventory_service():
    inv = InventoryService()
    inv.add_stock("p1", 10)
    inv.add_stock("p2", 5)
    return inv


@pytest.fixture
def product_repository():
    repo = ProductRepository()
    repo.add(Product(product_id="p1", name="Widget", price=9.99, category="gadgets"))
    repo.add(Product(product_id="p2", name="Gizmo", price=19.99, category="gadgets"))
    return repo


@pytest.fixture
def cart():
    return Cart()


@pytest.fixture
def cart_service(cart, product_repository, inventory_service):
    return CartService(cart, product_repository, inventory_service)


class TestCartService_InventoryIntegration:
    def test_add_to_cart_success(self, cart_service, inventory_service):
        # Arrange
        product_id = "p1"
        quantity = 3
        initial_stock = inventory_service.get_stock(product_id)
        # Act
        item = cart_service.add_to_cart(product_id, quantity)
        # Assert
        assert item.product.product_id == product_id
        assert item.quantity == quantity
        # Stock is not reserved at add_to_cart, so inventory unchanged
        assert inventory_service.get_stock(product_id) == initial_stock

    def test_add_to_cart_accumulates_quantity_and_checks_stock(self, cart_service, inventory_service):
        # Arrange
        product_id = "p1"
        inventory_service.add_stock(product_id, 2)  # Now total 12
        cart_service.add_to_cart(product_id, 5)
        # Act
        item = cart_service.add_to_cart(product_id, 6)
        # Assert
        assert item.quantity == 11
        assert inventory_service.get_stock(product_id) == 12  # Not reserved yet

    def test_add_to_cart_insufficient_stock(self, cart_service, inventory_service):
        # Arrange
        product_id = "p2"
        inventory_service.add_stock(product_id, 0)  # Now total 5
        cart_service.add_to_cart(product_id, 5)
        # Act & Assert
        with pytest.raises(InsufficientStockError) as exc:
            cart_service.add_to_cart(product_id, 1)
        assert exc.value.product_id == product_id
        assert exc.value.requested == 6
        assert exc.value.available == 5

    def test_add_to_cart_invalid_quantity(self, cart_service):
        # Arrange
        product_id = "p1"
        # Act & Assert
        with pytest.raises(InvalidQuantityError):
            cart_service.add_to_cart(product_id, 0)
        with pytest.raises(InvalidQuantityError):
            cart_service.add_to_cart(product_id, -2)

    def test_add_to_cart_product_not_found(self, cart_service):
        # Arrange
        product_id = "doesnotexist"
        # Act & Assert
        with pytest.raises(ProductNotFoundError):
            cart_service.add_to_cart(product_id, 1)

    def test_update_cart_quantity_success(self, cart_service, inventory_service):
        # Arrange
        product_id = "p1"
        cart_service.add_to_cart(product_id, 2)
        # Act
        item = cart_service.update_cart_quantity(product_id, 5)
        # Assert
        assert item.quantity == 5
        assert inventory_service.get_stock(product_id) == 10  # Not reserved

    def test_update_cart_quantity_insufficient_stock(self, cart_service, inventory_service):
        # Arrange
        product_id = "p2"
        cart_service.add_to_cart(product_id, 2)
        # Act & Assert
        with pytest.raises(InsufficientStockError) as exc:
            cart_service.update_cart_quantity(product_id, 10)
        assert exc.value.product_id == product_id
        assert exc.value.requested == 10
        assert exc.value.available == 5

    def test_update_cart_quantity_invalid(self, cart_service):
        # Arrange
        product_id = "p1"
        cart_service.add_to_cart(product_id, 2)
        # Act & Assert
        with pytest.raises(InvalidQuantityError):
            cart_service.update_cart_quantity(product_id, 0)
        with pytest.raises(InvalidQuantityError):
            cart_service.update_cart_quantity(product_id, -1)

    def test_update_cart_quantity_product_not_found(self, cart_service):
        # Arrange
        product_id = "p1"
        # Act & Assert
        with pytest.raises(ProductNotFoundError):
            cart_service.update_cart_quantity(product_id, 2)

    def test_remove_from_cart_success(self, cart_service):
        # Arrange
        product_id = "p1"
        cart_service.add_to_cart(product_id, 2)
        # Act
        item = cart_service.remove_from_cart(product_id)
        # Assert
        assert item.product.product_id == product_id
        assert cart_service.cart.is_empty

    def test_remove_from_cart_product_not_found(self, cart_service):
        # Arrange
        product_id = "p1"
        # Act & Assert
        with pytest.raises(ProductNotFoundError):
            cart_service.remove_from_cart(product_id)

    def test_clear_cart(self, cart_service):
        # Arrange
        cart_service.add_to_cart("p1", 2)
        cart_service.add_to_cart("p2", 1)
        # Act
        cart_service.clear_cart()
        # Assert
        assert cart_service.cart.is_empty

    def test_cart_total(self, cart_service):
        # Arrange
        cart_service.add_to_cart("p1", 2)  # 2 * 9.99 = 19.98
        cart_service.add_to_cart("p2", 1)  # 1 * 19.99 = 19.99
        # Act
        total = cart_service.get_cart_total()
        # Assert
        assert total == pytest.approx(39.97, abs=0.01)
