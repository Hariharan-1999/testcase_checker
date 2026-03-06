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
        value=10,
        min_order_amount=0,
        max_discount_amount=20,
    )
    # Act
    discount_service.add_discount(discount)
    retrieved = discount_service.get_discount("WELCOME10")
    # Assert
    assert retrieved == discount

def test_get_discount_invalid_code_raises(discount_service):
    # Act & Assert
    with pytest.raises(InvalidDiscountError) as excinfo:
        discount_service.get_discount("INVALID")
    assert "Unknown discount code" in str(excinfo.value)

def test_add_discount_overwrites_existing(discount_service):
    # Arrange
    d1 = Discount(
        code="DUPLICATE",
        discount_type=DiscountType.FIXED_AMOUNT,
        value=5,
    )
    d2 = Discount(
        code="DUPLICATE",
        discount_type=DiscountType.PERCENTAGE,
        value=15,
    )
    discount_service.add_discount(d1)
    discount_service.add_discount(d2)
    # Act
    retrieved = discount_service.get_discount("DUPLICATE")
    # Assert
    assert retrieved == d2

def test_percentage_discount_basic(discount_service):
    # Arrange
    discount = Discount(
        code="PERC20",
        discount_type=DiscountType.PERCENTAGE,
        value=20,
    )
    discount_service.add_discount(discount)
    # Act
    amount = discount_service.calculate_discount("PERC20", 100)
    # Assert
    assert amount == 20.0

def test_percentage_discount_with_max_cap(discount_service):
    # Arrange
    discount = Discount(
        code="PERC10CAP15",
        discount_type=DiscountType.PERCENTAGE,
        value=10,
        max_discount_amount=15,
    )
    discount_service.add_discount(discount)
    # Act
    amount = discount_service.calculate_discount("PERC10CAP15", 200)
    # 10% of 200 = 20, but cap is 15
    # Assert
    assert amount == 15.0

def test_percentage_discount_below_min_order(discount_service):
    # Arrange
    discount = Discount(
        code="MIN50",
        discount_type=DiscountType.PERCENTAGE,
        value=10,
        min_order_amount=50,
    )
    discount_service.add_discount(discount)
    # Act & Assert
    with pytest.raises(InvalidDiscountError) as excinfo:
        discount_service.calculate_discount("MIN50", 40)
    assert "does not meet minimum" in str(excinfo.value)

def test_fixed_amount_discount_basic(discount_service):
    # Arrange
    discount = Discount(
        code="FIXED5",
        discount_type=DiscountType.FIXED_AMOUNT,
        value=5,
    )
    discount_service.add_discount(discount)
    # Act
    amount = discount_service.calculate_discount("FIXED5", 20)
    # Assert
    assert amount == 5.0

def test_fixed_amount_discount_cannot_exceed_order_total(discount_service):
    # Arrange
    discount = Discount(
        code="FIXED50",
        discount_type=DiscountType.FIXED_AMOUNT,
        value=50,
    )
    discount_service.add_discount(discount)
    # Act
    amount = discount_service.calculate_discount("FIXED50", 30)
    # Assert
    assert amount == 30.0

def test_buy_x_get_y_free_returns_zero(discount_service):
    # Arrange
    discount = Discount(
        code="B1G1",
        discount_type=DiscountType.BUY_X_GET_Y_FREE,
        value=1,
    )
    discount_service.add_discount(discount)
    # Act
    amount = discount_service.calculate_discount("B1G1", 100)
    # Assert
    assert amount == 0.0

def test_remove_discount_success(discount_service):
    # Arrange
    discount = Discount(
        code="REMOVE",
        discount_type=DiscountType.FIXED_AMOUNT,
        value=5,
    )
    discount_service.add_discount(discount)
    # Act
    discount_service.remove_discount("REMOVE")
    # Assert
    with pytest.raises(InvalidDiscountError):
        discount_service.get_discount("REMOVE")

def test_remove_discount_invalid_code_raises(discount_service):
    # Act & Assert
    with pytest.raises(InvalidDiscountError) as excinfo:
        discount_service.remove_discount("NOTFOUND")
    assert "Unknown discount code" in str(excinfo.value)

def test_list_discounts_returns_all(discount_service):
    # Arrange
    d1 = Discount(
        code="A",
        discount_type=DiscountType.PERCENTAGE,
        value=5,
    )
    d2 = Discount(
        code="B",
        discount_type=DiscountType.FIXED_AMOUNT,
        value=10,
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
        discount_type=DiscountType.PERCENTAGE,
        value=5,
    )
    discount_service.add_discount(d1)
    # Act
    discount_service.clear()
    # Assert
    assert discount_service.list_discounts() == []

def test_discount_negative_value_raises():
    # Act & Assert
    with pytest.raises(InvalidDiscountError) as excinfo:
        Discount(
            code="NEG",
            discount_type=DiscountType.FIXED_AMOUNT,
            value=-5,
        )
    assert "cannot be negative" in str(excinfo.value)

def test_calculate_discount_invalid_code_raises(discount_service):
    # Act & Assert
    with pytest.raises(InvalidDiscountError) as excinfo:
        discount_service.calculate_discount("NOPE", 100)
    assert "Unknown discount code" in str(excinfo.value)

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
    # 99.99 * 12.5% = 12.49875 -> rounded to 12.50
    # Assert
    assert amount == 12.5

def test_min_order_amount_boundary(discount_service):
    # Arrange
    discount = Discount(
        code="MIN100",
        discount_type=DiscountType.PERCENTAGE,
        value=10,
        min_order_amount=100,
    )
    discount_service.add_discount(discount)
    # Act
    amount = discount_service.calculate_discount("MIN100", 100)
    # Assert
    assert amount == 10.0

def test_max_discount_amount_boundary(discount_service):
    # Arrange
    discount = Discount(
        code="CAP10",
        discount_type=DiscountType.PERCENTAGE,
        value=50,
        max_discount_amount=10,
    )
    discount_service.add_discount(discount)
    # Act
    amount = discount_service.calculate_discount("CAP10", 100)
    # 50% of 100 = 50, but cap is 10
    # Assert
    assert amount == 10.0

def test_zero_order_total(discount_service):
    # Arrange
    discount = Discount(
        code="ZERO",
        discount_type=DiscountType.PERCENTAGE,
        value=10,
    )
    discount_service.add_discount(discount)
    # Act
    amount = discount_service.calculate_discount("ZERO", 0)
    # Assert
    assert amount == 0.0

def test_zero_value_discount(discount_service):
    # Arrange
    discount = Discount(
        code="ZEROVAL",
        discount_type=DiscountType.FIXED_AMOUNT,
        value=0,
    )
    discount_service.add_discount(discount)
    # Act
    amount = discount_service.calculate_discount("ZEROVAL", 100)
    # Assert
    assert amount == 0.0
