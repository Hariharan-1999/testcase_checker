import pytest

from shopping_cart.repositories.product_repository import ProductRepository
from shopping_cart.exceptions import ProductNotFoundError
from shopping_cart.models.product import Product


@pytest.fixture
def sample_products():
    return [
        Product(product_id="p1", name="Apple", category="Fruit", price=1.0),
        Product(product_id="p2", name="Banana", category="Fruit", price=0.5),
        Product(product_id="p3", name="Carrot", category="Vegetable", price=0.8),
    ]


@pytest.fixture
def repo_with_products(sample_products):
    repo = ProductRepository()
    for p in sample_products:
        repo.add(p)
    return repo


def test_add_and_get_product_happy_path():
    repo = ProductRepository()
    product = Product(product_id="p100", name="Orange", category="Fruit", price=1.2)
    added = repo.add(product)
    assert added is product
    retrieved = repo.get("p100")
    assert retrieved is product
    assert retrieved.product_id == "p100"
    assert retrieved.name == "Orange"
    assert retrieved.category == "Fruit"
    assert retrieved.price == 1.2


def test_get_product_not_found_raises():
    repo = ProductRepository()
    with pytest.raises(ProductNotFoundError) as exc:
        repo.get("nonexistent")
    assert exc.value.args[0] == "nonexistent"


def test_get_all_returns_all_products(repo_with_products, sample_products):
    all_products = repo_with_products.get_all()
    assert set(p.product_id for p in all_products) == set(p.product_id for p in sample_products)
    assert len(all_products) == len(sample_products)


def test_get_all_empty_repository_returns_empty_list():
    repo = ProductRepository()
    assert repo.get_all() == []


def test_get_by_category_returns_correct_products(repo_with_products, sample_products):
    fruits = repo_with_products.get_by_category("Fruit")
    fruit_ids = {p.product_id for p in fruits}
    expected_ids = {p.product_id for p in sample_products if p.category == "Fruit"}
    assert fruit_ids == expected_ids
    assert all(p.category == "Fruit" for p in fruits)


def test_get_by_category_no_match_returns_empty_list(repo_with_products):
    result = repo_with_products.get_by_category("NonexistentCategory")
    assert result == []


def test_update_existing_product_happy_path(repo_with_products):
    updated = Product(product_id="p1", name="Green Apple", category="Fruit", price=1.5)
    result = repo_with_products.update(updated)
    assert result is updated
    retrieved = repo_with_products.get("p1")
    assert retrieved.name == "Green Apple"
    assert retrieved.price == 1.5


def test_update_nonexistent_product_raises():
    repo = ProductRepository()
    product = Product(product_id="doesnotexist", name="Ghost", category="Unknown", price=0)
    with pytest.raises(ProductNotFoundError) as exc:
        repo.update(product)
    assert exc.value.args[0] == "doesnotexist"


def test_delete_existing_product_removes_it(repo_with_products):
    repo_with_products.delete("p2")
    assert not repo_with_products.exists("p2")
    with pytest.raises(ProductNotFoundError):
        repo_with_products.get("p2")


def test_delete_nonexistent_product_raises(repo_with_products):
    with pytest.raises(ProductNotFoundError) as exc:
        repo_with_products.delete("notfound")
    assert exc.value.args[0] == "notfound"


def test_exists_returns_true_for_existing_and_false_for_nonexistent(repo_with_products):
    assert repo_with_products.exists("p1")
    assert not repo_with_products.exists("nope")


def test_count_returns_correct_number(repo_with_products, sample_products):
    assert repo_with_products.count() == len(sample_products)
    repo_with_products.delete("p1")
    assert repo_with_products.count() == len(sample_products) - 1
    repo_with_products.clear()
    assert repo_with_products.count() == 0


def test_clear_removes_all_products(repo_with_products):
    repo_with_products.clear()
    assert repo_with_products.get_all() == []
    assert repo_with_products.count() == 0


def test_add_overwrites_existing_product():
    repo = ProductRepository()
    p1 = Product(product_id="p1", name="Apple", category="Fruit", price=1.0)
    repo.add(p1)
    p1_updated = Product(product_id="p1", name="Red Apple", category="Fruit", price=1.1)
    repo.add(p1_updated)
    retrieved = repo.get("p1")
    assert retrieved.name == "Red Apple"
    assert retrieved.price == 1.1


def test_boundary_empty_string_product_id():
    repo = ProductRepository()
    product = Product(product_id="", name="Nameless", category="None", price=0)
    repo.add(product)
    assert repo.exists("")
    retrieved = repo.get("")
    assert retrieved.name == "Nameless"
    repo.delete("")
    assert not repo.exists("")


def test_boundary_long_product_id():
    repo = ProductRepository()
    long_id = "x" * 1024
    product = Product(product_id=long_id, name="LongID", category="Test", price=2.0)
    repo.add(product)
    assert repo.exists(long_id)
    retrieved = repo.get(long_id)
    assert retrieved.name == "LongID"
    repo.delete(long_id)
    assert not repo.exists(long_id)


def test_reconciliation_get_and_get_all_consistency(repo_with_products):
    all_products = repo_with_products.get_all()
    for p in all_products:
        by_id = repo_with_products.get(p.product_id)
        assert by_id == p
