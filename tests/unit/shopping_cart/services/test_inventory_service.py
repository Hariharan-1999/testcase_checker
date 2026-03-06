import pytest

from shopping_cart.services.inventory_service import InventoryService
from shopping_cart.exceptions import InsufficientStockError

@pytest.fixture
def inventory():
    return InventoryService()

def test_add_stock_happy_path(inventory):
    # Arrange
    product_id = "prod-1"
    # Act
    result = inventory.add_stock(product_id, 10)
    # Assert
    assert result == 10
    assert inventory.get_stock(product_id) == 10

def test_add_stock_accumulates_existing_stock(inventory):
    product_id = "prod-2"
    inventory.add_stock(product_id, 5)
    result = inventory.add_stock(product_id, 7)
    assert result == 12
    assert inventory.get_stock(product_id) == 12

def test_add_stock_zero_quantity(inventory):
    product_id = "prod-3"
    result = inventory.add_stock(product_id, 0)
    assert result == 0
    assert inventory.get_stock(product_id) == 0

def test_add_stock_negative_quantity_raises(inventory):
    product_id = "prod-4"
    with pytest.raises(ValueError, match="Cannot add negative stock."):
        inventory.add_stock(product_id, -1)

def test_get_stock_for_untracked_product_returns_zero(inventory):
    assert inventory.get_stock("unknown") == 0

def test_is_available_true_when_enough_stock(inventory):
    product_id = "prod-5"
    inventory.add_stock(product_id, 3)
    assert inventory.is_available(product_id, 2) is True

def test_is_available_false_when_insufficient_stock(inventory):
    product_id = "prod-6"
    inventory.add_stock(product_id, 1)
    assert inventory.is_available(product_id, 2) is False

def test_is_available_default_quantity_one(inventory):
    product_id = "prod-7"
    inventory.add_stock(product_id, 1)
    assert inventory.is_available(product_id) is True

def test_is_available_for_untracked_product(inventory):
    assert inventory.is_available("not-present", 1) is False

def test_reserve_stock_happy_path(inventory):
    product_id = "prod-8"
    inventory.add_stock(product_id, 5)
    remaining = inventory.reserve_stock(product_id, 3)
    assert remaining == 2
    assert inventory.get_stock(product_id) == 2

def test_reserve_stock_exact_quantity(inventory):
    product_id = "prod-9"
    inventory.add_stock(product_id, 4)
    remaining = inventory.reserve_stock(product_id, 4)
    assert remaining == 0
    assert inventory.get_stock(product_id) == 0

def test_reserve_stock_insufficient_raises(inventory):
    product_id = "prod-10"
    inventory.add_stock(product_id, 2)
    with pytest.raises(InsufficientStockError) as exc:
        inventory.reserve_stock(product_id, 3)
    assert exc.value.product_id == product_id
    assert exc.value.requested == 3
    assert exc.value.available == 2

def test_reserve_stock_untracked_product_raises(inventory):
    product_id = "prod-11"
    with pytest.raises(InsufficientStockError) as exc:
        inventory.reserve_stock(product_id, 1)
    assert exc.value.product_id == product_id
    assert exc.value.requested == 1
    assert exc.value.available == 0

def test_release_stock_happy_path(inventory):
    product_id = "prod-12"
    inventory.add_stock(product_id, 2)
    result = inventory.release_stock(product_id, 3)
    assert result == 5
    assert inventory.get_stock(product_id) == 5

def test_release_stock_untracked_product(inventory):
    product_id = "prod-13"
    result = inventory.release_stock(product_id, 4)
    assert result == 4
    assert inventory.get_stock(product_id) == 4

def test_release_stock_zero_quantity(inventory):
    product_id = "prod-14"
    inventory.add_stock(product_id, 2)
    result = inventory.release_stock(product_id, 0)
    assert result == 2
    assert inventory.get_stock(product_id) == 2

def test_clear_removes_all_stock(inventory):
    inventory.add_stock("prod-15", 10)
    inventory.add_stock("prod-16", 20)
    inventory.clear()
    assert inventory.get_stock("prod-15") == 0
    assert inventory.get_stock("prod-16") == 0
    assert inventory._stock == {}

def test_add_and_reserve_and_release_stock_reconciliation(inventory):
    product_id = "prod-17"
    inventory.add_stock(product_id, 10)
    inventory.reserve_stock(product_id, 4)
    inventory.release_stock(product_id, 2)
    assert inventory.get_stock(product_id) == 8

def test_multiple_products_independent_stock(inventory):
    inventory.add_stock("prod-A", 5)
    inventory.add_stock("prod-B", 7)
    inventory.reserve_stock("prod-A", 2)
    inventory.release_stock("prod-B", 3)
    assert inventory.get_stock("prod-A") == 3
    assert inventory.get_stock("prod-B") == 10

def test_reserve_stock_zero_quantity(inventory):
    product_id = "prod-18"
    inventory.add_stock(product_id, 5)
    remaining = inventory.reserve_stock(product_id, 0)
    assert remaining == 5
    assert inventory.get_stock(product_id) == 5

def test_is_available_zero_quantity_always_true(inventory):
    product_id = "prod-19"
    inventory.add_stock(product_id, 1)
    assert inventory.is_available(product_id, 0) is True
    assert inventory.is_available("not-present", 0) is True

def test_add_stock_large_quantity_boundary(inventory):
    product_id = "prod-20"
    large = 10**9
    result = inventory.add_stock(product_id, large)
    assert result == large
    assert inventory.get_stock(product_id) == large

def test_release_stock_large_quantity_boundary(inventory):
    product_id = "prod-21"
    large = 10**9
    result = inventory.release_stock(product_id, large)
    assert result == large
    assert inventory.get_stock(product_id) == large

def test_reserve_stock_more_than_int_max_raises(inventory):
    product_id = "prod-22"
    inventory.add_stock(product_id, 100)
    with pytest.raises(InsufficientStockError):
        inventory.reserve_stock(product_id, 2**63)  # much larger than available

def test_add_stock_multiple_times_and_clear(inventory):
    product_id = "prod-23"
    inventory.add_stock(product_id, 1)
    inventory.add_stock(product_id, 2)
    inventory.add_stock(product_id, 3)
    assert inventory.get_stock(product_id) == 6
    inventory.clear()
    assert inventory.get_stock(product_id) == 0
