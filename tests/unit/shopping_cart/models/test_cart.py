import pytest
from unittest.mock import Mock, patch

from shopping_cart.models.cart import Cart, CartItem
from shopping_cart.exceptions import InvalidQuantityError, ProductNotFoundError

# Helper: deterministic mock Product
class DummyProduct:
    def __init__(self, product_id, price):
        self.product_id = product_id
        self.price = price

@pytest.fixture
def product_a():
    return DummyProduct("A", 10.00)

@pytest.fixture
def product_b():
    return DummyProduct("B", 5.25)

@pytest.fixture
def cart():
    return Cart()

def test_cartitem_happy_path(product_a):
    item = CartItem(product=product_a, quantity=2)
    assert item.product is product_a
    assert item.quantity == 2
    assert item.subtotal == 20.00

def test_cartitem_invalid_quantity_zero(product_a):
    with pytest.raises(InvalidQuantityError) as exc:
        CartItem(product=product_a, quantity=0)
    assert exc.value.args[0] == 0

def test_cartitem_invalid_quantity_negative(product_a):
    with pytest.raises(InvalidQuantityError) as exc:
        CartItem(product=product_a, quantity=-5)
    assert exc.value.args[0] == -5

def test_cartitem_subtotal_rounding():
    product = DummyProduct("C", 2.333)
    item = CartItem(product=product, quantity=3)
    assert item.subtotal == round(2.333 * 3, 2)

def test_cart_initial_state(cart):
    assert cart.items == []
    assert cart.total == 0.0
    assert cart.item_count == 0
    assert cart.is_empty
    assert len(cart) == 0

def test_cart_add_item_new(cart, product_a):
    item = cart.add_item(product_a, 3)
    assert item.product is product_a
    assert item.quantity == 3
    assert cart.items == [item]
    assert cart.total == 30.00
    assert cart.item_count == 3
    assert not cart.is_empty
    assert product_a.product_id in cart

def test_cart_add_item_existing_increments(cart, product_a):
    cart.add_item(product_a, 2)
    item = cart.add_item(product_a, 4)
    assert item.quantity == 6
    assert cart.total == 60.00
    assert cart.item_count == 6
    assert len(cart) == 1

def test_cart_add_item_invalid_quantity_zero(cart, product_a):
    with pytest.raises(InvalidQuantityError):
        cart.add_item(product_a, 0)

def test_cart_add_item_invalid_quantity_negative(cart, product_a):
    with pytest.raises(InvalidQuantityError):
        cart.add_item(product_a, -2)

def test_cart_remove_item_happy_path(cart, product_a):
    cart.add_item(product_a, 2)
    removed = cart.remove_item(product_a.product_id)
    assert removed.product is product_a
    assert cart.items == []
    assert cart.total == 0.0
    assert cart.is_empty
    assert product_a.product_id not in cart

def test_cart_remove_item_not_found(cart):
    with pytest.raises(ProductNotFoundError) as exc:
        cart.remove_item("nonexistent")
    assert exc.value.args[0] == "nonexistent"

def test_cart_update_quantity_happy_path(cart, product_a):
    cart.add_item(product_a, 2)
    updated = cart.update_quantity(product_a.product_id, 5)
    assert updated.quantity == 5
    assert cart.total == 50.00
    assert cart.item_count == 5

def test_cart_update_quantity_to_zero(cart, product_a):
    cart.add_item(product_a, 2)
    with pytest.raises(InvalidQuantityError):
        cart.update_quantity(product_a.product_id, 0)

def test_cart_update_quantity_negative(cart, product_a):
    cart.add_item(product_a, 2)
    with pytest.raises(InvalidQuantityError):
        cart.update_quantity(product_a.product_id, -3)

def test_cart_update_quantity_not_found(cart):
    with pytest.raises(ProductNotFoundError) as exc:
        cart.update_quantity("missing", 2)
    assert exc.value.args[0] == "missing"

def test_cart_get_item_found(cart, product_a):
    cart.add_item(product_a, 2)
    item = cart.get_item(product_a.product_id)
    assert isinstance(item, CartItem)
    assert item.product is product_a

def test_cart_get_item_not_found(cart):
    assert cart.get_item("unknown") is None

def test_cart_clear(cart, product_a, product_b):
    cart.add_item(product_a, 1)
    cart.add_item(product_b, 2)
    cart.clear()
    assert cart.items == []
    assert cart.total == 0.0
    assert cart.is_empty

def test_cart_len_and_contains(cart, product_a, product_b):
    cart.add_item(product_a, 1)
    cart.add_item(product_b, 2)
    assert len(cart) == 2
    assert product_a.product_id in cart
    assert product_b.product_id in cart
    assert "not_in_cart" not in cart

def test_cart_repr(cart, product_a):
    cart.add_item(product_a, 2)
    rep = repr(cart)
    assert "Cart(line_items=1" in rep
    assert "total=20.0" in rep

def test_cart_multiple_items_total_and_count(cart, product_a, product_b):
    cart.add_item(product_a, 2)  # 20.00
    cart.add_item(product_b, 3)  # 15.75
    assert cart.total == 35.75
    assert cart.item_count == 5
    assert len(cart) == 2

def test_cart_add_update_remove_reconciliation(cart, product_a, product_b):
    # Add A(2), B(3)
    cart.add_item(product_a, 2)
    cart.add_item(product_b, 3)
    total1 = cart.total
    # Remove B, add B(3) again
    cart.remove_item(product_b.product_id)
    cart.add_item(product_b, 3)
    total2 = cart.total
    assert total1 == total2
    # Update A to 5, then back to 2
    cart.update_quantity(product_a.product_id, 5)
    cart.update_quantity(product_a.product_id, 2)
    assert cart.total == total2

def test_cart_add_item_boundary_quantity_one(cart, product_a):
    item = cart.add_item(product_a, 1)
    assert item.quantity == 1
    assert cart.total == 10.00

def test_cart_repr_empty(cart):
    rep = repr(cart)
    assert "Cart(line_items=0" in rep
    assert "total=0.0" in rep
