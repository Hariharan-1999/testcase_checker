import pytest

from shopping_cart.repositories.product_repository import ProductRepository
from shopping_cart.exceptions import ProductNotFoundError
from shopping_cart.models.product import Product

class DummyProduct(Product):
    """A deterministic Product stub for testing."""
    def __init__(self, product_id, name="TestProduct", category="default", price=1.0):
        super().__init__(product_id=product_id, name=name, category=category, price=price)

@pytest.fixture
def repo():
    return ProductRepository()

@pytest.fixture
def product_a():
    return DummyProduct(product_id="A", name="Apple", category="fruit", price=2.5)

@pytest.fixture
def product_b():
    return DummyProduct(product_id="B", name="Banana", category="fruit", price=1.5)

@pytest.fixture
def product_c():
    return DummyProduct(product_id="C", name="Carrot", category="vegetable", price=0.99)

def test_add_and_get_product_happy_path(repo, product_a):
    # Arrange
    # Act
    added = repo.add(product_a)
    retrieved = repo.get(product_a.product_id)
    # Assert
    assert added is product_a
    assert retrieved is product_a

def test_add_overwrites_existing_product(repo, product_a):
    # Arrange
    product_a2 = DummyProduct(product_id="A", name="Apricot", category="fruit", price=3.0)
    repo.add(product_a)
    # Act
    repo.add(product_a2)
    # Assert
    retrieved = repo.get("A")
    assert retrieved is product_a2
    assert retrieved.name == "Apricot"
    assert repo.count() == 1

def test_get_nonexistent_product_raises(repo):
    # Arrange
    # Act & Assert
    with pytest.raises(ProductNotFoundError) as exc:
        repo.get("missing")
    assert "missing" in str(exc.value)

def test_get_all_returns_all_products(repo, product_a, product_b, product_c):
    # Arrange
    repo.add(product_a)
    repo.add(product_b)
    repo.add(product_c)
    # Act
    all_products = repo.get_all()
    # Assert
    assert set(all_products) == {product_a, product_b, product_c}
    assert len(all_products) == 3

def test_get_all_empty(repo):
    # Arrange/Act
    all_products = repo.get_all()
    # Assert
    assert all_products == []

def test_get_by_category_returns_correct_products(repo, product_a, product_b, product_c):
    # Arrange
    repo.add(product_a)
    repo.add(product_b)
    repo.add(product_c)
    # Act
    fruits = repo.get_by_category("fruit")
    vegetables = repo.get_by_category("vegetable")
    # Assert
    assert set(fruits) == {product_a, product_b}
    assert vegetables == [product_c]

def test_get_by_category_no_match(repo, product_a):
    # Arrange
    repo.add(product_a)
    # Act
    result = repo.get_by_category("nonexistent")
    # Assert
    assert result == []

def test_update_existing_product(repo, product_a):
    # Arrange
    repo.add(product_a)
    updated = DummyProduct(product_id="A", name="Apple Updated", category="fruit", price=2.8)
    # Act
    result = repo.update(updated)
    # Assert
    assert result is updated
    assert repo.get("A") is updated
    assert repo.get("A").name == "Apple Updated"

def test_update_nonexistent_product_raises(repo, product_a):
    # Arrange/Act/Assert
    with pytest.raises(ProductNotFoundError) as exc:
        repo.update(product_a)
    assert product_a.product_id in str(exc.value)

def test_delete_existing_product(repo, product_a):
    # Arrange
    repo.add(product_a)
    # Act
    repo.delete(product_a.product_id)
    # Assert
    assert not repo.exists(product_a.product_id)
    assert repo.count() == 0

def test_delete_nonexistent_product_raises(repo):
    # Arrange/Act/Assert
    with pytest.raises(ProductNotFoundError) as exc:
        repo.delete("ghost")
    assert "ghost" in str(exc.value)

def test_exists_returns_true_for_existing(repo, product_a):
    # Arrange
    repo.add(product_a)
    # Act/Assert
    assert repo.exists(product_a.product_id)

def test_exists_returns_false_for_missing(repo):
    # Arrange/Act/Assert
    assert not repo.exists("missing")

def test_count_returns_correct_number(repo, product_a, product_b):
    # Arrange
    repo.add(product_a)
    repo.add(product_b)
    # Act/Assert
    assert repo.count() == 2

def test_count_empty(repo):
    # Arrange/Act/Assert
    assert repo.count() == 0

def test_clear_removes_all_products(repo, product_a, product_b):
    # Arrange
    repo.add(product_a)
    repo.add(product_b)
    # Act
    repo.clear()
    # Assert
    assert repo.count() == 0
    assert repo.get_all() == []
    assert not repo.exists(product_a.product_id)
    assert not repo.exists(product_b.product_id)

def test_add_update_delete_reconciliation(repo, product_a):
    # Arrange
    repo.add(product_a)
    updated = DummyProduct(product_id="A", name="AppleX", category="fruit", price=5.0)
    repo.update(updated)
    # Act
    repo.delete("A")
    # Assert
    assert repo.count() == 0
    assert not repo.exists("A")
    with pytest.raises(ProductNotFoundError):
        repo.get("A")

def test_boundary_empty_string_product_id(repo):
    # Arrange
    product = DummyProduct(product_id="", name="EmptyID", category="misc", price=0.0)
    # Act
    repo.add(product)
    # Assert
    assert repo.exists("")
    assert repo.get("").name == "EmptyID"
    repo.delete("")
    assert not repo.exists("")

def test_boundary_long_product_id(repo):
    # Arrange
    long_id = "x" * 1024
    product = DummyProduct(product_id=long_id, name="LongID", category="misc", price=0.0)
    # Act
    repo.add(product)
    # Assert
    assert repo.exists(long_id)
    assert repo.get(long_id).name == "LongID"
    repo.delete(long_id)
    assert not repo.exists(long_id)

def test_multiple_products_same_category(repo):
    # Arrange
    p1 = DummyProduct(product_id="1", category="cat")
    p2 = DummyProduct(product_id="2", category="cat")
    p3 = DummyProduct(product_id="3", category="other")
    repo.add(p1)
    repo.add(p2)
    repo.add(p3)
    # Act
    cat_products = repo.get_by_category("cat")
    # Assert
    assert set(cat_products) == {p1, p2}
    assert p3 not in cat_products

def test_repeated_clear_is_idempotent(repo, product_a):
    # Arrange
    repo.add(product_a)
    repo.clear()
    # Act
    repo.clear()
    # Assert
    assert repo.count() == 0
    assert repo.get_all() == []

def test_add_update_same_object_reference(repo):
    # Arrange
    product = DummyProduct(product_id="X", name="X", category="cat", price=1.0)
    repo.add(product)
    # Act
    repo.update(product)
    # Assert
    assert repo.get("X") is product
    assert repo.count() == 1

def test_add_update_different_object_same_id(repo):
    # Arrange
    product1 = DummyProduct(product_id="Y", name="Y1", category="cat", price=1.0)
    product2 = DummyProduct(product_id="Y", name="Y2", category="cat", price=2.0)
    repo.add(product1)
    # Act
    repo.update(product2)
    # Assert
    assert repo.get("Y") is product2
    assert repo.count() == 1
    assert repo.get("Y").name == "Y2"
