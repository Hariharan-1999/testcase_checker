import pytest
from unittest.mock import MagicMock, create_autospec, patch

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
def mock_cart():
    cart = create_autospec(Cart, instance=True)
    cart.get_item.return_value = None
    cart.add_item.return_value = create_autospec(CartItem, instance=True)
    cart.remove_item.return_value = create_autospec(CartItem, instance=True)
    cart.update_quantity.return_value = create_autospec(CartItem, instance=True)
    cart.total = 42.0
    return cart

@pytest.fixture
def mock_product():
    product = create_autospec(Product, instance=True)
    product.id = "prod-1"
    return product

@pytest.fixture
def mock_product_repository(mock_product):
    repo = create_autospec(ProductRepository, instance=True)
    repo.get.return_value = mock_product
    return repo

@pytest.fixture
def mock_inventory_service():
    inv = create_autospec(InventoryService, instance=True)
    inv.is_available.return_value = True
    inv.get_stock.return_value = 10
    return inv

@pytest.fixture
def cart_service(mock_cart, mock_product_repository, mock_inventory_service):
    return CartService(
        cart=mock_cart,
        product_repository=mock_product_repository,
        inventory_service=mock_inventory_service,
    )

def test_add_to_cart_happy_path(cart_service, mock_cart, mock_product_repository, mock_inventory_service, mock_product):
    # Arrange
    mock_cart.get_item.return_value = None
    mock_inventory_service.is_available.return_value = True
    mock_cart.add_item.return_value = CartItem(product=mock_product, quantity=2)
    # Act
    item = cart_service.add_to_cart("prod-1", 2)
    # Assert
    mock_product_repository.get.assert_called_once_with("prod-1")
    mock_inventory_service.is_available.assert_called_once_with("prod-1", 2)
    mock_cart.add_item.assert_called_once_with(mock_product, 2)
    assert item.product == mock_product
    assert item.quantity == 2

def test_add_to_cart_existing_item_accumulates_quantity(cart_service, mock_cart, mock_product_repository, mock_inventory_service, mock_product):
    # Arrange
    existing_item = CartItem(product=mock_product, quantity=3)
    mock_cart.get_item.return_value = existing_item
    mock_inventory_service.is_available.return_value = True
    mock_cart.add_item.return_value = CartItem(product=mock_product, quantity=2)
    # Act
    item = cart_service.add_to_cart("prod-1", 2)
    # Assert
    mock_inventory_service.is_available.assert_called_once_with("prod-1", 5)
    mock_cart.add_item.assert_called_once_with(mock_product, 2)
    assert item.product == mock_product

def test_add_to_cart_invalid_quantity_raises(cart_service):
    # Arrange/Act/Assert
    with pytest.raises(InvalidQuantityError) as exc:
        cart_service.add_to_cart("prod-1", 0)
    assert exc.value.args[0] == 0

    with pytest.raises(InvalidQuantityError) as exc2:
        cart_service.add_to_cart("prod-1", -5)
    assert exc2.value.args[0] == -5

def test_add_to_cart_product_not_found(cart_service, mock_product_repository):
    # Arrange
    mock_product_repository.get.side_effect = ProductNotFoundError("prod-404")
    # Act/Assert
    with pytest.raises(ProductNotFoundError):
        cart_service.add_to_cart("prod-404", 1)

def test_add_to_cart_insufficient_stock(cart_service, mock_cart, mock_product_repository, mock_inventory_service, mock_product):
    # Arrange
    mock_cart.get_item.return_value = None
    mock_inventory_service.is_available.return_value = False
    mock_inventory_service.get_stock.return_value = 1
    # Act/Assert
    with pytest.raises(InsufficientStockError) as exc:
        cart_service.add_to_cart("prod-1", 5)
    assert exc.value.product_id == "prod-1"
    assert exc.value.requested == 5
    assert exc.value.available == 1

def test_remove_from_cart_happy_path(cart_service, mock_cart):
    # Arrange
    mock_cart.remove_item.return_value = CartItem(product=MagicMock(), quantity=2)
    # Act
    item = cart_service.remove_from_cart("prod-1")
    # Assert
    mock_cart.remove_item.assert_called_once_with("prod-1")
    assert isinstance(item, CartItem)

def test_update_cart_quantity_happy_path(cart_service, mock_cart, mock_inventory_service):
    # Arrange
    mock_inventory_service.is_available.return_value = True
    mock_cart.update_quantity.return_value = CartItem(product=MagicMock(), quantity=3)
    # Act
    item = cart_service.update_cart_quantity("prod-1", 3)
    # Assert
    mock_inventory_service.is_available.assert_called_once_with("prod-1", 3)
    mock_cart.update_quantity.assert_called_once_with("prod-1", 3)
    assert item.quantity == 3

def test_update_cart_quantity_invalid_quantity_raises(cart_service):
    # Arrange/Act/Assert
    with pytest.raises(InvalidQuantityError) as exc:
        cart_service.update_cart_quantity("prod-1", 0)
    assert exc.value.args[0] == 0

    with pytest.raises(InvalidQuantityError) as exc2:
        cart_service.update_cart_quantity("prod-1", -2)
    assert exc2.value.args[0] == -2

def test_update_cart_quantity_insufficient_stock(cart_service, mock_inventory_service):
    # Arrange
    mock_inventory_service.is_available.return_value = False
    mock_inventory_service.get_stock.return_value = 1
    # Act/Assert
    with pytest.raises(InsufficientStockError) as exc:
        cart_service.update_cart_quantity("prod-1", 5)
    assert exc.value.product_id == "prod-1"
    assert exc.value.requested == 5
    assert exc.value.available == 1

def test_get_cart_total_returns_cart_total(cart_service, mock_cart):
    # Arrange
    mock_cart.total = 123.45
    # Act
    total = cart_service.get_cart_total()
    # Assert
    assert total == 123.45

def test_clear_cart_invokes_cart_clear(cart_service, mock_cart):
    # Arrange
    # Act
    cart_service.clear_cart()
    # Assert
    mock_cart.clear.assert_called_once()

def test_cart_property_returns_cart(cart_service, mock_cart):
    # Arrange/Act
    cart = cart_service.cart
    # Assert
    assert cart is mock_cart

def test_add_to_cart_boundary_quantity_one(cart_service, mock_cart, mock_product_repository, mock_inventory_service, mock_product):
    # Arrange
    mock_cart.get_item.return_value = None
    mock_inventory_service.is_available.return_value = True
    mock_cart.add_item.return_value = CartItem(product=mock_product, quantity=1)
    # Act
    item = cart_service.add_to_cart("prod-1", 1)
    # Assert
    assert item.quantity == 1

def test_update_cart_quantity_boundary_quantity_one(cart_service, mock_cart, mock_inventory_service):
    # Arrange
    mock_inventory_service.is_available.return_value = True
    mock_cart.update_quantity.return_value = CartItem(product=MagicMock(), quantity=1)
    # Act
    item = cart_service.update_cart_quantity("prod-1", 1)
    # Assert
    assert item.quantity == 1

def test_add_to_cart_with_existing_item_and_zero_stock(cart_service, mock_cart, mock_product_repository, mock_inventory_service, mock_product):
    # Arrange
    existing_item = CartItem(product=mock_product, quantity=3)
    mock_cart.get_item.return_value = existing_item
    mock_inventory_service.is_available.return_value = False
    mock_inventory_service.get_stock.return_value = 3
    # Act/Assert
    with pytest.raises(InsufficientStockError) as exc:
        cart_service.add_to_cart("prod-1", 1)
    assert exc.value.product_id == "prod-1"
    assert exc.value.requested == 4
    assert exc.value.available == 3
