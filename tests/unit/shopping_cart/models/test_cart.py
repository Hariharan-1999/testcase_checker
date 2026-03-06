import pytest
from unittest.mock import Mock, patch

from shopping_cart.models.cart import Cart, CartItem
from shopping_cart.exceptions import InvalidQuantityError, ProductNotFoundError

# Helper to create a mock Product
def make_product(product_id="prod-1", price=10.0, name="Test Product"):
    product = Mock()
    product.product_id = product_id
    product.price = price
    product.name = name
    return product

# ------------------------
# CartItem tests
# ------------------------

def test_cart_item_happy_path():
    product = make_product(price=19.99)
    item = CartItem(product=product, quantity=2)
    assert item.product is product
    assert item.quantity == 2
    assert item.subtotal == round(19.99 * 2, 2)

def test_cart_item_invalid_quantity_zero():
    product = make_product()
    with pytest.raises(InvalidQuantityError) as exc:
        CartItem(product=product, quantity=0)
    assert exc.value.args[0] == 0

def test_cart_item_invalid_quantity_negative():
    product = make_product()
    with pytest.raises(InvalidQuantityError) as exc:
        CartItem(product=product, quantity=-5)
    assert exc.value.args[0] == -5

def test_cart_item_subtotal_rounding():
    product = make_product(price=2.555)
    item = CartItem(product=product, quantity=2)
    assert item.subtotal == round(2.555 * 2, 2)

# ------------------------
# Cart tests
# ------------------------

def test_cart_initial_state():
    cart = Cart()
    assert cart.items == []
    assert cart.total == 0.0
    assert cart.item_count == 0
    assert cart.is_empty
    assert len(cart) == 0

def test_cart_add_item_new_product():
    cart = Cart()
    product = make_product(product_id="p1", price=5.0)
    item = cart.add_item(product, quantity=3)
    assert item.product is product
    assert item.quantity == 3
    assert cart.items == [item]
    assert cart.total == 15.0
    assert cart.item_count == 3
    assert not cart.is_empty
    assert "p1" in cart
    assert len(cart) == 1

def test_cart_add_item_existing_product_increments_quantity():
    cart = Cart()
    product = make_product(product_id="p2", price=7.5)
    cart.add_item(product, quantity=2)
    item = cart.add_item(product, quantity=4)
    assert item.quantity == 6
    assert cart.total == round(7.5 * 6, 2)
    assert cart.item_count == 6
    assert len(cart) == 1

def test_cart_add_item_invalid_quantity_zero():
    cart = Cart()
    product = make_product()
    with pytest.raises(InvalidQuantityError) as exc:
        cart.add_item(product, quantity=0)
    assert exc.value.args[0] == 0

def test_cart_add_item_invalid_quantity_negative():
    cart = Cart()
    product = make_product()
    with pytest.raises(InvalidQuantityError) as exc:
        cart.add_item(product, quantity=-3)
    assert exc.value.args[0] == -3

def test_cart_remove_item_happy_path():
    cart = Cart()
    product = make_product(product_id="p3")
    cart.add_item(product, quantity=2)
    removed = cart.remove_item("p3")
    assert removed.product is product
    assert cart.items == []
    assert cart.total == 0.0
    assert cart.item_count == 0
    assert cart.is_empty
    assert "p3" not in cart
    assert len(cart) == 0

def test_cart_remove_item_not_found():
    cart = Cart()
    with pytest.raises(ProductNotFoundError) as exc:
        cart.remove_item("not-in-cart")
    assert exc.value.args[0] == "not-in-cart"

def test_cart_update_quantity_happy_path():
    cart = Cart()
    product = make_product(product_id="p4", price=3.0)
    cart.add_item(product, quantity=2)
    updated = cart.update_quantity("p4", 5)
    assert updated.quantity == 5
    assert updated.product is product
    assert cart.total == 15.0
    assert cart.item_count == 5

def test_cart_update_quantity_to_one():
    cart = Cart()
    product = make_product(product_id="p5", price=2.0)
    cart.add_item(product, quantity=4)
    updated = cart.update_quantity("p5", 1)
    assert updated.quantity == 1
    assert cart.total == 2.0
    assert cart.item_count == 1

def test_cart_update_quantity_not_found():
    cart = Cart()
    with pytest.raises(ProductNotFoundError) as exc:
        cart.update_quantity("missing", 2)
    assert exc.value.args[0] == "missing"

def test_cart_update_quantity_invalid_zero():
    cart = Cart()
    product = make_product(product_id="p6")
    cart.add_item(product, quantity=2)
    with pytest.raises(InvalidQuantityError) as exc:
        cart.update_quantity("p6", 0)
    assert exc.value.args[0] == 0

def test_cart_update_quantity_invalid_negative():
    cart = Cart()
    product = make_product(product_id="p7")
    cart.add_item(product, quantity=2)
    with pytest.raises(InvalidQuantityError) as exc:
        cart.update_quantity("p7", -1)
    assert exc.value.args[0] == -1

def test_cart_get_item_exists():
    cart = Cart()
    product = make_product(product_id="p8")
    cart.add_item(product, quantity=2)
    item = cart.get_item("p8")
    assert isinstance(item, CartItem)
    assert item.product is product

def test_cart_get_item_not_exists():
    cart = Cart()
    assert cart.get_item("not-there") is None

def test_cart_clear():
    cart = Cart()
    p1 = make_product(product_id="p9")
    p2 = make_product(product_id="p10")
    cart.add_item(p1, quantity=1)
    cart.add_item(p2, quantity=2)
    cart.clear()
    assert cart.items == []
    assert cart.total == 0.0
    assert cart.item_count == 0
    assert cart.is_empty
    assert len(cart) == 0

def test_cart_len_and_contains():
    cart = Cart()
    p1 = make_product(product_id="p11")
    p2 = make_product(product_id="p12")
    cart.add_item(p1, quantity=1)
    cart.add_item(p2, quantity=2)
    assert len(cart) == 2
    assert "p11" in cart
    assert "p12" in cart
    assert "not-in-cart" not in cart

def test_cart_repr():
    cart = Cart()
    p1 = make_product(product_id="p13", price=2.5)
    cart.add_item(p1, quantity=4)
    rep = repr(cart)
    assert rep.startswith("Cart(line_items=1, total=")
    assert "line_items=1" in rep
    assert "total=10.0" in rep

def test_cart_multiple_items_and_totals():
    cart = Cart()
    p1 = make_product(product_id="p14", price=1.25)
    p2 = make_product(product_id="p15", price=2.75)
    cart.add_item(p1, quantity=2)
    cart.add_item(p2, quantity=3)
    assert cart.total == round(1.25*2 + 2.75*3, 2)
    assert cart.item_count == 5
    assert len(cart) == 2
    assert sorted([item.product.product_id for item in cart.items]) == ["p14", "p15"]

def test_cart_add_item_boundary_quantity_one():
    cart = Cart()
    product = make_product(product_id="p16", price=4.0)
    item = cart.add_item(product, quantity=1)
    assert item.quantity == 1
    assert cart.total == 4.0
    assert cart.item_count == 1

def test_cart_update_quantity_boundary_one():
    cart = Cart()
    product = make_product(product_id="p17", price=5.0)
    cart.add_item(product, quantity=10)
    updated = cart.update_quantity("p17", 1)
    assert updated.quantity == 1
    assert cart.total == 5.0
    assert cart.item_count == 1

def test_cart_repr_empty():
    cart = Cart()
    rep = repr(cart)
    assert rep == "Cart(line_items=0, total=0.0)"
