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


def test_get_discount_unknown_code_raises(discount_service):
    # Act & Assert
    with pytest.raises(InvalidDiscountError) as exc:
        discount_service.get_discount("UNKNOWN")
    assert "Unknown discount code" in str(exc.value)


def test_add_discount_overwrites_existing(discount_service):
    # Arrange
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
    # Act
    retrieved = discount_service.get_discount("DUPLICATE")
    # Assert
    assert retrieved == d2


def test_calculate_percentage_discount_within_cap(discount_service):
    # Arrange
    discount = Discount(
        code="PERC20",
        discount_type=DiscountType.PERCENTAGE,
        value=20.0,
        min_order_amount=0.0,
        max_discount_amount=15.0,
    )
    discount_service.add_discount(discount)
    # Act
    amount = discount_service.calculate_discount("PERC20", 50.0)
    # Assert
    assert amount == 10.0  # 20% of 50 is 10, below cap


def test_calculate_percentage_discount_exceeds_cap(discount_service):
    # Arrange
    discount = Discount(
        code="PERC20CAP",
        discount_type=DiscountType.PERCENTAGE,
        value=20.0,
        min_order_amount=0.0,
        max_discount_amount=8.0,
    )
    discount_service.add_discount(discount)
    # Act
    amount = discount_service.calculate_discount("PERC20CAP", 100.0)
    # Assert
    assert amount == 8.0  # 20% of 100 is 20, but cap is 8


def test_calculate_percentage_discount_no_cap(discount_service):
    # Arrange
    discount = Discount(
        code="PERC15",
        discount_type=DiscountType.PERCENTAGE,
        value=15.0,
        min_order_amount=0.0,
        max_discount_amount=None,
    )
    discount_service.add_discount(discount)
    # Act
    amount = discount_service.calculate_discount("PERC15", 200.0)
    # Assert
    assert amount == 30.0  # 15% of 200


def test_calculate_fixed_amount_discount_less_than_total(discount_service):
    # Arrange
    discount = Discount(
        code="FIXED5",
        discount_type=DiscountType.FIXED_AMOUNT,
        value=5.0,
        min_order_amount=0.0,
    )
    discount_service.add_discount(discount)
    # Act
    amount = discount_service.calculate_discount("FIXED5", 20.0)
    # Assert
    assert amount == 5.0


def test_calculate_fixed_amount_discount_more_than_total(discount_service):
    # Arrange
    discount = Discount(
        code="FIXED50",
        discount_type=DiscountType.FIXED_AMOUNT,
        value=50.0,
        min_order_amount=0.0,
    )
    discount_service.add_discount(discount)
    # Act
    amount = discount_service.calculate_discount("FIXED50", 30.0)
    # Assert
    assert amount == 30.0  # Can't exceed order total


def test_calculate_discount_min_order_not_met(discount_service):
    # Arrange
    discount = Discount(
        code="MIN100",
        discount_type=DiscountType.PERCENTAGE,
        value=10.0,
        min_order_amount=100.0,
    )
    discount_service.add_discount(discount)
    # Act & Assert
    with pytest.raises(InvalidDiscountError) as exc:
        discount_service.calculate_discount("MIN100", 99.99)
    assert "does not meet minimum" in str(exc.value)


def test_calculate_discount_buy_x_get_y_free_returns_zero(discount_service):
    # Arrange
    discount = Discount(
        code="B1G1",
        discount_type=DiscountType.BUY_X_GET_Y_FREE,
        value=0.0,
    )
    discount_service.add_discount(discount)
    # Act
    amount = discount_service.calculate_discount("B1G1", 100.0)
    # Assert
    assert amount == 0.0


def test_remove_discount_success(discount_service):
    # Arrange
    discount = Discount(
        code="REMOVE",
        discount_type=DiscountType.FIXED_AMOUNT,
        value=5.0,
    )
    discount_service.add_discount(discount)
    # Act
    discount_service.remove_discount("REMOVE")
    # Assert
    with pytest.raises(InvalidDiscountError):
        discount_service.get_discount("REMOVE")


def test_remove_discount_unknown_code_raises(discount_service):
    # Act & Assert
    with pytest.raises(InvalidDiscountError) as exc:
        discount_service.remove_discount("NOTFOUND")
    assert "Unknown discount code" in str(exc.value)


def test_list_discounts_returns_all(discount_service):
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
    assert set(d.code for d in discounts) == {"A", "B"}


def test_clear_removes_all_discounts(discount_service):
    # Arrange
    d1 = Discount(
        code="A",
        discount_type=DiscountType.FIXED_AMOUNT,
        value=1.0,
    )
    discount_service.add_discount(d1)
    # Act
    discount_service.clear()
    # Assert
    assert discount_service.list_discounts() == []


def test_discount_negative_value_raises():
    # Act & Assert
    with pytest.raises(InvalidDiscountError) as exc:
        Discount(
            code="NEG",
            discount_type=DiscountType.FIXED_AMOUNT,
            value=-5.0,
        )
    assert "cannot be negative" in str(exc.value)


def test_discount_zero_value_allowed():
    # Act
    d = Discount(
        code="ZERO",
        discount_type=DiscountType.FIXED_AMOUNT,
        value=0.0,
    )
    # Assert
    assert d.value == 0.0
    assert d.code == "ZERO"
