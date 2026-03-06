import pytest
from unittest.mock import Mock, patch

from shopping_cart.models.cart import Cart, CartItem
from shopping_cart.exceptions import InvalidQuantityError, ProductNotFoundError

# Helper to create a mock Product
def make_product(product_id="prod-1", price=10.0):
    product = Mock()
    product.product_id = product_id
    product.price = price
    return product

# -------------------------
# CartItem Tests
# -------------------------

def test_cartitem_happy_path():
    product = make_product("p1", 5.5)
    item = CartItem(product=product, quantity=2)
    assert item.product is product
    assert item.quantity == 2
    assert item.subtotal == 11.0

def test_cartitem_subtotal_rounding():
    product = make_product("p2", 2.333)
    item = CartItem(product=product, quantity=3)
    # 2.333 * 3 = 6.999, rounded to 7.0
    assert item.subtotal == 7.0

def test_cartitem_invalid_quantity_zero():
    product = make_product("p3", 1.0)
    with pytest.raises(InvalidQuantityError) as exc:
        CartItem(product=product, quantity=0)
    assert exc.value.args[0] == 0

def test_cartitem_invalid_quantity_negative():
    product = make_product("p4", 1.0)
    with pytest.raises(InvalidQuantityError) as exc:
        CartItem(product=product, quantity=-5)
    assert exc.value.args[0] == -5

# -------------------------
# Cart Properties
# -------------------------

def test_cart_properties_empty():
    cart = Cart()
    assert cart.items == []
    assert cart.total == 0.0
    assert cart.item_count == 0
    assert cart.is_empty is True
    assert len(cart) == 0

def test_cart_properties_with_items():
    cart = Cart()
    p1 = make_product("p1", 2.5)
    p2 = make_product("p2", 3.0)
    cart.add_item(p1, 2)  # 2*2.5=5.0
    cart.add_item(p2, 1)  # 1*3.0=3.0
    assert sorted([item.product.product_id for item in cart.items]) == ["p1", "p2"]
    assert cart.total == 8.0
    assert cart.item_count == 3
    assert cart.is_empty is False
    assert len(cart) == 2

# -------------------------
# Cart.add_item
# -------------------------

def test_cart_add_item_new_product():
    cart = Cart()
    product = make_product("p1", 4.0)
    item = cart.add_item(product, 3)
    assert item.product is product
    assert item.quantity == 3
    assert cart.items[0] is item
    assert cart.total == 12.0

def test_cart_add_item_existing_product_increments_quantity():
    cart = Cart()
    product = make_product("p1", 2.0)
    cart.add_item(product, 2)
    item = cart.add_item(product, 3)
    assert item.quantity == 5
    assert cart.total == 10.0

def test_cart_add_item_invalid_quantity_zero():
    cart = Cart()
    product = make_product("p1", 1.0)
    with pytest.raises(InvalidQuantityError) as exc:
        cart.add_item(product, 0)
    assert exc.value.args[0] == 0

def test_cart_add_item_invalid_quantity_negative():
    cart = Cart()
    product = make_product("p1", 1.0)
    with pytest.raises(InvalidQuantityError) as exc:
        cart.add_item(product, -2)
    assert exc.value.args[0] == -2

def test_cart_add_item_default_quantity():
    cart = Cart()
    product = make_product("p1", 5.0)
    item = cart.add_item(product)
    assert item.quantity == 1
    assert cart.total == 5.0

# -------------------------
# Cart.remove_item
# -------------------------

def test_cart_remove_item_happy_path():
    cart = Cart()
    product = make_product("p1", 2.0)
    cart.add_item(product, 2)
    removed = cart.remove_item("p1")
    assert removed.product is product
    assert cart.items == []
    assert cart.total == 0.0

def test_cart_remove_item_not_found():
    cart = Cart()
    with pytest.raises(ProductNotFoundError) as exc:
        cart.remove_item("not-in-cart")
    assert exc.value.args[0] == "not-in-cart"

def test_cart_remove_item_boundary_last_item():
    cart = Cart()
    product = make_product("p1", 1.0)
    cart.add_item(product, 1)
    cart.remove_item("p1")
    assert cart.is_empty

# -------------------------
# Cart.update_quantity
# -------------------------

def test_cart_update_quantity_happy_path():
    cart = Cart()
    product = make_product("p1", 3.0)
    cart.add_item(product, 2)
    updated = cart.update_quantity("p1", 5)
    assert updated.quantity == 5
    assert cart.total == 15.0

def test_cart_update_quantity_to_one():
    cart = Cart()
    product = make_product("p1", 2.0)
    cart.add_item(product, 4)
    updated = cart.update_quantity("p1", 1)
    assert updated.quantity == 1
    assert cart.total == 2.0

def test_cart_update_quantity_not_found():
    cart = Cart()
    with pytest.raises(ProductNotFoundError) as exc:
        cart.update_quantity("missing", 2)
    assert exc.value.args[0] == "missing"

def test_cart_update_quantity_invalid_zero():
    cart = Cart()
    product = make_product("p1", 1.0)
    cart.add_item(product, 2)
    with pytest.raises(InvalidQuantityError) as exc:
        cart.update_quantity("p1", 0)
    assert exc.value.args[0] == 0

def test_cart_update_quantity_invalid_negative():
    cart = Cart()
    product = make_product("p1", 1.0)
    cart.add_item(product, 2)
    with pytest.raises(InvalidQuantityError) as exc:
        cart.update_quantity("p1", -3)
    assert exc.value.args[0] == -3

# -------------------------
# Cart.get_item
# -------------------------

def test_cart_get_item_exists():
    cart = Cart()
    product = make_product("p1", 2.0)
    cart.add_item(product, 2)
    item = cart.get_item("p1")
    assert item is not None
    assert item.product is product

def test_cart_get_item_not_exists():
    cart = Cart()
    assert cart.get_item("not-there") is None

# -------------------------
# Cart.clear
# -------------------------

def test_cart_clear():
    cart = Cart()
    p1 = make_product("p1", 1.0)
    p2 = make_product("p2", 2.0)
    cart.add_item(p1, 2)
    cart.add_item(p2, 3)
    cart.clear()
    assert cart.items == []
    assert cart.total == 0.0
    assert cart.is_empty

# -------------------------
# Cart __len__ and __contains__
# -------------------------

def test_cart_len_and_contains():
    cart = Cart()
    p1 = make_product("p1", 1.0)
    p2 = make_product("p2", 2.0)
    cart.add_item(p1, 1)
    cart.add_item(p2, 1)
    assert len(cart) == 2
    assert "p1" in cart
    assert "p2" in cart
    assert "not-there" not in cart

def test_cart_repr():
    cart = Cart()
    assert repr(cart) == "Cart(line_items=0, total=0.0)"
    p1 = make_product("p1", 1.0)
    cart.add_item(p1, 2)
    # total = 2.0
    assert repr(cart) == "Cart(line_items=1, total=2.0)"

# -------------------------
# Reconciliation/Regression: add_item vs update_quantity
# -------------------------

def test_cart_add_item_and_update_quantity_equivalence():
    cart1 = Cart()
    cart2 = Cart()
    product = make_product("p1", 2.0)
    # Add 2, then add 3 more
    cart1.add_item(product, 2)
    cart1.add_item(product, 3)
    # Add 2, then update to 5
    cart2.add_item(product, 2)
    cart2.update_quantity("p1", 5)
    # Both should have same state
    assert cart1.get_item("p1").quantity == cart2.get_item("p1").quantity == 5
    assert cart1.total == cart2.total == 10.0
    assert cart1.item_count == cart2.item_count == 5
    assert sorted([item.product.product_id for item in cart1.items]) == sorted([item.product.product_id for item in cart2.items])
