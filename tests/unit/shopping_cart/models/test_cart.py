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
    return DummyProduct("B", 5.50)

@pytest.fixture
def cart():
    return Cart()

# ------------------- CartItem Tests -------------------

def test_cartitem_happy_path(product_a):
    item = CartItem(product=product_a, quantity=2)
    assert item.product is product_a
    assert item.quantity == 2
    assert item.subtotal == 20.00

def test_cartitem_subtotal_rounding():
    product = DummyProduct("C", 2.333)
    item = CartItem(product=product, quantity=3)
    assert item.subtotal == round(2.333 * 3, 2)

def test_cartitem_invalid_quantity_zero(product_a):
    with pytest.raises(InvalidQuantityError) as exc:
        CartItem(product=product_a, quantity=0)
    assert exc.value.args[0] == 0

def test_cartitem_invalid_quantity_negative(product_a):
    with pytest.raises(InvalidQuantityError) as exc:
        CartItem(product=product_a, quantity=-5)
    assert exc.value.args[0] == -5

# ------------------- Cart Properties -------------------

def test_cart_is_empty_initial(cart):
    assert cart.is_empty
    assert cart.item_count == 0
    assert cart.total == 0.0
    assert cart.items == []
    assert len(cart) == 0

def test_cart_repr(cart, product_a):
    cart.add_item(product_a, 2)
    rep = repr(cart)
    assert "Cart(line_items=1" in rep
    assert "total=20.0" in rep

# ------------------- Cart add_item -------------------

def test_cart_add_item_new(cart, product_a):
    item = cart.add_item(product_a, 3)
    assert item.product is product_a
    assert item.quantity == 3
    assert cart.item_count == 3
    assert cart.total == 30.0
    assert cart.items == [item]
    assert product_a.product_id in cart

def test_cart_add_item_existing_increments(cart, product_a):
    cart.add_item(product_a, 2)
    item = cart.add_item(product_a, 4)
    assert item.quantity == 6
    assert cart.item_count == 6
    assert cart.total == 60.0

def test_cart_add_item_invalid_quantity_zero(cart, product_a):
    with pytest.raises(InvalidQuantityError) as exc:
        cart.add_item(product_a, 0)
    assert exc.value.args[0] == 0

def test_cart_add_item_invalid_quantity_negative(cart, product_a):
    with pytest.raises(InvalidQuantityError) as exc:
        cart.add_item(product_a, -3)
    assert exc.value.args[0] == -3

def test_cart_add_multiple_products(cart, product_a, product_b):
    cart.add_item(product_a, 1)
    cart.add_item(product_b, 2)
    assert len(cart) == 2
    assert cart.item_count == 3
    assert cart.total == 10.00 + 2 * 5.50
    assert set(i.product.product_id for i in cart.items) == {"A", "B"}

# ------------------- Cart remove_item -------------------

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

def test_cart_remove_item_boundary(cart, product_a, product_b):
    cart.add_item(product_a, 1)
    cart.add_item(product_b, 1)
    cart.remove_item(product_a.product_id)
    assert len(cart) == 1
    assert product_b.product_id in cart
    assert product_a.product_id not in cart

# ------------------- Cart update_quantity -------------------

def test_cart_update_quantity_happy_path(cart, product_a):
    cart.add_item(product_a, 2)
    updated = cart.update_quantity(product_a.product_id, 5)
    assert updated.quantity == 5
    assert cart.item_count == 5
    assert cart.total == 50.0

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

def test_cart_update_quantity_not_found(cart):
    with pytest.raises(ProductNotFoundError) as exc:
        cart.update_quantity("missing", 3)
    assert exc.value.args[0] == "missing"

# ------------------- Cart get_item -------------------

def test_cart_get_item_exists(cart, product_a):
    cart.add_item(product_a, 2)
    item = cart.get_item(product_a.product_id)
    assert isinstance(item, CartItem)
    assert item.product is product_a

def test_cart_get_item_not_exists(cart):
    assert cart.get_item("notfound") is None

# ------------------- Cart clear -------------------

def test_cart_clear(cart, product_a, product_b):
    cart.add_item(product_a, 1)
    cart.add_item(product_b, 2)
    cart.clear()
    assert cart.is_empty
    assert cart.items == []
    assert cart.total == 0.0
    assert cart.item_count == 0

# ------------------- Cart __contains__ and __len__ -------------------

def test_cart_contains_and_len(cart, product_a, product_b):
    assert product_a.product_id not in cart
    cart.add_item(product_a, 1)
    cart.add_item(product_b, 1)
    assert product_a.product_id in cart
    assert product_b.product_id in cart
    assert len(cart) == 2

# ------------------- Regression: Equivalent Paths -------------------

def test_cart_equivalent_add_and_update(cart, product_a):
    # Add 1, then update to 3
    cart.add_item(product_a, 1)
    cart.update_quantity(product_a.product_id, 3)
    total1 = cart.total
    cart.clear()
    # Add 3 directly
    cart.add_item(product_a, 3)
    total2 = cart.total
    assert total1 == total2 == 30.0

# ------------------- Edge Cases -------------------

def test_cart_add_item_large_quantity(cart, product_a):
    cart.add_item(product_a, 99999)
    assert cart.item_count == 99999
    assert cart.total == 99999 * 10.0

def test_cart_update_quantity_large(cart, product_a):
    cart.add_item(product_a, 1)
    cart.update_quantity(product_a.product_id, 100000)
    assert cart.item_count == 100000
    assert cart.total == 100000 * 10.0

def test_cart_add_item_float_price_rounding(cart):
    product = DummyProduct("D", 0.33333)
    cart.add_item(product, 3)
    assert cart.total == round(0.33333 * 3, 2)
    assert cart.items[0].subtotal == round(0.33333 * 3, 2)
