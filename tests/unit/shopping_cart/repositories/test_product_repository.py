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
    return DummyProduct(product_id="A", name="Alpha", category="cat1", price=10.0)

@pytest.fixture
def product_b():
    return DummyProduct(product_id="B", name="Beta", category="cat2", price=20.0)

@pytest.fixture
def product_c():
    return DummyProduct(product_id="C", name="Gamma", category="cat1", price=30.0)

def test_add_and_get_product_happy_path(repo, product_a):
    # Arrange
    # Act
    added = repo.add(product_a)
    retrieved = repo.get(product_a.product_id)
    # Assert
    assert added is product_a
    assert retrieved is product_a

def test_get_product_not_found_raises(repo):
    # Arrange
    # Act & Assert
    with pytest.raises(ProductNotFoundError) as exc:
        repo.get("missing_id")
    assert "missing_id" in str(exc.value)

def test_get_all_returns_all_products(repo, product_a, product_b):
    # Arrange
    repo.add(product_a)
    repo.add(product_b)
    # Act
    all_products = repo.get_all()
    # Assert
    assert set(all_products) == {product_a, product_b}

def test_get_all_empty_returns_empty_list(repo):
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
    cat1_products = repo.get_by_category("cat1")
    cat2_products = repo.get_by_category("cat2")
    # Assert
    assert set(cat1_products) == {product_a, product_c}
    assert cat2_products == [product_b]

def test_get_by_category_no_match_returns_empty_list(repo, product_a):
    # Arrange
    repo.add(product_a)
    # Act
    result = repo.get_by_category("nonexistent")
    # Assert
    assert result == []

def test_update_existing_product_happy_path(repo, product_a):
    # Arrange
    repo.add(product_a)
    updated = DummyProduct(product_id=product_a.product_id, name="Updated", category="cat1", price=99.0)
    # Act
    result = repo.update(updated)
    # Assert
    assert result is updated
    assert repo.get(product_a.product_id) is updated

def test_update_nonexistent_product_raises(repo, product_a):
    # Arrange
    # Act & Assert
    with pytest.raises(ProductNotFoundError) as exc:
        repo.update(product_a)
    assert product_a.product_id in str(exc.value)

def test_delete_existing_product_happy_path(repo, product_a):
    # Arrange
    repo.add(product_a)
    # Act
    repo.delete(product_a.product_id)
    # Assert
    assert not repo.exists(product_a.product_id)
    assert repo.count() == 0

def test_delete_nonexistent_product_raises(repo):
    # Arrange
    # Act & Assert
    with pytest.raises(ProductNotFoundError) as exc:
        repo.delete("missing_id")
    assert "missing_id" in str(exc.value)

def test_exists_returns_true_for_existing(repo, product_a):
    # Arrange
    repo.add(product_a)
    # Act
    result = repo.exists(product_a.product_id)
    # Assert
    assert result is True

def test_exists_returns_false_for_missing(repo):
    # Arrange/Act
    result = repo.exists("missing_id")
    # Assert
    assert result is False

def test_count_reflects_number_of_products(repo, product_a, product_b):
    # Arrange
    assert repo.count() == 0
    repo.add(product_a)
    assert repo.count() == 1
    repo.add(product_b)
    assert repo.count() == 2
    repo.delete(product_a.product_id)
    assert repo.count() == 1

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

def test_add_overwrites_existing_product(repo, product_a):
    # Arrange
    repo.add(product_a)
    updated = DummyProduct(product_id=product_a.product_id, name="Overwrite", category="catX", price=123.0)
    # Act
    repo.add(updated)
    # Assert
    retrieved = repo.get(product_a.product_id)
    assert retrieved is updated
    assert retrieved.name == "Overwrite"
    assert retrieved.category == "catX"
    assert retrieved.price == 123.0

def test_boundary_empty_string_product_id(repo):
    # Arrange
    product = DummyProduct(product_id="", name="EmptyID", category="cat", price=1.0)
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
    product = DummyProduct(product_id=long_id, name="LongID", category="cat", price=1.0)
    # Act
    repo.add(product)
    # Assert
    assert repo.exists(long_id)
    assert repo.get(long_id).name == "LongID"
    repo.delete(long_id)
    assert not repo.exists(long_id)

def test_reconciliation_add_and_update_equivalence(repo):
    # Arrange
    product = DummyProduct(product_id="rec", name="Rec", category="cat", price=1.0)
    repo.add(product)
    updated = DummyProduct(product_id="rec", name="Rec2", category="cat", price=2.0)
    # Act
    repo.add(updated)
    repo.update(updated)
    # Assert
    assert repo.get("rec") is updated
    assert repo.get("rec").name == "Rec2"
    assert repo.get("rec").price == 2.0
