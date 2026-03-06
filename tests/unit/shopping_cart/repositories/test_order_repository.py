import pytest

from shopping_cart.repositories.order_repository import OrderRepository
from shopping_cart.exceptions import OrderNotFoundError
from shopping_cart.models.order import Order, OrderStatus


class DummyOrder(Order):
    """A minimal Order subclass for deterministic testing."""

    def __init__(self, order_id: str, status: OrderStatus):
        # Only set required attributes for testing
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
def sample_orders():
    return [
        DummyOrder("order1", OrderStatus.PENDING),
        DummyOrder("order2", OrderStatus.COMPLETED),
        DummyOrder("order3", OrderStatus.PENDING),
        DummyOrder("order4", OrderStatus.CANCELLED),
    ]


def test_save_and_get_order_happy_path(repo):
    order = DummyOrder("abc123", OrderStatus.PENDING)
    saved = repo.save(order)
    assert saved is order
    retrieved = repo.get("abc123")
    assert retrieved is order
    assert retrieved.order_id == "abc123"
    assert retrieved.status == OrderStatus.PENDING


def test_save_overwrites_existing_order(repo):
    order1 = DummyOrder("dup", OrderStatus.PENDING)
    order2 = DummyOrder("dup", OrderStatus.COMPLETED)
    repo.save(order1)
    repo.save(order2)
    retrieved = repo.get("dup")
    assert retrieved is order2
    assert retrieved.status == OrderStatus.COMPLETED


def test_get_order_not_found_raises(repo):
    with pytest.raises(OrderNotFoundError) as exc:
        repo.get("missing")
    assert "missing" in str(exc.value)


def test_get_all_returns_all_orders(repo, sample_orders):
    for o in sample_orders:
        repo.save(o)
    all_orders = repo.get_all()
    assert set(all_orders) == set(sample_orders)
    assert len(all_orders) == len(sample_orders)


def test_get_all_empty_returns_empty_list(repo):
    assert repo.get_all() == []


def test_get_by_status_returns_matching_orders(repo, sample_orders):
    for o in sample_orders:
        repo.save(o)
    pending_orders = repo.get_by_status(OrderStatus.PENDING)
    assert set(pending_orders) == {sample_orders[0], sample_orders[2]}
    completed_orders = repo.get_by_status(OrderStatus.COMPLETED)
    assert completed_orders == [sample_orders[1]]
    cancelled_orders = repo.get_by_status(OrderStatus.CANCELLED)
    assert cancelled_orders == [sample_orders[3]]


def test_get_by_status_no_matches_returns_empty_list(repo, sample_orders):
    for o in sample_orders:
        repo.save(o)
    shipped_orders = repo.get_by_status(OrderStatus.SHIPPED)
    assert shipped_orders == []


def test_delete_existing_order_removes_it(repo, sample_orders):
    for o in sample_orders:
        repo.save(o)
    repo.delete("order2")
    with pytest.raises(OrderNotFoundError):
        repo.get("order2")
    remaining = repo.get_all()
    assert set(remaining) == {sample_orders[0], sample_orders[2], sample_orders[3]}


def test_delete_nonexistent_order_raises(repo):
    with pytest.raises(OrderNotFoundError) as exc:
        repo.delete("not-there")
    assert "not-there" in str(exc.value)


def test_count_returns_correct_number(repo, sample_orders):
    assert repo.count() == 0
    repo.save(sample_orders[0])
    assert repo.count() == 1
    repo.save(sample_orders[1])
    assert repo.count() == 2
    repo.delete(sample_orders[0].order_id)
    assert repo.count() == 1
    repo.clear()
    assert repo.count() == 0


def test_clear_removes_all_orders(repo, sample_orders):
    for o in sample_orders:
        repo.save(o)
    assert repo.count() == len(sample_orders)
    repo.clear()
    assert repo.count() == 0
    assert repo.get_all() == []


def test_save_and_get_order_with_empty_id(repo):
    order = DummyOrder("", OrderStatus.PENDING)
    repo = OrderRepository()
    repo.save(order)
    retrieved = repo.get("")
    assert retrieved is order
    assert repo.count() == 1
    repo.delete("")
    assert repo.count() == 0


def test_save_and_get_order_with_long_id(repo):
    long_id = "x" * 1024
    order = DummyOrder(long_id, OrderStatus.PENDING)
    repo.save(order)
    retrieved = repo.get(long_id)
    assert retrieved is order
    repo.delete(long_id)
    assert repo.count() == 0


def test_multiple_orders_with_same_status(repo):
    orders = [
        DummyOrder("a", OrderStatus.PENDING),
        DummyOrder("b", OrderStatus.PENDING),
        DummyOrder("c", OrderStatus.PENDING),
    ]
    for o in orders:
        repo.save(o)
    result = repo.get_by_status(OrderStatus.PENDING)
    assert set(result) == set(orders)
    repo.delete("b")
    result = repo.get_by_status(OrderStatus.PENDING)
    assert set(result) == {orders[0], orders[2]}


def test_reconciliation_get_and_get_all_consistency(repo, sample_orders):
    for o in sample_orders:
        repo.save(o)
    all_orders = repo.get_all()
    for o in all_orders:
        assert repo.get(o.order_id) == o
    # After clear, both should be empty
    repo.clear()
    assert repo.get_all() == []
    for o in sample_orders:
        with pytest.raises(OrderNotFoundError):
            repo.get(o.order_id)
