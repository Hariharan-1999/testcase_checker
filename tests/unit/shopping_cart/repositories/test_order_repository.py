import pytest

from shopping_cart.repositories.order_repository import OrderRepository
from shopping_cart.exceptions import OrderNotFoundError
from shopping_cart.models.order import Order, OrderStatus


class DummyOrder(Order):
    """A deterministic dummy Order for testing."""

    def __init__(self, order_id: str, status: OrderStatus):
        # Only set required fields for testing
        self.order_id = order_id
        self.status = status

    def __eq__(self, other):
        return (
            isinstance(other, Order)
            and self.order_id == other.order_id
            and self.status == other.status
        )

    def __hash__(self):
        return hash((self.order_id, self.status))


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
    assert saved == order1
    assert retrieved == order1


def test_save_overwrites_existing_order(repo, order1):
    # Arrange
    repo.save(order1)
    updated_order = DummyOrder(order_id=order1.order_id, status=OrderStatus.COMPLETED)
    # Act
    repo.save(updated_order)
    # Assert
    assert repo.get(order1.order_id) == updated_order
    assert repo.count() == 1


def test_get_order_not_found_raises(repo):
    # Arrange
    # Act & Assert
    with pytest.raises(OrderNotFoundError) as exc:
        repo.get("nonexistent")
    assert "nonexistent" in str(exc.value)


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
    result = repo.get_by_status(OrderStatus.CANCELLED)
    # Assert
    assert result == []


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
    # Arrange/Act/Assert
    with pytest.raises(OrderNotFoundError) as exc:
        repo.delete("missing-id")
    assert "missing-id" in str(exc.value)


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
    with pytest.raises(OrderNotFoundError):
        repo.get(order1.order_id)


def test_save_and_get_boundary_order_id(repo):
    # Arrange
    min_id = ""
    max_id = "x" * 1024
    order_min = DummyOrder(order_id=min_id, status=OrderStatus.PENDING)
    order_max = DummyOrder(order_id=max_id, status=OrderStatus.COMPLETED)
    # Act
    repo.save(order_min)
    repo.save(order_max)
    # Assert
    assert repo.get(min_id) == order_min
    assert repo.get(max_id) == order_max
    assert set(repo.get_all()) == {order_min, order_max}


def test_save_none_order_id_raises_type_error(repo):
    # Arrange
    with pytest.raises(AttributeError):
        # Simulate an order with None as order_id
        bad_order = DummyOrder(order_id=None, status=OrderStatus.PENDING)
        repo.save(bad_order)


def test_get_by_status_with_no_orders_returns_empty_list(repo):
    # Arrange/Act
    result = repo.get_by_status(OrderStatus.PENDING)
    # Assert
    assert result == []


def test_clear_on_empty_repo_is_noop(repo):
    # Arrange/Act
    repo.clear()
    # Assert
    assert repo.count() == 0
    assert repo.get_all() == []


def test_delete_after_clear_raises(repo, order1):
    # Arrange
    repo.save(order1)
    repo.clear()
    # Act/Assert
    with pytest.raises(OrderNotFoundError):
        repo.delete(order1.order_id)
