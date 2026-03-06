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
    cart.total = 42.0
    return cart

@pytest.fixture
def mock_product():
    return Product(id="prod-1", name="Test Product", price=10.0)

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
    result = cart_service.add_to_cart("prod-1", 2)
    # Assert
    mock_product_repository.get.assert_called_once_with("prod-1")
    mock_cart.get_item.assert_called_once_with("prod-1")
    mock_inventory_service.is_available.assert_called_once_with("prod-1", 2)
    mock_cart.add_item.assert_called_once_with(mock_product, 2)
    assert isinstance(result, CartItem)
    assert result.product == mock_product
    assert result.quantity == 2

def test_add_to_cart_existing_item_accumulates_quantity(cart_service, mock_cart, mock_product_repository, mock_inventory_service, mock_product):
    # Arrange
    existing_item = CartItem(product=mock_product, quantity=3)
    mock_cart.get_item.return_value = existing_item
    mock_inventory_service.is_available.return_value = True
    mock_cart.add_item.return_value = CartItem(product=mock_product, quantity=5)
    # Act
    result = cart_service.add_to_cart("prod-1", 2)
    # Assert
    mock_inventory_service.is_available.assert_called_once_with("prod-1", 5)
    mock_cart.add_item.assert_called_once_with(mock_product, 2)
    assert result.quantity == 5

@pytest.mark.parametrize("quantity", [0, -1, -100])
def test_add_to_cart_invalid_quantity_raises(quantity, cart_service):
    # Act & Assert
    with pytest.raises(InvalidQuantityError) as exc:
        cart_service.add_to_cart("prod-1", quantity)
    assert exc.value.args[0] == quantity

def test_add_to_cart_product_not_found_raises(cart_service, mock_product_repository):
    # Arrange
    mock_product_repository.get.side_effect = ProductNotFoundError("prod-1")
    # Act & Assert
    with pytest.raises(ProductNotFoundError):
        cart_service.add_to_cart("prod-1", 1)

def test_add_to_cart_insufficient_stock_raises(cart_service, mock_cart, mock_inventory_service, mock_product):
    # Arrange
    mock_cart.get_item.return_value = None
    mock_inventory_service.is_available.return_value = False
    mock_inventory_service.get_stock.return_value = 1
    # Act & Assert
    with pytest.raises(InsufficientStockError) as exc:
        cart_service.add_to_cart("prod-1", 5)
    assert exc.value.product_id == "prod-1"
    assert exc.value.requested == 5
    assert exc.value.available == 1

def test_remove_from_cart_happy_path(cart_service, mock_cart):
    # Arrange
    removed_item = MagicMock(spec=CartItem)
    mock_cart.remove_item.return_value = removed_item
    # Act
    result = cart_service.remove_from_cart("prod-1")
    # Assert
    mock_cart.remove_item.assert_called_once_with("prod-1")
    assert result == removed_item

def test_update_cart_quantity_happy_path(cart_service, mock_cart, mock_inventory_service):
    # Arrange
    mock_inventory_service.is_available.return_value = True
    updated_item = MagicMock(spec=CartItem)
    mock_cart.update_quantity.return_value = updated_item
    # Act
    result = cart_service.update_cart_quantity("prod-1", 4)
    # Assert
    mock_inventory_service.is_available.assert_called_once_with("prod-1", 4)
    mock_cart.update_quantity.assert_called_once_with("prod-1", 4)
    assert result == updated_item

@pytest.mark.parametrize("quantity", [0, -5])
def test_update_cart_quantity_invalid_quantity_raises(cart_service, quantity):
    # Act & Assert
    with pytest.raises(InvalidQuantityError) as exc:
        cart_service.update_cart_quantity("prod-1", quantity)
    assert exc.value.args[0] == quantity

def test_update_cart_quantity_insufficient_stock_raises(cart_service, mock_inventory_service):
    # Arrange
    mock_inventory_service.is_available.return_value = False
    mock_inventory_service.get_stock.return_value = 2
    # Act & Assert
    with pytest.raises(InsufficientStockError) as exc:
        cart_service.update_cart_quantity("prod-1", 5)
    assert exc.value.product_id == "prod-1"
    assert exc.value.requested == 5
    assert exc.value.available == 2

def test_get_cart_total_returns_cart_total(cart_service, mock_cart):
    # Arrange
    mock_cart.total = 123.45
    # Act
    total = cart_service.get_cart_total()
    # Assert
    assert total == 123.45

def test_clear_cart_invokes_cart_clear(cart_service, mock_cart):
    # Act
    cart_service.clear_cart()
    # Assert
    mock_cart.clear.assert_called_once()

def test_cart_property_returns_cart(cart_service, mock_cart):
    # Act
    result = cart_service.cart
    # Assert
    assert result == mock_cart

def test_add_to_cart_and_update_cart_quantity_reconciliation(cart_service, mock_cart, mock_product_repository, mock_inventory_service, mock_product):
    # Arrange
    # Add 2, then update to 2: both should result in same stock check and quantity
    mock_cart.get_item.return_value = None
    mock_inventory_service.is_available.return_value = True
    mock_cart.add_item.return_value = CartItem(product=mock_product, quantity=2)
    mock_cart.update_quantity.return_value = CartItem(product=mock_product, quantity=2)
    # Act
    add_result = cart_service.add_to_cart("prod-1", 2)
    update_result = cart_service.update_cart_quantity("prod-1", 2)
    # Assert
    assert add_result.quantity == update_result.quantity == 2
    assert add_result.product == update_result.product == mock_product
