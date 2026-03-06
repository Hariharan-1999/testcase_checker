import pytest

from shopping_cart.repositories.order_repository import OrderRepository
from shopping_cart.exceptions import OrderNotFoundError
from shopping_cart.models.order import Order, OrderStatus

class DummyOrder(Order):
    """A minimal Order subclass for deterministic testing."""
    def __init__(self, order_id, status=OrderStatus.PENDING):
        # Only set required attributes for testing
        self.order_id = order_id
        self.status = status

@pytest.fixture
def repo():
    return OrderRepository()

@pytest.fixture
def order1():
    return DummyOrder(order_id="order-1", status=OrderStatus.PENDING)

@pytest.fixture
def order2():
    return DummyOrder(order_id="order-2", status=OrderStatus.COMPLETED)

@pytest.fixture
def order3():
    return DummyOrder(order_id="order-3", status=OrderStatus.PENDING)

def test_save_and_get_order_happy_path(repo, order1):
    # Arrange
    # Act
    saved = repo.save(order1)
    retrieved = repo.get(order1.order_id)
    # Assert
    assert saved is order1
    assert retrieved is order1

def test_save_overwrites_existing_order(repo, order1):
    # Arrange
    repo.save(order1)
    updated_order = DummyOrder(order_id=order1.order_id, status=OrderStatus.COMPLETED)
    # Act
    repo.save(updated_order)
    # Assert
    retrieved = repo.get(order1.order_id)
    assert retrieved is updated_order
    assert retrieved.status == OrderStatus.COMPLETED

def test_get_order_not_found_raises(repo):
    # Arrange
    missing_id = "missing-order"
    # Act & Assert
    with pytest.raises(OrderNotFoundError) as exc:
        repo.get(missing_id)
    assert missing_id in str(exc.value)

def test_get_all_returns_all_orders(repo, order1, order2):
    # Arrange
    repo.save(order1)
    repo.save(order2)
    # Act
    all_orders = repo.get_all()
    # Assert
    assert set(all_orders) == {order1, order2}

def test_get_all_empty_returns_empty_list(repo):
    # Arrange/Act
    all_orders = repo.get_all()
    # Assert
    assert all_orders == []

def test_get_by_status_returns_matching_orders(repo, order1, order2, order3):
    # Arrange
    repo.save(order1)
    repo.save(order2)
    repo.save(order3)
    # Act
    pending_orders = repo.get_by_status(OrderStatus.PENDING)
    completed_orders = repo.get_by_status(OrderStatus.COMPLETED)
    # Assert
    assert set(pending_orders) == {order1, order3}
    assert completed_orders == [order2]

def test_get_by_status_no_matches_returns_empty_list(repo, order1):
    # Arrange
    repo.save(order1)
    # Act
    shipped_orders = repo.get_by_status(OrderStatus.SHIPPED)
    # Assert
    assert shipped_orders == []

def test_delete_existing_order_removes_it(repo, order1):
    # Arrange
    repo.save(order1)
    # Act
    repo.delete(order1.order_id)
    # Assert
    assert repo.count() == 0
    with pytest.raises(OrderNotFoundError):
        repo.get(order1.order_id)

def test_delete_nonexistent_order_raises(repo):
    # Arrange
    missing_id = "nonexistent"
    # Act & Assert
    with pytest.raises(OrderNotFoundError) as exc:
        repo.delete(missing_id)
    assert missing_id in str(exc.value)

def test_count_reflects_number_of_orders(repo, order1, order2):
    # Arrange
    assert repo.count() == 0
    repo.save(order1)
    assert repo.count() == 1
    repo.save(order2)
    assert repo.count() == 2
    repo.delete(order1.order_id)
    assert repo.count() == 1

def test_clear_removes_all_orders(repo, order1, order2):
    # Arrange
    repo.save(order1)
    repo.save(order2)
    # Act
    repo.clear()
    # Assert
    assert repo.count() == 0
    assert repo.get_all() == []
    # Further, get/delete should raise
    with pytest.raises(OrderNotFoundError):
        repo.get(order1.order_id)
    with pytest.raises(OrderNotFoundError):
        repo.delete(order2.order_id)

def test_save_and_get_with_boundary_order_id(repo):
    # Arrange
    min_id = ""
    max_id = "x" * 1024  # Arbitrary large id
    order_min = DummyOrder(order_id=min_id)
    order_max = DummyOrder(order_id=max_id)
    # Act
    repo.save(order_min)
    repo.save(order_max)
    # Assert
    assert repo.get(min_id) is order_min
    assert repo.get(max_id) is order_max

def test_save_multiple_orders_with_same_status(repo):
    # Arrange
    orders = [DummyOrder(order_id=f"o{i}", status=OrderStatus.PENDING) for i in range(5)]
    for o in orders:
        repo.save(o)
    # Act
    result = repo.get_by_status(OrderStatus.PENDING)
    # Assert
    assert set(result) == set(orders)

def test_save_and_get_with_non_string_order_id(repo):
    # Arrange
    # The repository expects string order_id; simulate accidental non-string
    order = DummyOrder(order_id=12345)
    # Act
    repo.save(order)
    # Assert
    assert repo.get(12345) is order

def test_clear_on_empty_repo_is_noop(repo):
    # Arrange/Act
    repo.clear()
    # Assert
    assert repo.count() == 0
    assert repo.get_all() == []

def test_delete_then_readd_order(repo, order1):
    # Arrange
    repo.save(order1)
    repo.delete(order1.order_id)
    # Act
    repo.save(order1)
    # Assert
    assert repo.get(order1.order_id) is order1

def test_get_by_status_with_mixed_statuses(repo):
    # Arrange
    orders = [
        DummyOrder(order_id="a", status=OrderStatus.PENDING),
        DummyOrder(order_id="b", status=OrderStatus.SHIPPED),
        DummyOrder(order_id="c", status=OrderStatus.CANCELLED),
        DummyOrder(order_id="d", status=OrderStatus.PENDING),
    ]
    for o in orders:
        repo.save(o)
    # Act
    pending = repo.get_by_status(OrderStatus.PENDING)
    shipped = repo.get_by_status(OrderStatus.SHIPPED)
    cancelled = repo.get_by_status(OrderStatus.CANCELLED)
    # Assert
    assert set(pending) == {orders[0], orders[3]}
    assert shipped == [orders[1]]
    assert cancelled == [orders[2]]
