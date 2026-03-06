import pytest

from shopping_cart.services.discount_service import (
    DiscountService,
    Discount,
    DiscountType,
)
from shopping_cart.exceptions import InvalidDiscountError


@pytest.fixture
def discount_service():
    service = DiscountService()
    return service


def make_discount(
    code="TEST10",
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


def test_add_and_get_discount_happy_path(discount_service):
    discount = make_discount()
    discount_service.add_discount(discount)
    retrieved = discount_service.get_discount("TEST10")
    assert retrieved == discount


def test_get_discount_unknown_code_raises(discount_service):
    with pytest.raises(InvalidDiscountError) as exc:
        discount_service.get_discount("UNKNOWN")
    assert "Unknown discount code" in str(exc.value)


def test_add_discount_overwrites_existing(discount_service):
    d1 = make_discount(value=5.0)
    d2 = make_discount(value=15.0)
    discount_service.add_discount(d1)
    discount_service.add_discount(d2)
    retrieved = discount_service.get_discount("TEST10")
    assert retrieved.value == 15.0


def test_percentage_discount_basic(discount_service):
    discount = make_discount(value=20.0)
    discount_service.add_discount(discount)
    result = discount_service.calculate_discount("TEST10", 100.0)
    assert result == 20.0


def test_percentage_discount_with_max_cap(discount_service):
    discount = make_discount(value=50.0, max_discount_amount=30.0)
    discount_service.add_discount(discount)
    # 50% of 100 = 50, but cap is 30
    result = discount_service.calculate_discount("TEST10", 100.0)
    assert result == 30.0
    # 50% of 40 = 20, under cap
    result2 = discount_service.calculate_discount("TEST10", 40.0)
    assert result2 == 20.0


def test_percentage_discount_min_order_amount_not_met(discount_service):
    discount = make_discount(value=10.0, min_order_amount=50.0)
    discount_service.add_discount(discount)
    with pytest.raises(InvalidDiscountError) as exc:
        discount_service.calculate_discount("TEST10", 40.0)
    assert "does not meet minimum" in str(exc.value)


def test_fixed_amount_discount_basic(discount_service):
    discount = make_discount(
        discount_type=DiscountType.FIXED_AMOUNT, value=15.0
    )
    discount_service.add_discount(discount)
    result = discount_service.calculate_discount("TEST10", 100.0)
    assert result == 15.0


def test_fixed_amount_discount_cannot_exceed_order_total(discount_service):
    discount = make_discount(
        discount_type=DiscountType.FIXED_AMOUNT, value=50.0
    )
    discount_service.add_discount(discount)
    # Order total is less than discount value
    result = discount_service.calculate_discount("TEST10", 30.0)
    assert result == 30.0


def test_buy_x_get_y_free_discount_returns_zero(discount_service):
    discount = make_discount(
        discount_type=DiscountType.BUY_X_GET_Y_FREE, value=1.0
    )
    discount_service.add_discount(discount)
    result = discount_service.calculate_discount("TEST10", 100.0)
    assert result == 0.0


def test_discount_value_negative_raises():
    with pytest.raises(InvalidDiscountError) as exc:
        Discount(
            code="NEG",
            discount_type=DiscountType.PERCENTAGE,
            value=-5.0,
        )
    assert "cannot be negative" in str(exc.value)


def test_remove_discount_happy_path(discount_service):
    discount = make_discount()
    discount_service.add_discount(discount)
    discount_service.remove_discount("TEST10")
    with pytest.raises(InvalidDiscountError):
        discount_service.get_discount("TEST10")


def test_remove_discount_unknown_code_raises(discount_service):
    with pytest.raises(InvalidDiscountError) as exc:
        discount_service.remove_discount("DOESNOTEXIST")
    assert "Unknown discount code" in str(exc.value)


def test_list_discounts_returns_all(discount_service):
    d1 = make_discount(code="A")
    d2 = make_discount(code="B")
    discount_service.add_discount(d1)
    discount_service.add_discount(d2)
    discounts = discount_service.list_discounts()
    codes = {d.code for d in discounts}
    assert codes == {"A", "B"}


def test_clear_removes_all_discounts(discount_service):
    d1 = make_discount(code="A")
    d2 = make_discount(code="B")
    discount_service.add_discount(d1)
    discount_service.add_discount(d2)
    discount_service.clear()
    assert discount_service.list_discounts() == []


def test_percentage_discount_rounding(discount_service):
    discount = make_discount(value=12.5)
    discount_service.add_discount(discount)
    # 12.5% of 99.99 = 12.49875 -> rounded to 12.50
    result = discount_service.calculate_discount("TEST10", 99.99)
    assert result == 12.5


def test_min_order_amount_boundary(discount_service):
    discount = make_discount(min_order_amount=50.0)
    discount_service.add_discount(discount)
    # Exactly at boundary
    result = discount_service.calculate_discount("TEST10", 50.0)
    assert result == 5.0  # 10% of 50


def test_fixed_amount_discount_zero(discount_service):
    discount = make_discount(discount_type=DiscountType.FIXED_AMOUNT, value=0.0)
    discount_service.add_discount(discount)
    result = discount_service.calculate_discount("TEST10", 100.0)
    assert result == 0.0


def test_percentage_discount_zero(discount_service):
    discount = make_discount(value=0.0)
    discount_service.add_discount(discount)
    result = discount_service.calculate_discount("TEST10", 100.0)
    assert result == 0.0


def test_list_discounts_empty(discount_service):
    assert discount_service.list_discounts() == []
