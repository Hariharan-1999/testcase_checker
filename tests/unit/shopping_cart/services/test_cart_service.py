import pytest
from unittest.mock import Mock, create_autospec, patch

from shopping_cart.services.cart_service import CartService
from shopping_cart.exceptions import (
    InsufficientStockError,
    InvalidQuantityError,
    ProductNotFoundError,
)
from shopping_cart.models.cart import Cart, CartItem
from shopping_cart.models.product import Product
from shopping_cart.repositories.product_repository import ProductRepository
from shopping_cart.services.inventory_service import InventoryService


@pytest.fixture
def product():
    return Product(id="prod-1", name="Test Product", price=10.0)


@pytest.fixture
def cart():
    cart = create_autospec(Cart, instance=True)
    cart.get_item.return_value = None
    cart.total = 0.0
    return cart


@pytest.fixture
def product_repository(product):
    repo = create_autospec(ProductRepository, instance=True)
    repo.get.side_effect = lambda pid: product if pid == product.id else ProductNotFoundError(pid)
    return repo


@pytest.fixture
def inventory_service():
    inv = create_autospec(InventoryService, instance=True)
    inv.is_available.return_value = True
    inv.get_stock.return_value = 10
    return inv


@pytest.fixture
def cart_service(cart, product_repository, inventory_service):
    return CartService(cart, product_repository, inventory_service)


def test_add_to_cart_happy_path(cart_service, cart, product_repository, inventory_service, product):
    # Arrange
    cart.get_item.return_value = None
    inventory_service.is_available.return_value = True
    cart.add_item.return_value = CartItem(product=product, quantity=2)

    # Act
    result = cart_service.add_to_cart(product.id, 2)

    # Assert
    product_repository.get.assert_called_once_with(product.id)
    inventory_service.is_available.assert_called_once_with(product.id, 2)
    cart.add_item.assert_called_once_with(product, 2)
    assert isinstance(result, CartItem)
    assert result.product == product
    assert result.quantity == 2


def test_add_to_cart_existing_item_accumulates_quantity(cart_service, cart, product_repository, inventory_service, product):
    # Arrange
    existing_item = CartItem(product=product, quantity=3)
    cart.get_item.return_value = existing_item
    inventory_service.is_available.return_value = True
    cart.add_item.return_value = CartItem(product=product, quantity=2)

    # Act
    result = cart_service.add_to_cart(product.id, 2)

    # Assert
    inventory_service.is_available.assert_called_once_with(product.id, 5)
    cart.add_item.assert_called_once_with(product, 2)
    assert isinstance(result, CartItem)


def test_add_to_cart_invalid_quantity_raises(cart_service):
    # Arrange/Act/Assert
    with pytest.raises(InvalidQuantityError) as exc:
        cart_service.add_to_cart("prod-1", 0)
    assert exc.value.args[0] == 0

    with pytest.raises(InvalidQuantityError) as exc:
        cart_service.add_to_cart("prod-1", -5)
    assert exc.value.args[0] == -5


def test_add_to_cart_product_not_found(cart_service, product_repository):
    # Arrange
    product_repository.get.side_effect = ProductNotFoundError("missing-prod")

    # Act/Assert
    with pytest.raises(ProductNotFoundError):
        cart_service.add_to_cart("missing-prod", 1)


def test_add_to_cart_insufficient_stock(cart_service, cart, product_repository, inventory_service, product):
    # Arrange
    cart.get_item.return_value = None
    inventory_service.is_available.return_value = False
    inventory_service.get_stock.return_value = 1

    # Act/Assert
    with pytest.raises(InsufficientStockError) as exc:
        cart_service.add_to_cart(product.id, 5)
    assert exc.value.product_id == product.id
    assert exc.value.requested == 5
    assert exc.value.available == 1


def test_remove_from_cart_happy_path(cart_service, cart):
    # Arrange
    cart.remove_item.return_value = CartItem(product=Mock(), quantity=1)

    # Act
    result = cart_service.remove_from_cart("prod-1")

    # Assert
    cart.remove_item.assert_called_once_with("prod-1")
    assert isinstance(result, CartItem)


def test_update_cart_quantity_happy_path(cart_service, cart, inventory_service):
    # Arrange
    inventory_service.is_available.return_value = True
    cart.update_quantity.return_value = CartItem(product=Mock(), quantity=4)

    # Act
    result = cart_service.update_cart_quantity("prod-1", 4)

    # Assert
    inventory_service.is_available.assert_called_once_with("prod-1", 4)
    cart.update_quantity.assert_called_once_with("prod-1", 4)
    assert isinstance(result, CartItem)
    assert result.quantity == 4


def test_update_cart_quantity_invalid_quantity_raises(cart_service):
    # Arrange/Act/Assert
    with pytest.raises(InvalidQuantityError) as exc:
        cart_service.update_cart_quantity("prod-1", 0)
    assert exc.value.args[0] == 0

    with pytest.raises(InvalidQuantityError) as exc:
        cart_service.update_cart_quantity("prod-1", -2)
    assert exc.value.args[0] == -2


def test_update_cart_quantity_insufficient_stock(cart_service, inventory_service):
    # Arrange
    inventory_service.is_available.return_value = False
    inventory_service.get_stock.return_value = 2

    # Act/Assert
    with pytest.raises(InsufficientStockError) as exc:
        cart_service.update_cart_quantity("prod-1", 5)
    assert exc.value.product_id == "prod-1"
    assert exc.value.requested == 5
    assert exc.value.available == 2


def test_get_cart_total_returns_cart_total(cart_service, cart):
    # Arrange
    cart.total = 42.5

    # Act
    total = cart_service.get_cart_total()

    # Assert
    assert total == 42.5


def test_clear_cart_invokes_cart_clear(cart_service, cart):
    # Arrange
    cart.clear = Mock()

    # Act
    cart_service.clear_cart()

    # Assert
    cart.clear.assert_called_once()
