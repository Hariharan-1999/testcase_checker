import pytest

from shopping_cart.repositories.order_repository import OrderRepository
from shopping_cart.exceptions import OrderNotFoundError
from shopping_cart.models.order import Order, OrderStatus


class DummyOrder(Order):
    """A deterministic Order stub for testing."""

    def __init__(self, order_id, status=OrderStatus.PENDING):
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


def make_order(order_id="order-1", status=OrderStatus.PENDING):
    return DummyOrder(order_id=order_id, status=status)


def test_save_and_get_order_happy_path(repo):
    # Arrange
    order = make_order("abc", OrderStatus.PENDING)
    # Act
    saved = repo.save(order)
    retrieved = repo.get("abc")
    # Assert
    assert saved is order
    assert retrieved is order
    assert repo.count() == 1


def test_save_overwrites_existing_order(repo):
    # Arrange
    order1 = make_order("dup", OrderStatus.PENDING)
    order2 = make_order("dup", OrderStatus.COMPLETED)
    repo.save(order1)
    # Act
    repo.save(order2)
    # Assert
    assert repo.count() == 1
    assert repo.get("dup") is order2
    assert repo.get("dup").status == OrderStatus.COMPLETED


def test_get_order_not_found_raises(repo):
    # Arrange
    # Act & Assert
    with pytest.raises(OrderNotFoundError) as exc:
        repo.get("missing")
    assert "missing" in str(exc.value)


def test_get_all_returns_all_orders(repo):
    # Arrange
    orders = [make_order(f"id-{i}", OrderStatus.PENDING) for i in range(3)]
    for o in orders:
        repo.save(o)
    # Act
    all_orders = repo.get_all()
    # Assert
    assert set(all_orders) == set(orders)
    assert repo.count() == 3


def test_get_all_empty_returns_empty_list(repo):
    # Arrange/Act
    all_orders = repo.get_all()
    # Assert
    assert all_orders == []


def test_get_by_status_returns_matching_orders(repo):
    # Arrange
    o1 = make_order("a", OrderStatus.PENDING)
    o2 = make_order("b", OrderStatus.COMPLETED)
    o3 = make_order("c", OrderStatus.PENDING)
    repo.save(o1)
    repo.save(o2)
    repo.save(o3)
    # Act
    pending = repo.get_by_status(OrderStatus.PENDING)
    completed = repo.get_by_status(OrderStatus.COMPLETED)
    # Assert
    assert set(pending) == {o1, o3}
    assert completed == [o2]


def test_get_by_status_no_matches_returns_empty_list(repo):
    # Arrange
    repo.save(make_order("x", OrderStatus.PENDING))
    # Act
    result = repo.get_by_status(OrderStatus.CANCELLED)
    # Assert
    assert result == []


def test_delete_existing_order_removes_it(repo):
    # Arrange
    order = make_order("delme", OrderStatus.PENDING)
    repo.save(order)
    # Act
    repo.delete("delme")
    # Assert
    assert repo.count() == 0
    with pytest.raises(OrderNotFoundError):
        repo.get("delme")


def test_delete_nonexistent_order_raises(repo):
    # Arrange/Act/Assert
    with pytest.raises(OrderNotFoundError):
        repo.delete("nope")


def test_count_reflects_number_of_orders(repo):
    # Arrange
    assert repo.count() == 0
    repo.save(make_order("1"))
    assert repo.count() == 1
    repo.save(make_order("2"))
    assert repo.count() == 2
    repo.delete("1")
    assert repo.count() == 1
    repo.clear()
    assert repo.count() == 0


def test_clear_removes_all_orders(repo):
    # Arrange
    repo.save(make_order("a"))
    repo.save(make_order("b"))
    # Act
    repo.clear()
    # Assert
    assert repo.count() == 0
    assert repo.get_all() == []


def test_save_and_get_with_boundary_order_id(repo):
    # Arrange
    min_id = ""
    max_id = "z" * 256
    order_min = make_order(min_id)
    order_max = make_order(max_id)
    # Act
    repo.save(order_min)
    repo.save(order_max)
    # Assert
    assert repo.get(min_id) is order_min
    assert repo.get(max_id) is order_max
    assert repo.count() == 2


def test_save_and_get_with_various_statuses(repo):
    # Arrange
    for status in OrderStatus:
        order = make_order(f"order-{status.value}", status)
        repo.save(order)
    # Act
    for status in OrderStatus:
        found = repo.get_by_status(status)
        # Assert
        for o in found:
            assert o.status == status
