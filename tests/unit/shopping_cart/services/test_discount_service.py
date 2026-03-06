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


def test_add_and_get_discount_happy_path(discount_service):
    discount = Discount(
        code="SAVE10",
        discount_type=DiscountType.PERCENTAGE,
        value=10.0,
        min_order_amount=50.0,
        max_discount_amount=20.0,
    )
    discount_service.add_discount(discount)
    retrieved = discount_service.get_discount("SAVE10")
    assert retrieved == discount


def test_get_discount_invalid_code_raises(discount_service):
    with pytest.raises(InvalidDiscountError) as exc:
        discount_service.get_discount("INVALID")
    assert "Unknown discount code" in str(exc.value)


def test_add_discount_overwrites_existing(discount_service):
    d1 = Discount(
        code="DUPLICATE",
        discount_type=DiscountType.FIXED_AMOUNT,
        value=5.0,
    )
    d2 = Discount(
        code="DUPLICATE",
        discount_type=DiscountType.PERCENTAGE,
        value=15.0,
    )
    discount_service.add_discount(d1)
    discount_service.add_discount(d2)
    retrieved = discount_service.get_discount("DUPLICATE")
    assert retrieved == d2


def test_percentage_discount_happy_path(discount_service):
    discount = Discount(
        code="PERC20",
        discount_type=DiscountType.PERCENTAGE,
        value=20.0,
        min_order_amount=0.0,
        max_discount_amount=None,
    )
    discount_service.add_discount(discount)
    result = discount_service.calculate_discount("PERC20", 100.0)
    assert result == 20.0


def test_percentage_discount_with_max_cap(discount_service):
    discount = Discount(
        code="PERC10CAP15",
        discount_type=DiscountType.PERCENTAGE,
        value=10.0,
        min_order_amount=0.0,
        max_discount_amount=15.0,
    )
    discount_service.add_discount(discount)
    # 10% of 200 = 20, but cap is 15
    result = discount_service.calculate_discount("PERC10CAP15", 200.0)
    assert result == 15.0
    # 10% of 100 = 10, under cap
    result2 = discount_service.calculate_discount("PERC10CAP15", 100.0)
    assert result2 == 10.0


def test_percentage_discount_rounding(discount_service):
    discount = Discount(
        code="ROUND5",
        discount_type=DiscountType.PERCENTAGE,
        value=5.0,
    )
    discount_service.add_discount(discount)
    # 5% of 99.99 = 4.9995 -> rounded to 5.00
    result = discount_service.calculate_discount("ROUND5", 99.99)
    assert result == 5.0


def test_fixed_amount_discount_happy_path(discount_service):
    discount = Discount(
        code="FIXED5",
        discount_type=DiscountType.FIXED_AMOUNT,
        value=5.0,
    )
    discount_service.add_discount(discount)
    result = discount_service.calculate_discount("FIXED5", 100.0)
    assert result == 5.0


def test_fixed_amount_discount_cannot_exceed_order_total(discount_service):
    discount = Discount(
        code="FIXED50",
        discount_type=DiscountType.FIXED_AMOUNT,
        value=50.0,
    )
    discount_service.add_discount(discount)
    # Order total is less than discount value
    result = discount_service.calculate_discount("FIXED50", 30.0)
    assert result == 30.0


def test_buy_x_get_y_free_discount_returns_zero(discount_service):
    discount = Discount(
        code="B1G1",
        discount_type=DiscountType.BUY_X_GET_Y_FREE,
        value=0.0,
    )
    discount_service.add_discount(discount)
    result = discount_service.calculate_discount("B1G1", 100.0)
    assert result == 0.0


def test_min_order_amount_not_met_raises(discount_service):
    discount = Discount(
        code="MIN100",
        discount_type=DiscountType.PERCENTAGE,
        value=10.0,
        min_order_amount=100.0,
    )
    discount_service.add_discount(discount)
    with pytest.raises(InvalidDiscountError) as exc:
        discount_service.calculate_discount("MIN100", 99.99)
    assert "does not meet minimum" in str(exc.value)


def test_remove_discount_happy_path(discount_service):
    discount = Discount(
        code="REMOVE",
        discount_type=DiscountType.FIXED_AMOUNT,
        value=5.0,
    )
    discount_service.add_discount(discount)
    discount_service.remove_discount("REMOVE")
    with pytest.raises(InvalidDiscountError):
        discount_service.get_discount("REMOVE")


def test_remove_discount_invalid_code_raises(discount_service):
    with pytest.raises(InvalidDiscountError) as exc:
        discount_service.remove_discount("NOTFOUND")
    assert "Unknown discount code" in str(exc.value)


def test_list_discounts_returns_all(discount_service):
    d1 = Discount(
        code="A",
        discount_type=DiscountType.PERCENTAGE,
        value=5.0,
    )
    d2 = Discount(
        code="B",
        discount_type=DiscountType.FIXED_AMOUNT,
        value=10.0,
    )
    discount_service.add_discount(d1)
    discount_service.add_discount(d2)
    discounts = discount_service.list_discounts()
    assert set(discounts) == {d1, d2}


def test_clear_removes_all_discounts(discount_service):
    d1 = Discount(
        code="A",
        discount_type=DiscountType.PERCENTAGE,
        value=5.0,
    )
    discount_service.add_discount(d1)
    discount_service.clear()
    assert discount_service.list_discounts() == []


def test_discount_negative_value_raises():
    with pytest.raises(InvalidDiscountError) as exc:
        Discount(
            code="NEG",
            discount_type=DiscountType.FIXED_AMOUNT,
            value=-5.0,
        )
    assert "cannot be negative" in str(exc.value)


def test_discount_zero_value_allowed():
    d = Discount(
        code="ZERO",
        discount_type=DiscountType.FIXED_AMOUNT,
        value=0.0,
    )
    assert d.value == 0.0


def test_equivalent_percentage_and_fixed_discount(discount_service):
    # Reconciliation: 10% of 50 == 5 fixed
    perc = Discount(
        code="P10",
        discount_type=DiscountType.PERCENTAGE,
        value=10.0,
    )
    fixed = Discount(
        code="F5",
        discount_type=DiscountType.FIXED_AMOUNT,
        value=5.0,
    )
    discount_service.add_discount(perc)
    discount_service.add_discount(fixed)
    perc_amt = discount_service.calculate_discount("P10", 50.0)
    fixed_amt = discount_service.calculate_discount("F5", 50.0)
    assert perc_amt == fixed_amt == 5.0


def test_discount_min_order_amount_boundary(discount_service):
    discount = Discount(
        code="BOUNDARY",
        discount_type=DiscountType.PERCENTAGE,
        value=10.0,
        min_order_amount=100.0,
    )
    discount_service.add_discount(discount)
    # Exactly at boundary
    result = discount_service.calculate_discount("BOUNDARY", 100.0)
    assert result == 10.0
    # Just below boundary
    with pytest.raises(InvalidDiscountError):
        discount_service.calculate_discount("BOUNDARY", 99.99)
    # Just above boundary
    result2 = discount_service.calculate_discount("BOUNDARY", 100.01)
    assert result2 == pytest.approx(10.00, abs=0.01)
