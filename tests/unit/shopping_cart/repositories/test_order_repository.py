import pytest

from shopping_cart.repositories.order_repository import OrderRepository
from shopping_cart.exceptions import OrderNotFoundError
from shopping_cart.models.order import Order, OrderStatus


@pytest.fixture
def sample_orders():
    return [
        Order(order_id="order1", status=OrderStatus.PENDING, items=[], total=10.0),
        Order(order_id="order2", status=OrderStatus.COMPLETED, items=[], total=20.0),
        Order(order_id="order3", status=OrderStatus.PENDING, items=[], total=30.0),
    ]


@pytest.fixture
def repo():
    return OrderRepository()


def test_save_and_get_order_happy_path(repo):
    order = Order(order_id="abc", status=OrderStatus.PENDING, items=[], total=42.0)
    saved = repo.save(order)
    assert saved is order
    retrieved = repo.get("abc")
    assert retrieved is order
    assert retrieved.order_id == "abc"
    assert retrieved.status == OrderStatus.PENDING
    assert retrieved.total == 42.0


def test_save_overwrites_existing_order(repo):
    order1 = Order(order_id="dup", status=OrderStatus.PENDING, items=[], total=1.0)
    order2 = Order(order_id="dup", status=OrderStatus.COMPLETED, items=[], total=2.0)
    repo.save(order1)
    repo.save(order2)
    retrieved = repo.get("dup")
    assert retrieved is order2
    assert retrieved.status == OrderStatus.COMPLETED
    assert retrieved.total == 2.0


def test_get_order_not_found_raises(repo):
    with pytest.raises(OrderNotFoundError) as exc:
        repo.get("missing")
    assert "missing" in str(exc.value)


def test_get_all_returns_all_orders(repo, sample_orders):
    for order in sample_orders:
        repo.save(order)
    all_orders = repo.get_all()
    assert set(o.order_id for o in all_orders) == {"order1", "order2", "order3"}


def test_get_all_empty_returns_empty_list(repo):
    assert repo.get_all() == []


def test_get_by_status_returns_matching_orders(repo, sample_orders):
    for order in sample_orders:
        repo.save(order)
    pending_orders = repo.get_by_status(OrderStatus.PENDING)
    completed_orders = repo.get_by_status(OrderStatus.COMPLETED)
    assert set(o.order_id for o in pending_orders) == {"order1", "order3"}
    assert set(o.order_id for o in completed_orders) == {"order2"}


def test_get_by_status_no_matches_returns_empty_list(repo, sample_orders):
    for order in sample_orders:
        repo.save(order)
    cancelled_orders = repo.get_by_status(OrderStatus.CANCELLED)
    assert cancelled_orders == []


def test_delete_existing_order_removes_it(repo, sample_orders):
    for order in sample_orders:
        repo.save(order)
    repo.delete("order2")
    assert "order2" not in [o.order_id for o in repo.get_all()]
    assert repo.count() == 2


def test_delete_nonexistent_order_raises(repo):
    with pytest.raises(OrderNotFoundError) as exc:
        repo.delete("nope")
    assert "nope" in str(exc.value)


def test_count_returns_correct_number(repo, sample_orders):
    assert repo.count() == 0
    repo.save(sample_orders[0])
    assert repo.count() == 1
    repo.save(sample_orders[1])
    assert repo.count() == 2
    repo.delete(sample_orders[0].order_id)
    assert repo.count() == 1


def test_clear_removes_all_orders(repo, sample_orders):
    for order in sample_orders:
        repo.save(order)
    repo.clear()
    assert repo.count() == 0
    assert repo.get_all() == []


def test_boundary_order_id_empty_string(repo):
    order = Order(order_id="", status=OrderStatus.PENDING, items=[], total=0.0)
    repo.save(order)
    retrieved = repo.get("")
    assert retrieved is order
    repo.delete("")
    assert repo.count() == 0


def test_boundary_order_id_long_string(repo):
    long_id = "x" * 1024
    order = Order(order_id=long_id, status=OrderStatus.PENDING, items=[], total=0.0)
    repo.save(order)
    assert repo.get(long_id) is order
    repo.delete(long_id)
    assert repo.count() == 0


def test_save_and_get_multiple_orders_with_same_status(repo):
    order1 = Order(order_id="a", status=OrderStatus.PENDING, items=[], total=1.0)
    order2 = Order(order_id="b", status=OrderStatus.PENDING, items=[], total=2.0)
    repo.save(order1)
    repo.save(order2)
    pending_orders = repo.get_by_status(OrderStatus.PENDING)
    assert set(o.order_id for o in pending_orders) == {"a", "b"}


def test_reconciliation_get_and_get_all_consistency(repo, sample_orders):
    for order in sample_orders:
        repo.save(order)
    all_orders = repo.get_all()
    for order in all_orders:
        assert repo.get(order.order_id) is order
