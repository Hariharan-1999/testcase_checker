import pytest

from shopping_cart.repositories.product_repository import ProductRepository
from shopping_cart.exceptions import ProductNotFoundError

class DummyProduct:
    def __init__(self, product_id, name="Test Product", category="default", price=10.0):
        self.product_id = product_id
        self.name = name
        self.category = category
        self.price = price

    def __eq__(self, other):
        return (
            isinstance(other, DummyProduct)
            and self.product_id == other.product_id
            and self.name == other.name
            and self.category == other.category
            and self.price == other.price
        )

@pytest.fixture
def repo(monkeypatch):
    # Patch Product to DummyProduct for isolation
    monkeypatch.setattr("shopping_cart.models.product.Product", DummyProduct)
    return ProductRepository()

def make_product(product_id="p1", name="Test Product", category="default", price=10.0):
    return DummyProduct(product_id, name, category, price)

def test_add_and_get_product_happy_path(repo):
    # Arrange
    product = make_product("p1", "Apple", "fruit", 1.5)
    # Act
    repo.add(product)
    result = repo.get("p1")
    # Assert
    assert result == product

def test_add_overwrites_existing_product(repo):
    # Arrange
    product1 = make_product("p1", "Apple", "fruit", 1.5)
    product2 = make_product("p1", "Banana", "fruit", 2.0)
    repo.add(product1)
    # Act
    repo.add(product2)
    # Assert
    assert repo.get("p1") == product2

def test_get_nonexistent_product_raises(repo):
    # Arrange/Act/Assert
    with pytest.raises(ProductNotFoundError) as exc:
        repo.get("doesnotexist")
    assert "doesnotexist" in str(exc.value)

def test_get_all_returns_all_products(repo):
    # Arrange
    products = [
        make_product("p1", "Apple", "fruit", 1.5),
        make_product("p2", "Carrot", "vegetable", 0.5),
        make_product("p3", "Banana", "fruit", 2.0),
    ]
    for p in products:
        repo.add(p)
    # Act
    all_products = repo.get_all()
    # Assert
    assert set(all_products) == set(products)

def test_get_all_empty(repo):
    # Arrange/Act
    all_products = repo.get_all()
    # Assert
    assert all_products == []

def test_get_by_category_returns_correct_products(repo):
    # Arrange
    fruit1 = make_product("p1", "Apple", "fruit", 1.5)
    veg1 = make_product("p2", "Carrot", "vegetable", 0.5)
    fruit2 = make_product("p3", "Banana", "fruit", 2.0)
    repo.add(fruit1)
    repo.add(veg1)
    repo.add(fruit2)
    # Act
    fruits = repo.get_by_category("fruit")
    vegetables = repo.get_by_category("vegetable")
    # Assert
    assert set(fruits) == {fruit1, fruit2}
    assert vegetables == [veg1]

def test_get_by_category_no_match(repo):
    # Arrange
    repo.add(make_product("p1", "Apple", "fruit", 1.5))
    # Act
    result = repo.get_by_category("nonexistent")
    # Assert
    assert result == []

def test_update_existing_product(repo):
    # Arrange
    product = make_product("p1", "Apple", "fruit", 1.5)
    repo.add(product)
    updated = make_product("p1", "Apple", "fruit", 2.5)
    # Act
    result = repo.update(updated)
    # Assert
    assert result == updated
    assert repo.get("p1") == updated

def test_update_nonexistent_product_raises(repo):
    # Arrange
    product = make_product("p1", "Apple", "fruit", 1.5)
    # Act/Assert
    with pytest.raises(ProductNotFoundError) as exc:
        repo.update(product)
    assert "p1" in str(exc.value)

def test_delete_existing_product(repo):
    # Arrange
    product = make_product("p1", "Apple", "fruit", 1.5)
    repo.add(product)
    # Act
    repo.delete("p1")
    # Assert
    assert not repo.exists("p1")
    assert repo.count() == 0

def test_delete_nonexistent_product_raises(repo):
    # Arrange/Act/Assert
    with pytest.raises(ProductNotFoundError) as exc:
        repo.delete("doesnotexist")
    assert "doesnotexist" in str(exc.value)

def test_exists_returns_true_for_existing(repo):
    # Arrange
    product = make_product("p1")
    repo.add(product)
    # Act/Assert
    assert repo.exists("p1") is True

def test_exists_returns_false_for_nonexistent(repo):
    # Arrange/Act/Assert
    assert repo.exists("notfound") is False

def test_count_returns_number_of_products(repo):
    # Arrange
    repo.add(make_product("p1"))
    repo.add(make_product("p2"))
    # Act/Assert
    assert repo.count() == 2

def test_count_empty(repo):
    # Arrange/Act/Assert
    assert repo.count() == 0

def test_clear_removes_all_products(repo):
    # Arrange
    repo.add(make_product("p1"))
    repo.add(make_product("p2"))
    # Act
    repo.clear()
    # Assert
    assert repo.count() == 0
    assert repo.get_all() == []

def test_add_product_with_empty_id(repo):
    # Arrange
    product = make_product("", "Nameless", "misc", 0.0)
    # Act
    repo.add(product)
    # Assert
    assert repo.get("") == product
    assert repo.exists("") is True

def test_add_product_with_long_id(repo):
    # Arrange
    long_id = "x" * 1000
    product = make_product(long_id, "LongID", "misc", 1.0)
    # Act
    repo.add(product)
    # Assert
    assert repo.get(long_id) == product

def test_get_by_category_with_empty_string(repo):
    # Arrange
    p1 = make_product("p1", "A", "", 1.0)
    p2 = make_product("p2", "B", "fruit", 2.0)
    repo.add(p1)
    repo.add(p2)
    # Act
    result = repo.get_by_category("")
    # Assert
    assert result == [p1]

def test_update_preserves_other_products(repo):
    # Arrange
    p1 = make_product("p1", "A", "cat1", 1.0)
    p2 = make_product("p2", "B", "cat2", 2.0)
    repo.add(p1)
    repo.add(p2)
    updated_p1 = make_product("p1", "A+", "cat1", 1.5)
    # Act
    repo.update(updated_p1)
    # Assert
    assert repo.get("p1") == updated_p1
    assert repo.get("p2") == p2

def test_delete_does_not_affect_other_products(repo):
    # Arrange
    p1 = make_product("p1", "A", "cat1", 1.0)
    p2 = make_product("p2", "B", "cat2", 2.0)
    repo.add(p1)
    repo.add(p2)
    # Act
    repo.delete("p1")
    # Assert
    assert repo.exists("p1") is False
    assert repo.exists("p2") is True
    assert repo.get("p2") == p2

def test_clear_on_empty_repo(repo):
    # Arrange/Act
    repo.clear()
    # Assert
    assert repo.count() == 0
    assert repo.get_all() == []

def test_add_and_get_multiple_products_with_same_category(repo):
    # Arrange
    p1 = make_product("p1", "A", "cat", 1.0)
    p2 = make_product("p2", "B", "cat", 2.0)
    repo.add(p1)
    repo.add(p2)
    # Act
    result = repo.get_by_category("cat")
    # Assert
    assert set(result) == {p1, p2}

def test_add_and_get_multiple_products_with_different_categories(repo):
    # Arrange
    p1 = make_product("p1", "A", "cat1", 1.0)
    p2 = make_product("p2", "B", "cat2", 2.0)
    repo.add(p1)
    repo.add(p2)
    # Act
    result1 = repo.get_by_category("cat1")
    result2 = repo.get_by_category("cat2")
    # Assert
    assert result1 == [p1]
    assert result2 == [p2]
