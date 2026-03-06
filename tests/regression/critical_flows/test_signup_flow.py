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
    yield service
    service.clear()


def test_add_and_get_discount(discount_service):
    # Arrange
    discount = Discount(
        code="WELCOME10",
        discount_type=DiscountType.PERCENTAGE,
        value=10.0,
        min_order_amount=50.0,
        max_discount_amount=20.0,
    )
    # Act
    discount_service.add_discount(discount)
    retrieved = discount_service.get_discount("WELCOME10")
    # Assert
    assert retrieved == discount


def test_get_discount_invalid_code_raises(discount_service):
    # Arrange/Act/Assert
    with pytest.raises(InvalidDiscountError) as exc:
        discount_service.get_discount("INVALID")
    assert "Unknown discount code" in str(exc.value)


def test_add_discount_overwrites_existing(discount_service):
    # Arrange
    discount1 = Discount(
        code="SAVE5",
        discount_type=DiscountType.FIXED_AMOUNT,
        value=5.0,
    )
    discount2 = Discount(
        code="SAVE5",
        discount_type=DiscountType.PERCENTAGE,
        value=15.0,
    )
    discount_service.add_discount(discount1)
    # Act
    discount_service.add_discount(discount2)
    # Assert
    retrieved = discount_service.get_discount("SAVE5")
    assert retrieved == discount2


def test_remove_discount_success(discount_service):
    # Arrange
    discount = Discount(
        code="REMOVE",
        discount_type=DiscountType.FIXED_AMOUNT,
        value=2.0,
    )
    discount_service.add_discount(discount)
    # Act
    discount_service.remove_discount("REMOVE")
    # Assert
    with pytest.raises(InvalidDiscountError):
        discount_service.get_discount("REMOVE")


def test_remove_discount_invalid_code_raises(discount_service):
    # Arrange/Act/Assert
    with pytest.raises(InvalidDiscountError) as exc:
        discount_service.remove_discount("NOTFOUND")
    assert "Unknown discount code" in str(exc.value)


def test_list_discounts(discount_service):
    # Arrange
    d1 = Discount(
        code="A",
        discount_type=DiscountType.FIXED_AMOUNT,
        value=1.0,
    )
    d2 = Discount(
        code="B",
        discount_type=DiscountType.PERCENTAGE,
        value=5.0,
    )
    discount_service.add_discount(d1)
    discount_service.add_discount(d2)
    # Act
    discounts = discount_service.list_discounts()
    # Assert
    assert set(discounts) == {d1, d2}


def test_clear_removes_all_discounts(discount_service):
    # Arrange
    d = Discount(
        code="C",
        discount_type=DiscountType.FIXED_AMOUNT,
        value=3.0,
    )
    discount_service.add_discount(d)
    # Act
    discount_service.clear()
    # Assert
    assert discount_service.list_discounts() == []


def test_percentage_discount_basic(discount_service):
    # Arrange
    discount = Discount(
        code="PERC20",
        discount_type=DiscountType.PERCENTAGE,
        value=20.0,
    )
    discount_service.add_discount(discount)
    # Act
    amount = discount_service.calculate_discount("PERC20", 100.0)
    # Assert
    assert amount == 20.0


def test_percentage_discount_with_max_cap(discount_service):
    # Arrange
    discount = Discount(
        code="PERC10CAP15",
        discount_type=DiscountType.PERCENTAGE,
        value=10.0,
        max_discount_amount=15.0,
    )
    discount_service.add_discount(discount)
    # Act
    amount = discount_service.calculate_discount("PERC10CAP15", 200.0)
    # Assert
    assert amount == 15.0  # 10% of 200 is 20, but cap is 15


def test_percentage_discount_with_min_order(discount_service):
    # Arrange
    discount = Discount(
        code="MIN100",
        discount_type=DiscountType.PERCENTAGE,
        value=10.0,
        min_order_amount=100.0,
    )
    discount_service.add_discount(discount)
    # Act/Assert
    with pytest.raises(InvalidDiscountError) as exc:
        discount_service.calculate_discount("MIN100", 99.99)
    assert "does not meet minimum" in str(exc.value)
    # Happy path
    amount = discount_service.calculate_discount("MIN100", 100.0)
    assert amount == 10.0


def test_fixed_amount_discount_basic(discount_service):
    # Arrange
    discount = Discount(
        code="FIXED5",
        discount_type=DiscountType.FIXED_AMOUNT,
        value=5.0,
    )
    discount_service.add_discount(discount)
    # Act
    amount = discount_service.calculate_discount("FIXED5", 20.0)
    # Assert
    assert amount == 5.0


def test_fixed_amount_discount_cannot_exceed_order_total(discount_service):
    # Arrange
    discount = Discount(
        code="FIXED50",
        discount_type=DiscountType.FIXED_AMOUNT,
        value=50.0,
    )
    discount_service.add_discount(discount)
    # Act
    amount = discount_service.calculate_discount("FIXED50", 30.0)
    # Assert
    assert amount == 30.0  # Cannot discount more than order total


def test_buy_x_get_y_free_returns_zero(discount_service):
    # Arrange
    discount = Discount(
        code="B1G1",
        discount_type=DiscountType.BUY_X_GET_Y_FREE,
        value=1.0,
    )
    discount_service.add_discount(discount)
    # Act
    amount = discount_service.calculate_discount("B1G1", 100.0)
    # Assert
    assert amount == 0.0  # Handled at item level, always returns 0


def test_calculate_discount_invalid_code_raises(discount_service):
    # Arrange/Act/Assert
    with pytest.raises(InvalidDiscountError) as exc:
        discount_service.calculate_discount("NOPE", 100.0)
    assert "Unknown discount code" in str(exc.value)


def test_discount_negative_value_raises():
    # Arrange/Act/Assert
    with pytest.raises(InvalidDiscountError) as exc:
        Discount(
            code="NEG",
            discount_type=DiscountType.FIXED_AMOUNT,
            value=-5.0,
        )
    assert "cannot be negative" in str(exc.value)


def test_percentage_discount_rounding(discount_service):
    # Arrange
    discount = Discount(
        code="ROUND",
        discount_type=DiscountType.PERCENTAGE,
        value=12.5,
    )
    discount_service.add_discount(discount)
    # Act
    amount = discount_service.calculate_discount("ROUND", 99.99)
    # Assert
    assert amount == round(99.99 * 0.125, 2)


def test_min_order_amount_zero_allows_any_order(discount_service):
    # Arrange
    discount = Discount(
        code="ZERO_MIN",
        discount_type=DiscountType.PERCENTAGE,
        value=5.0,
        min_order_amount=0.0,
    )
    discount_service.add_discount(discount)
    # Act
    amount = discount_service.calculate_discount("ZERO_MIN", 1.0)
    # Assert
    assert amount == 0.05


def test_multiple_discounts_independent(discount_service):
    # Arrange
    d1 = Discount(
        code="D1",
        discount_type=DiscountType.FIXED_AMOUNT,
        value=10.0,
    )
    d2 = Discount(
        code="D2",
        discount_type=DiscountType.PERCENTAGE,
        value=50.0,
    )
    discount_service.add_discount(d1)
    discount_service.add_discount(d2)
    # Act
    amt1 = discount_service.calculate_discount("D1", 100.0)
    amt2 = discount_service.calculate_discount("D2", 100.0)
    # Assert
    assert amt1 == 10.0
    assert amt2 == 50.0
    # Remove one and ensure the other remains
    discount_service.remove_discount("D1")
    assert discount_service.get_discount("D2") == d2
    with pytest.raises(InvalidDiscountError):
        discount_service.get_discount("D1")
