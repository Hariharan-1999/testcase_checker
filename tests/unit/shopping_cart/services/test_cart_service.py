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
    return Product(id="prod-1", name="Widget", price=10.0)

@pytest.fixture
def cart_item(product):
    return CartItem(product=product, quantity=2)

@pytest.fixture
def cart():
    cart = create_autospec(Cart, instance=True)
    cart.get_item.return_value = None
    cart.total = 20.0
    return cart

@pytest.fixture
def product_repository(product):
    repo = create_autospec(ProductRepository, instance=True)
    repo.get.return_value = product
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
    cart.get_item.return_value = None
    cart.add_item.return_value = CartItem(product=product, quantity=1)
    result = cart_service.add_to_cart("prod-1", 1)
    assert isinstance(result, CartItem)
    assert result.product == product
    assert result.quantity == 1
    product_repository.get.assert_called_once_with("prod-1")
    inventory_service.is_available.assert_called_once_with("prod-1", 1)
    cart.add_item.assert_called_once_with(product, 1)

def test_add_to_cart_existing_item_accumulates_quantity(cart_service, cart, product_repository, inventory_service, product):
    existing_item = CartItem(product=product, quantity=2)
    cart.get_item.return_value = existing_item
    cart.add_item.return_value = CartItem(product=product, quantity=3)
    result = cart_service.add_to_cart("prod-1", 1)
    inventory_service.is_available.assert_called_once_with("prod-1", 3)
    assert result.quantity == 3

def test_add_to_cart_invalid_quantity_raises(cart_service):
    with pytest.raises(InvalidQuantityError) as exc:
        cart_service.add_to_cart("prod-1", 0)
    assert exc.value.args[0] == 0

def test_add_to_cart_negative_quantity_raises(cart_service):
    with pytest.raises(InvalidQuantityError) as exc:
        cart_service.add_to_cart("prod-1", -5)
    assert exc.value.args[0] == -5

def test_add_to_cart_product_not_found(cart_service, product_repository):
    product_repository.get.side_effect = ProductNotFoundError("prod-404")
    with pytest.raises(ProductNotFoundError):
        cart_service.add_to_cart("prod-404", 1)
    product_repository.get.assert_called_once_with("prod-404")

def test_add_to_cart_insufficient_stock(cart_service, cart, product_repository, inventory_service, product):
    cart.get_item.return_value = None
    inventory_service.is_available.return_value = False
    inventory_service.get_stock.return_value = 2
    with pytest.raises(InsufficientStockError) as exc:
        cart_service.add_to_cart("prod-1", 5)
    assert exc.value.product_id == "prod-1"
    assert exc.value.requested == 5
    assert exc.value.available == 2
    inventory_service.is_available.assert_called_once_with("prod-1", 5)
    inventory_service.get_stock.assert_called_once_with("prod-1")

def test_remove_from_cart_delegates(cart_service, cart):
    cart.remove_item.return_value = "removed"
    result = cart_service.remove_from_cart("prod-1")
    cart.remove_item.assert_called_once_with("prod-1")
    assert result == "removed"

def test_update_cart_quantity_happy_path(cart_service, cart, inventory_service):
    cart.update_quantity.return_value = "updated"
    inventory_service.is_available.return_value = True
    result = cart_service.update_cart_quantity("prod-1", 3)
    inventory_service.is_available.assert_called_once_with("prod-1", 3)
    cart.update_quantity.assert_called_once_with("prod-1", 3)
    assert result == "updated"

def test_update_cart_quantity_invalid_quantity(cart_service):
    with pytest.raises(InvalidQuantityError) as exc:
        cart_service.update_cart_quantity("prod-1", 0)
    assert exc.value.args[0] == 0

def test_update_cart_quantity_negative(cart_service):
    with pytest.raises(InvalidQuantityError) as exc:
        cart_service.update_cart_quantity("prod-1", -2)
    assert exc.value.args[0] == -2

def test_update_cart_quantity_insufficient_stock(cart_service, inventory_service):
    inventory_service.is_available.return_value = False
    inventory_service.get_stock.return_value = 1
    with pytest.raises(InsufficientStockError) as exc:
        cart_service.update_cart_quantity("prod-1", 5)
    assert exc.value.product_id == "prod-1"
    assert exc.value.requested == 5
    assert exc.value.available == 1
    inventory_service.is_available.assert_called_once_with("prod-1", 5)
    inventory_service.get_stock.assert_called_once_with("prod-1")

def test_get_cart_total(cart_service, cart):
    cart.total = 42.5
    assert cart_service.get_cart_total() == 42.5

def test_clear_cart(cart_service, cart):
    cart_service.clear_cart()
    cart.clear.assert_called_once_with()

def test_cart_property_returns_cart(cart_service, cart):
    assert cart_service.cart is cart

def test_add_to_cart_boundary_stock(cart_service, cart, product_repository, inventory_service, product):
    # Edge: available stock exactly matches requested
    cart.get_item.return_value = None
    inventory_service.is_available.return_value = True
    inventory_service.get_stock.return_value = 5
    cart.add_item.return_value = CartItem(product=product, quantity=5)
    result = cart_service.add_to_cart("prod-1", 5)
    assert result.quantity == 5
    inventory_service.is_available.assert_called_once_with("prod-1", 5)

def test_update_cart_quantity_boundary_stock(cart_service, cart, inventory_service):
    # Edge: available stock exactly matches requested
    inventory_service.is_available.return_value = True
    inventory_service.get_stock.return_value = 3
    cart.update_quantity.return_value = "updated"
    result = cart_service.update_cart_quantity("prod-1", 3)
    assert result == "updated"
    inventory_service.is_available.assert_called_once_with("prod-1", 3)
