import pytest

from shopping_cart.services.discount_service import (
    DiscountService,
    Discount,
    DiscountType,
)
from shopping_cart.exceptions import InvalidDiscountError


@pytest.fixture
def discount_service():
    return DiscountService()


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
    retrieved = discount_service.get_discount(discount.code)
    assert retrieved == discount


def test_get_discount_unknown_code_raises(discount_service):
    with pytest.raises(InvalidDiscountError) as exc:
        discount_service.get_discount("UNKNOWN")
    assert "Unknown discount code" in str(exc.value)


def test_add_discount_overwrites_existing(discount_service):
    discount1 = make_discount(code="DUPLICATE", value=5.0)
    discount2 = make_discount(code="DUPLICATE", value=15.0)
    discount_service.add_discount(discount1)
    discount_service.add_discount(discount2)
    retrieved = discount_service.get_discount("DUPLICATE")
    assert retrieved == discount2


def test_percentage_discount_basic(discount_service):
    discount = make_discount(code="PERC20", discount_type=DiscountType.PERCENTAGE, value=20.0)
    discount_service.add_discount(discount)
    result = discount_service.calculate_discount("PERC20", 100.0)
    assert result == 20.0


def test_percentage_discount_with_max_cap(discount_service):
    discount = make_discount(
        code="PERC_CAP",
        discount_type=DiscountType.PERCENTAGE,
        value=50.0,
        max_discount_amount=30.0,
    )
    discount_service.add_discount(discount)
    # 50% of 100 = 50, but capped at 30
    result = discount_service.calculate_discount("PERC_CAP", 100.0)
    assert result == 30.0
    # 50% of 40 = 20, under cap
    result2 = discount_service.calculate_discount("PERC_CAP", 40.0)
    assert result2 == 20.0


def test_percentage_discount_rounding(discount_service):
    discount = make_discount(code="ROUND", discount_type=DiscountType.PERCENTAGE, value=12.5)
    discount_service.add_discount(discount)
    # 12.5% of 99.99 = 12.49875 -> rounded to 12.50
    result = discount_service.calculate_discount("ROUND", 99.99)
    assert result == 12.5


def test_fixed_amount_discount_basic(discount_service):
    discount = make_discount(code="FIXED5", discount_type=DiscountType.FIXED_AMOUNT, value=5.0)
    discount_service.add_discount(discount)
    result = discount_service.calculate_discount("FIXED5", 100.0)
    assert result == 5.0


def test_fixed_amount_discount_cannot_exceed_order_total(discount_service):
    discount = make_discount(code="FIXED10", discount_type=DiscountType.FIXED_AMOUNT, value=10.0)
    discount_service.add_discount(discount)
    # Order total less than discount value
    result = discount_service.calculate_discount("FIXED10", 7.0)
    assert result == 7.0


def test_buy_x_get_y_free_discount_returns_zero(discount_service):
    discount = make_discount(code="BXYF", discount_type=DiscountType.BUY_X_GET_Y_FREE, value=1.0)
    discount_service.add_discount(discount)
    result = discount_service.calculate_discount("BXYF", 100.0)
    assert result == 0.0


def test_min_order_amount_enforced(discount_service):
    discount = make_discount(code="MIN50", discount_type=DiscountType.PERCENTAGE, value=10.0, min_order_amount=50.0)
    discount_service.add_discount(discount)
    # Order total below minimum
    with pytest.raises(InvalidDiscountError) as exc:
        discount_service.calculate_discount("MIN50", 49.99)
    assert "does not meet minimum" in str(exc.value)
    # Order total exactly at minimum
    result = discount_service.calculate_discount("MIN50", 50.0)
    assert result == 5.0


def test_remove_discount_happy_path(discount_service):
    discount = make_discount(code="REMOVE")
    discount_service.add_discount(discount)
    discount_service.remove_discount("REMOVE")
    with pytest.raises(InvalidDiscountError):
        discount_service.get_discount("REMOVE")


def test_remove_discount_unknown_code_raises(discount_service):
    with pytest.raises(InvalidDiscountError) as exc:
        discount_service.remove_discount("NOTFOUND")
    assert "Unknown discount code" in str(exc.value)


def test_list_discounts_returns_all(discount_service):
    d1 = make_discount(code="A")
    d2 = make_discount(code="B")
    discount_service.add_discount(d1)
    discount_service.add_discount(d2)
    discounts = discount_service.list_discounts()
    assert set(discounts) == {d1, d2}


def test_clear_removes_all_discounts(discount_service):
    d1 = make_discount(code="A")
    d2 = make_discount(code="B")
    discount_service.add_discount(d1)
    discount_service.add_discount(d2)
    discount_service.clear()
    assert discount_service.list_discounts() == []


def test_discount_negative_value_raises():
    with pytest.raises(InvalidDiscountError) as exc:
        Discount(
            code="NEG",
            discount_type=DiscountType.PERCENTAGE,
            value=-5.0,
        )
    assert "cannot be negative" in str(exc.value)


def test_discount_zero_value_allowed():
    d = Discount(
        code="ZERO",
        discount_type=DiscountType.PERCENTAGE,
        value=0.0,
    )
    assert d.value == 0.0


def test_discount_max_discount_amount_none_allows_full_percentage(discount_service):
    discount = make_discount(code="NOCAP", discount_type=DiscountType.PERCENTAGE, value=25.0, max_discount_amount=None)
    discount_service.add_discount(discount)
    result = discount_service.calculate_discount("NOCAP", 200.0)
    assert result == 50.0


def test_discount_min_order_amount_zero_allows_any_order(discount_service):
    discount = make_discount(code="ANY", discount_type=DiscountType.FIXED_AMOUNT, value=5.0, min_order_amount=0.0)
    discount_service.add_discount(discount)
    result = discount_service.calculate_discount("ANY", 1.0)
    assert result == 1.0


def test_discount_type_branch_coverage(discount_service):
    # PERCENTAGE
    d1 = make_discount(code="P", discount_type=DiscountType.PERCENTAGE, value=10.0)
    # FIXED_AMOUNT
    d2 = make_discount(code="F", discount_type=DiscountType.FIXED_AMOUNT, value=3.0)
    # BUY_X_GET_Y_FREE
    d3 = make_discount(code="B", discount_type=DiscountType.BUY_X_GET_Y_FREE, value=1.0)
    discount_service.add_discount(d1)
    discount_service.add_discount(d2)
    discount_service.add_discount(d3)
    assert discount_service.calculate_discount("P", 50.0) == 5.0
    assert discount_service.calculate_discount("F", 50.0) == 3.0
    assert discount_service.calculate_discount("B", 50.0) == 0.0


def test_discount_repr_and_equality():
    d1 = Discount(
        code="EQ",
        discount_type=DiscountType.PERCENTAGE,
        value=10.0,
        min_order_amount=5.0,
        max_discount_amount=20.0,
    )
    d2 = Discount(
        code="EQ",
        discount_type=DiscountType.PERCENTAGE,
        value=10.0,
        min_order_amount=5.0,
        max_discount_amount=20.0,
    )
    assert d1 == d2
    assert repr(d1).startswith("Discount(")
