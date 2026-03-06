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


def make_discount(**kwargs):
    defaults = {
        "code": "TEST10",
        "discount_type": DiscountType.PERCENTAGE,
        "value": 10.0,
        "min_order_amount": 0.0,
        "max_discount_amount": None,
    }
    defaults.update(kwargs)
    return Discount(**defaults)


def test_add_and_get_discount_happy_path(discount_service):
    discount = make_discount(code="SAVE10")
    discount_service.add_discount(discount)
    retrieved = discount_service.get_discount("SAVE10")
    assert retrieved == discount


def test_get_discount_unknown_code_raises(discount_service):
    with pytest.raises(InvalidDiscountError) as exc:
        discount_service.get_discount("UNKNOWN")
    assert "Unknown discount code" in str(exc.value)


def test_add_discount_overwrites_existing(discount_service):
    d1 = make_discount(code="DUPLICATE", value=5.0)
    d2 = make_discount(code="DUPLICATE", value=15.0)
    discount_service.add_discount(d1)
    discount_service.add_discount(d2)
    retrieved = discount_service.get_discount("DUPLICATE")
    assert retrieved == d2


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


def test_calculate_discount_percentage_happy_path(discount_service):
    discount = make_discount(code="PERC", discount_type=DiscountType.PERCENTAGE, value=20.0)
    discount_service.add_discount(discount)
    result = discount_service.calculate_discount("PERC", 200.0)
    assert result == 40.0  # 20% of 200


def test_calculate_discount_percentage_with_max_cap(discount_service):
    discount = make_discount(
        code="CAP",
        discount_type=DiscountType.PERCENTAGE,
        value=50.0,
        max_discount_amount=30.0,
    )
    discount_service.add_discount(discount)
    result = discount_service.calculate_discount("CAP", 100.0)
    assert result == 30.0  # 50% of 100 is 50, but capped at 30


def test_calculate_discount_percentage_no_cap(discount_service):
    discount = make_discount(
        code="NOCAP",
        discount_type=DiscountType.PERCENTAGE,
        value=10.0,
        max_discount_amount=None,
    )
    discount_service.add_discount(discount)
    result = discount_service.calculate_discount("NOCAP", 150.0)
    assert result == 15.0


def test_calculate_discount_percentage_rounding(discount_service):
    discount = make_discount(
        code="ROUND",
        discount_type=DiscountType.PERCENTAGE,
        value=12.345,
    )
    discount_service.add_discount(discount)
    result = discount_service.calculate_discount("ROUND", 123.45)
    assert result == round(123.45 * (12.345 / 100), 2)


def test_calculate_discount_fixed_amount_happy_path(discount_service):
    discount = make_discount(
        code="FIXED",
        discount_type=DiscountType.FIXED_AMOUNT,
        value=25.0,
    )
    discount_service.add_discount(discount)
    result = discount_service.calculate_discount("FIXED", 100.0)
    assert result == 25.0


def test_calculate_discount_fixed_amount_cannot_exceed_order_total(discount_service):
    discount = make_discount(
        code="FIXED2",
        discount_type=DiscountType.FIXED_AMOUNT,
        value=50.0,
    )
    discount_service.add_discount(discount)
    result = discount_service.calculate_discount("FIXED2", 30.0)
    assert result == 30.0  # can't discount more than order total


def test_calculate_discount_buy_x_get_y_free_returns_zero(discount_service):
    discount = make_discount(
        code="BOGO",
        discount_type=DiscountType.BUY_X_GET_Y_FREE,
        value=1.0,
    )
    discount_service.add_discount(discount)
    result = discount_service.calculate_discount("BOGO", 100.0)
    assert result == 0.0


def test_calculate_discount_min_order_amount_not_met_raises(discount_service):
    discount = make_discount(
        code="MINREQ",
        discount_type=DiscountType.PERCENTAGE,
        value=10.0,
        min_order_amount=100.0,
    )
    discount_service.add_discount(discount)
    with pytest.raises(InvalidDiscountError) as exc:
        discount_service.calculate_discount("MINREQ", 99.99)
    assert "does not meet minimum" in str(exc.value)


def test_calculate_discount_min_order_amount_boundary(discount_service):
    discount = make_discount(
        code="MINBOUND",
        discount_type=DiscountType.PERCENTAGE,
        value=10.0,
        min_order_amount=50.0,
    )
    discount_service.add_discount(discount)
    result = discount_service.calculate_discount("MINBOUND", 50.0)
    assert result == 5.0


def test_calculate_discount_unknown_code_raises(discount_service):
    with pytest.raises(InvalidDiscountError) as exc:
        discount_service.calculate_discount("NOPE", 100.0)
    assert "Unknown discount code" in str(exc.value)


def test_calculate_discount_zero_order_total(discount_service):
    discount = make_discount(
        code="ZERO",
        discount_type=DiscountType.PERCENTAGE,
        value=10.0,
    )
    discount_service.add_discount(discount)
    result = discount_service.calculate_discount("ZERO", 0.0)
    assert result == 0.0


def test_calculate_discount_zero_value_percentage(discount_service):
    discount = make_discount(
        code="ZEROVAL",
        discount_type=DiscountType.PERCENTAGE,
        value=0.0,
    )
    discount_service.add_discount(discount)
    result = discount_service.calculate_discount("ZEROVAL", 100.0)
    assert result == 0.0


def test_calculate_discount_zero_value_fixed(discount_service):
    discount = make_discount(
        code="ZEROFIX",
        discount_type=DiscountType.FIXED_AMOUNT,
        value=0.0,
    )
    discount_service.add_discount(discount)
    result = discount_service.calculate_discount("ZEROFIX", 100.0)
    assert result == 0.0


def test_discount_equality_and_hash():
    d1 = make_discount(code="EQ", value=5.0)
    d2 = make_discount(code="EQ", value=5.0)
    d3 = make_discount(code="NEQ", value=5.0)
    assert d1 == d2
    assert d1 != d3
    assert hash(d1) == hash(d2)
    assert hash(d1) != hash(d3)
