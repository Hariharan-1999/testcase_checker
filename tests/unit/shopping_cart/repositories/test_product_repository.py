import pytest
from shopping_cart.repositories.product_repository import ProductRepository
from shopping_cart.exceptions import ProductNotFoundError
from shopping_cart.models.product import Product

class DummyProduct(Product):
    """A deterministic dummy product for testing."""
    def __init__(self, product_id, name="TestProduct", category="TestCategory", price=10.0):
        super().__init__(product_id=product_id, name=name, category=category, price=price)

@pytest.fixture
def repo():
    return ProductRepository()

@pytest.fixture
def product_a():
    return DummyProduct(product_id="A", name="Apple", category="Fruit", price=1.5)

@pytest.fixture
def product_b():
    return DummyProduct(product_id="B", name="Banana", category="Fruit", price=2.0)

@pytest.fixture
def product_c():
    return DummyProduct(product_id="C", name="Carrot", category="Vegetable", price=0.8)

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
    repo.add(product_a)
    updated = DummyProduct(product_id="A", name="Apricot", category="Fruit", price=3.0)
    # Act
    repo.add(updated)
    # Assert
    retrieved = repo.get("A")
    assert retrieved is updated
    assert retrieved.name == "Apricot"
    assert retrieved.price == 3.0

def test_get_nonexistent_product_raises(repo):
    # Arrange
    # Act & Assert
    with pytest.raises(ProductNotFoundError) as exc:
        repo.get("missing_id")
    assert "missing_id" in str(exc.value)

def test_get_all_returns_all_products(repo, product_a, product_b, product_c):
    # Arrange
    repo.add(product_a)
    repo.add(product_b)
    repo.add(product_c)
    # Act
    all_products = repo.get_all()
    # Assert
    assert set(all_products) == {product_a, product_b, product_c}

def test_get_all_empty_returns_empty_list(repo):
    # Arrange/Act
    all_products = repo.get_all()
    # Assert
    assert all_products == []

def test_get_by_category_returns_matching_products(repo, product_a, product_b, product_c):
    # Arrange
    repo.add(product_a)
    repo.add(product_b)
    repo.add(product_c)
    # Act
    fruits = repo.get_by_category("Fruit")
    vegetables = repo.get_by_category("Vegetable")
    # Assert
    assert set(fruits) == {product_a, product_b}
    assert vegetables == [product_c]

def test_get_by_category_no_matches_returns_empty_list(repo, product_a):
    # Arrange
    repo.add(product_a)
    # Act
    result = repo.get_by_category("NonexistentCategory")
    # Assert
    assert result == []

def test_update_existing_product_happy_path(repo, product_a):
    # Arrange
    repo.add(product_a)
    updated = DummyProduct(product_id="A", name="AppleUpdated", category="Fruit", price=2.5)
    # Act
    result = repo.update(updated)
    # Assert
    assert result is updated
    assert repo.get("A") is updated
    assert repo.get("A").name == "AppleUpdated"

def test_update_nonexistent_product_raises(repo, product_a):
    # Arrange/Act/Assert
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
    # Arrange/Act/Assert
    with pytest.raises(ProductNotFoundError) as exc:
        repo.delete("missing_id")
    assert "missing_id" in str(exc.value)

def test_exists_returns_true_for_existing(repo, product_a):
    # Arrange
    repo.add(product_a)
    # Act/Assert
    assert repo.exists(product_a.product_id)

def test_exists_returns_false_for_nonexistent(repo):
    # Arrange/Act/Assert
    assert not repo.exists("not_there")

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

def test_add_and_delete_boundary_conditions(repo):
    # Arrange
    # Add product with minimal ID
    minimal_id = ""
    product = DummyProduct(product_id=minimal_id, name="EmptyID", category="Misc", price=0.0)
    repo.add(product)
    # Act/Assert
    assert repo.exists(minimal_id)
    assert repo.get(minimal_id) is product
    repo.delete(minimal_id)
    assert not repo.exists(minimal_id)

def test_add_product_with_long_id(repo):
    # Arrange
    long_id = "x" * 1024
    product = DummyProduct(product_id=long_id, name="LongID", category="Misc", price=1.0)
    # Act
    repo.add(product)
    # Assert
    assert repo.exists(long_id)
    assert repo.get(long_id) is product

def test_reconciliation_get_and_get_all_consistency(repo, product_a, product_b):
    # Arrange
    repo = ProductRepository()
    repo.add(product_a)
    repo.add(product_b)
    # Act
    all_products = repo.get_all()
    # Assert
    for p in all_products:
        assert repo.get(p.product_id) is p

def test_reconciliation_get_by_category_and_get_all(repo, product_a, product_b, product_c):
    # Arrange
    repo.add(product_a)
    repo.add(product_b)
    repo.add(product_c)
    # Act
    fruits = repo.get_by_category("Fruit")
    all_products = repo.get_all()
    # Assert
    for fruit in fruits:
        assert fruit in all_products
    assert set(fruits) == {product_a, product_b}
    assert product_c not in fruits
