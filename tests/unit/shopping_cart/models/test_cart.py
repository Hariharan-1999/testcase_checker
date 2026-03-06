import pytest
from unittest.mock import Mock, patch

from shopping_cart.models.cart import Cart, CartItem
from shopping_cart.exceptions import InvalidQuantityError, ProductNotFoundError

# Mock Product class for deterministic testing
class DummyProduct:
    def __init__(self, product_id, price):
        self.product_id = product_id
        self.price = price

@pytest.fixture
def product_a():
    return DummyProduct("A", 10.00)

@pytest.fixture
def product_b():
    return DummyProduct("B", 5.50)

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
        CartItem(product=product_a, quantity=-3)
    assert exc.value.args[0] == -3

def test_cartitem_subtotal_rounding(product_a):
    product_a.price = 2.333
    item = CartItem(product=product_a, quantity=3)
    assert item.subtotal == round(2.333 * 3, 2)

def test_cart_is_empty_initial(cart):
    assert cart.is_empty
    assert cart.items == []
    assert cart.total == 0.0
    assert cart.item_count == 0
    assert len(cart) == 0

def test_cart_add_item_happy_path(cart, product_a):
    item = cart.add_item(product_a, 2)
    assert item.product is product_a
    assert item.quantity == 2
    assert cart.items == [item]
    assert cart.total == 20.00
    assert cart.item_count == 2
    assert not cart.is_empty
    assert len(cart) == 1
    assert product_a.product_id in cart

def test_cart_add_item_default_quantity(cart, product_a):
    item = cart.add_item(product_a)
    assert item.quantity == 1
    assert cart.item_count == 1

def test_cart_add_item_invalid_quantity_zero(cart, product_a):
    with pytest.raises(InvalidQuantityError) as exc:
        cart.add_item(product_a, 0)
    assert exc.value.args[0] == 0

def test_cart_add_item_invalid_quantity_negative(cart, product_a):
    with pytest.raises(InvalidQuantityError) as exc:
        cart.add_item(product_a, -5)
    assert exc.value.args[0] == -5

def test_cart_add_item_increments_existing(cart, product_a):
    cart.add_item(product_a, 2)
    item = cart.add_item(product_a, 3)
    assert item.quantity == 5
    assert cart.item_count == 5
    assert cart.total == 50.00
    assert len(cart) == 1

def test_cart_add_multiple_different_products(cart, product_a, product_b):
    cart.add_item(product_a, 1)
    cart.add_item(product_b, 2)
    assert len(cart) == 2
    assert cart.item_count == 3
    assert cart.total == 10.00 + 2 * 5.50
    assert set(i.product.product_id for i in cart.items) == {"A", "B"}

def test_cart_remove_item_happy_path(cart, product_a):
    cart.add_item(product_a, 2)
    removed = cart.remove_item(product_a.product_id)
    assert removed.product is product_a
    assert cart.is_empty
    assert len(cart) == 0

def test_cart_remove_item_not_found(cart):
    with pytest.raises(ProductNotFoundError) as exc:
        cart.remove_item("nonexistent")
    assert exc.value.args[0] == "nonexistent"

def test_cart_update_quantity_happy_path(cart, product_a):
    cart.add_item(product_a, 2)
    updated = cart.update_quantity(product_a.product_id, 5)
    assert updated.quantity == 5
    assert cart.item_count == 5
    assert cart.total == 50.00

def test_cart_update_quantity_to_one(cart, product_a):
    cart.add_item(product_a, 3)
    updated = cart.update_quantity(product_a.product_id, 1)
    assert updated.quantity == 1
    assert cart.item_count == 1

def test_cart_update_quantity_invalid_zero(cart, product_a):
    cart.add_item(product_a, 2)
    with pytest.raises(InvalidQuantityError) as exc:
        cart.update_quantity(product_a.product_id, 0)
    assert exc.value.args[0] == 0

def test_cart_update_quantity_invalid_negative(cart, product_a):
    cart.add_item(product_a, 2)
    with pytest.raises(InvalidQuantityError) as exc:
        cart.update_quantity(product_a.product_id, -2)
    assert exc.value.args[0] == -2

def test_cart_update_quantity_product_not_found(cart):
    with pytest.raises(ProductNotFoundError) as exc:
        cart.update_quantity("missing", 2)
    assert exc.value.args[0] == "missing"

def test_cart_get_item_found(cart, product_a):
    cart.add_item(product_a, 2)
    item = cart.get_item(product_a.product_id)
    assert isinstance(item, CartItem)
    assert item.product is product_a

def test_cart_get_item_not_found(cart):
    assert cart.get_item("missing") is None

def test_cart_clear(cart, product_a, product_b):
    cart.add_item(product_a, 1)
    cart.add_item(product_b, 2)
    cart.clear()
    assert cart.is_empty
    assert cart.items == []
    assert cart.total == 0.0
    assert cart.item_count == 0
    assert len(cart) == 0

def test_cart_len_and_contains(cart, product_a, product_b):
    cart.add_item(product_a, 1)
    cart.add_item(product_b, 2)
    assert len(cart) == 2
    assert product_a.product_id in cart
    assert product_b.product_id in cart
    assert "nonexistent" not in cart

def test_cart_repr(cart, product_a):
    cart.add_item(product_a, 2)
    rep = repr(cart)
    assert rep.startswith("Cart(line_items=1, total=20.0)")

def test_cart_total_rounding(cart):
    p = DummyProduct("C", 2.333)
    cart.add_item(p, 3)
    assert cart.total == round(2.333 * 3, 2)

def test_cart_multiple_paths_equivalent(cart, product_a):
    # Add 2, then update to 5
    cart.add_item(product_a, 2)
    cart.update_quantity(product_a.product_id, 5)
    total1 = cart.total
    cart.clear()
    # Add 5 directly
    cart.add_item(product_a, 5)
    total2 = cart.total
    assert total1 == total2 == 50.00

def test_cart_edge_case_large_quantity(cart, product_a):
    large_qty = 10**6
    cart.add_item(product_a, large_qty)
    assert cart.item_count == large_qty
    assert cart.total == round(product_a.price * large_qty, 2)

def test_cart_edge_case_many_products():
    cart = Cart()
    for i in range(1000):
        p = DummyProduct(str(i), 1.0)
        cart.add_item(p, 1)
    assert cart.item_count == 1000
    assert cart.total == 1000.0
    assert len(cart) == 1000

def test_cart_repr_empty(cart):
    assert repr(cart) == "Cart(line_items=0, total=0.0)"
