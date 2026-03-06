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
def mock_cart_item(mock_product):
    return CartItem(product=mock_product, quantity=2)

@pytest.fixture
def mock_product_repo(mock_product):
    repo = create_autospec(ProductRepository, instance=True)
    repo.get.return_value = mock_product
    return repo

@pytest.fixture
def mock_inventory():
    inv = create_autospec(InventoryService, instance=True)
    inv.is_available.return_value = True
    inv.get_stock.return_value = 10
    return inv

@pytest.fixture
def cart_service(mock_cart, mock_product_repo, mock_inventory):
    return CartService(
        cart=mock_cart,
        product_repository=mock_product_repo,
        inventory_service=mock_inventory,
    )

# ------------------- add_to_cart -------------------

def test_add_to_cart_happy_path(cart_service, mock_cart, mock_product_repo, mock_inventory, mock_product, mock_cart_item):
    mock_cart.get_item.return_value = None
    mock_cart.add_item.return_value = mock_cart_item

    result = cart_service.add_to_cart("prod-1", 2)

    mock_product_repo.get.assert_called_once_with("prod-1")
    mock_inventory.is_available.assert_called_once_with("prod-1", 2)
    mock_cart.add_item.assert_called_once_with(mock_product, 2)
    assert result == mock_cart_item

def test_add_to_cart_existing_item_accumulates_quantity(cart_service, mock_cart, mock_product_repo, mock_inventory, mock_product, mock_cart_item):
    existing_item = CartItem(product=mock_product, quantity=3)
    mock_cart.get_item.return_value = existing_item
    mock_cart.add_item.return_value = mock_cart_item

    result = cart_service.add_to_cart("prod-1", 2)

    mock_inventory.is_available.assert_called_once_with("prod-1", 5)
    mock_cart.add_item.assert_called_once_with(mock_product, 2)
    assert result == mock_cart_item

def test_add_to_cart_invalid_quantity_raises(cart_service):
    with pytest.raises(InvalidQuantityError) as exc:
        cart_service.add_to_cart("prod-1", 0)
    assert exc.value.args[0] == 0

    with pytest.raises(InvalidQuantityError) as exc:
        cart_service.add_to_cart("prod-1", -5)
    assert exc.value.args[0] == -5

def test_add_to_cart_product_not_found(cart_service, mock_product_repo):
    mock_product_repo.get.side_effect = ProductNotFoundError("prod-404")
    with pytest.raises(ProductNotFoundError):
        cart_service.add_to_cart("prod-404", 1)

def test_add_to_cart_insufficient_stock(cart_service, mock_cart, mock_product_repo, mock_inventory, mock_product):
    mock_cart.get_item.return_value = None
    mock_inventory.is_available.return_value = False
    mock_inventory.get_stock.return_value = 1

    with pytest.raises(InsufficientStockError) as exc:
        cart_service.add_to_cart("prod-1", 5)
    assert exc.value.product_id == "prod-1"
    assert exc.value.requested == 5
    assert exc.value.available == 1

def test_add_to_cart_existing_item_insufficient_stock(cart_service, mock_cart, mock_product_repo, mock_inventory, mock_product):
    existing_item = CartItem(product=mock_product, quantity=3)
    mock_cart.get_item.return_value = existing_item
    mock_inventory.is_available.return_value = False
    mock_inventory.get_stock.return_value = 4

    with pytest.raises(InsufficientStockError) as exc:
        cart_service.add_to_cart("prod-1", 2)
    assert exc.value.product_id == "prod-1"
    assert exc.value.requested == 5
    assert exc.value.available == 4

# ------------------- remove_from_cart -------------------

def test_remove_from_cart_happy_path(cart_service, mock_cart, mock_cart_item):
    mock_cart.remove_item.return_value = mock_cart_item
    result = cart_service.remove_from_cart("prod-1")
    mock_cart.remove_item.assert_called_once_with("prod-1")
    assert result == mock_cart_item

def test_remove_from_cart_item_not_in_cart(cart_service, mock_cart):
    mock_cart.remove_item.side_effect = ProductNotFoundError("prod-404")
    with pytest.raises(ProductNotFoundError):
        cart_service.remove_from_cart("prod-404")

# ------------------- update_cart_quantity -------------------

def test_update_cart_quantity_happy_path(cart_service, mock_cart, mock_inventory, mock_cart_item):
    mock_inventory.is_available.return_value = True
    mock_cart.update_quantity.return_value = mock_cart_item
    result = cart_service.update_cart_quantity("prod-1", 3)
    mock_inventory.is_available.assert_called_once_with("prod-1", 3)
    mock_cart.update_quantity.assert_called_once_with("prod-1", 3)
    assert result == mock_cart_item

def test_update_cart_quantity_invalid_quantity(cart_service):
    with pytest.raises(InvalidQuantityError) as exc:
        cart_service.update_cart_quantity("prod-1", 0)
    assert exc.value.args[0] == 0

    with pytest.raises(InvalidQuantityError) as exc:
        cart_service.update_cart_quantity("prod-1", -2)
    assert exc.value.args[0] == -2

def test_update_cart_quantity_insufficient_stock(cart_service, mock_inventory):
    mock_inventory.is_available.return_value = False
    mock_inventory.get_stock.return_value = 1
    with pytest.raises(InsufficientStockError) as exc:
        cart_service.update_cart_quantity("prod-1", 5)
    assert exc.value.product_id == "prod-1"
    assert exc.value.requested == 5
    assert exc.value.available == 1

def test_update_cart_quantity_item_not_in_cart(cart_service, mock_cart, mock_inventory):
    mock_inventory.is_available.return_value = True
    mock_cart.update_quantity.side_effect = ProductNotFoundError("prod-404")
    with pytest.raises(ProductNotFoundError):
        cart_service.update_cart_quantity("prod-404", 2)

# ------------------- get_cart_total -------------------

def test_get_cart_total_returns_cart_total(cart_service, mock_cart):
    mock_cart.total = 123.45
    result = cart_service.get_cart_total()
    assert result == 123.45

def test_get_cart_total_empty_cart(cart_service, mock_cart):
    mock_cart.total = 0.0
    result = cart_service.get_cart_total()
    assert result == 0.0

# ------------------- clear_cart -------------------

def test_clear_cart_calls_cart_clear(cart_service, mock_cart):
    cart_service.clear_cart()
    mock_cart.clear.assert_called_once_with()

# ------------------- property: cart -------------------

def test_cart_property_returns_cart_instance(cart_service, mock_cart):
    assert cart_service.cart is mock_cart
