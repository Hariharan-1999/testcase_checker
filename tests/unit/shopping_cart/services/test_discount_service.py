import pytest

from shopping_cart.services.discount_service import (
    DiscountService,
    Discount,
    DiscountType,
)
from shopping_cart.exceptions import InvalidDiscountError

def make_discount(
    code="TEST",
    discount_type=DiscountType.PERCENTAGE,
    value=10.0,
    min_order_amount=0.0,
    max_discount_amount=None,
):
    return Discount(
        code=code,
        discount_type=discount_type,
        value=value,
        min_order_amount=min_order_amount,
        max_discount_amount=max_discount_amount,
    )

@pytest.fixture
def service():
    svc = DiscountService()
    yield svc
    svc.clear()

def test_add_and_get_discount_happy_path(service):
    discount = make_discount(code="SAVE10")
    service.add_discount(discount)
    retrieved = service.get_discount("SAVE10")
    assert retrieved == discount

def test_get_discount_unknown_code_raises(service):
    with pytest.raises(InvalidDiscountError) as exc:
        service.get_discount("UNKNOWN")
    assert "Unknown discount code" in str(exc.value)

def test_add_discount_overwrites_existing(service):
    d1 = make_discount(code="DUPLICATE", value=5.0)
    d2 = make_discount(code="DUPLICATE", value=15.0)
    service.add_discount(d1)
    service.add_discount(d2)
    assert service.get_discount("DUPLICATE").value == 15.0

def test_remove_discount_happy_path(service):
    discount = make_discount(code="REMOVE")
    service.add_discount(discount)
    service.remove_discount("REMOVE")
    with pytest.raises(InvalidDiscountError):
        service.get_discount("REMOVE")

def test_remove_discount_unknown_code_raises(service):
    with pytest.raises(InvalidDiscountError) as exc:
        service.remove_discount("NOTFOUND")
    assert "Unknown discount code" in str(exc.value)

def test_list_discounts_returns_all(service):
    d1 = make_discount(code="A")
    d2 = make_discount(code="B")
    service.add_discount(d1)
    service.add_discount(d2)
    discounts = service.list_discounts()
    assert set(discounts) == {d1, d2}

def test_clear_removes_all_discounts(service):
    d1 = make_discount(code="A")
    d2 = make_discount(code="B")
    service.add_discount(d1)
    service.add_discount(d2)
    service.clear()
    assert service.list_discounts() == []

def test_discount_negative_value_raises():
    with pytest.raises(InvalidDiscountError) as exc:
        make_discount(value=-5.0)
    assert "cannot be negative" in str(exc.value)

@pytest.mark.parametrize(
    "order_total, value, expected",
    [
        (100.0, 10.0, 10.0),   # 10% of 100
        (50.0, 20.0, 10.0),    # 20% of 50
        (0.0, 10.0, 0.0),      # 10% of 0
        (99.99, 15.0, round(99.99 * 0.15, 2)),  # rounding
    ],
)
def test_calculate_discount_percentage(service, order_total, value, expected):
    discount = make_discount(
        code="PERC",
        discount_type=DiscountType.PERCENTAGE,
        value=value,
    )
    service.add_discount(discount)
    result = service.calculate_discount("PERC", order_total)
    assert result == expected

def test_calculate_discount_percentage_with_max_cap(service):
    discount = make_discount(
        code="CAP",
        discount_type=DiscountType.PERCENTAGE,
        value=50.0,
        max_discount_amount=20.0,
    )
    service.add_discount(discount)
    # 50% of 100 = 50, but capped at 20
    assert service.calculate_discount("CAP", 100.0) == 20.0
    # 50% of 30 = 15, under cap
    assert service.calculate_discount("CAP", 30.0) == 15.0

def test_calculate_discount_percentage_min_order_amount(service):
    discount = make_discount(
        code="MIN",
        discount_type=DiscountType.PERCENTAGE,
        value=10.0,
        min_order_amount=50.0,
    )
    service.add_discount(discount)
    # Meets min
    assert service.calculate_discount("MIN", 50.0) == 5.0
    # Below min
    with pytest.raises(InvalidDiscountError) as exc:
        service.calculate_discount("MIN", 49.99)
    assert "does not meet minimum" in str(exc.value)

@pytest.mark.parametrize(
    "order_total, value, expected",
    [
        (100.0, 10.0, 10.0),
        (5.0, 10.0, 5.0),   # can't exceed order total
        (0.0, 10.0, 0.0),
        (10.0, 10.0, 10.0),
    ],
)
def test_calculate_discount_fixed_amount(service, order_total, value, expected):
    discount = make_discount(
        code="FIXED",
        discount_type=DiscountType.FIXED_AMOUNT,
        value=value,
    )
    service.add_discount(discount)
    result = service.calculate_discount("FIXED", order_total)
    assert result == expected

def test_calculate_discount_fixed_amount_min_order(service):
    discount = make_discount(
        code="FIXEDMIN",
        discount_type=DiscountType.FIXED_AMOUNT,
        value=10.0,
        min_order_amount=20.0,
    )
    service.add_discount(discount)
    # Meets min
    assert service.calculate_discount("FIXEDMIN", 20.0) == 10.0
    # Below min
    with pytest.raises(InvalidDiscountError) as exc:
        service.calculate_discount("FIXEDMIN", 19.99)
    assert "does not meet minimum" in str(exc.value)

def test_calculate_discount_buy_x_get_y_free_returns_zero(service):
    discount = make_discount(
        code="BOGO",
        discount_type=DiscountType.BUY_X_GET_Y_FREE,
        value=1.0,
    )
    service.add_discount(discount)
    # Always returns 0.0, handled at item level
    assert service.calculate_discount("BOGO", 100.0) == 0.0

def test_calculate_discount_unknown_code_raises(service):
    with pytest.raises(InvalidDiscountError) as exc:
        service.calculate_discount("NOPE", 100.0)
    assert "Unknown discount code" in str(exc.value)

def test_calculate_discount_zero_order_total(service):
    discount = make_discount(
        code="ZERO",
        discount_type=DiscountType.PERCENTAGE,
        value=10.0,
    )
    service.add_discount(discount)
    assert service.calculate_discount("ZERO", 0.0) == 0.0

def test_calculate_discount_percentage_with_zero_value(service):
    discount = make_discount(
        code="ZEROVAL",
        discount_type=DiscountType.PERCENTAGE,
        value=0.0,
    )
    service.add_discount(discount)
    assert service.calculate_discount("ZEROVAL", 100.0) == 0.0

def test_calculate_discount_fixed_amount_with_zero_value(service):
    discount = make_discount(
        code="ZEROFIXED",
        discount_type=DiscountType.FIXED_AMOUNT,
        value=0.0,
    )
    service.add_discount(discount)
    assert service.calculate_discount("ZEROFIXED", 100.0) == 0.0

def test_discount_repr_and_equality():
    d1 = make_discount(code="EQ", value=5.0)
    d2 = make_discount(code="EQ", value=5.0)
    d3 = make_discount(code="NEQ", value=5.0)
    assert d1 == d2
    assert d1 != d3
    assert repr(d1).startswith("Discount(")
    assert "EQ" in repr(d1)
    assert "5.0" in repr(d1)
