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
    # Add a variety of discounts for testing
    service.add_discount(Discount(
        code="PERC10",
        discount_type=DiscountType.PERCENTAGE,
        value=10.0,
        min_order_amount=50.0,
        max_discount_amount=20.0
    ))
    service.add_discount(Discount(
        code="FIXED5",
        discount_type=DiscountType.FIXED_AMOUNT,
        value=5.0,
        min_order_amount=0.0
    ))
    service.add_discount(Discount(
        code="BUY1GET1",
        discount_type=DiscountType.BUY_X_GET_Y_FREE,
        value=0.0,
        min_order_amount=0.0
    ))
    return service

def test_signup_discount_percentage_happy_path(discount_service):
    # Arrange
    order_total = 200.0
    # Act
    discount = discount_service.calculate_discount("PERC10", order_total)
    # Assert
    # 10% of 200 = 20, capped at max_discount_amount=20
    assert discount == 20.0

def test_signup_discount_percentage_below_min_order(discount_service):
    # Arrange
    order_total = 40.0  # min_order_amount for PERC10 is 50.0
    # Act & Assert
    with pytest.raises(InvalidDiscountError) as exc:
        discount_service.calculate_discount("PERC10", order_total)
    assert "does not meet minimum" in str(exc.value)

def test_signup_discount_percentage_cap(discount_service):
    # Arrange
    order_total = 300.0  # 10% of 300 = 30, but cap is 20
    # Act
    discount = discount_service.calculate_discount("PERC10", order_total)
    # Assert
    assert discount == 20.0

def test_signup_discount_fixed_amount_happy_path(discount_service):
    # Arrange
    order_total = 100.0
    # Act
    discount = discount_service.calculate_discount("FIXED5", order_total)
    # Assert
    assert discount == 5.0

def test_signup_discount_fixed_amount_exceeds_order(discount_service):
    # Arrange
    order_total = 3.0
    # Act
    discount = discount_service.calculate_discount("FIXED5", order_total)
    # Assert
    # Discount cannot exceed order total
    assert discount == 3.0

def test_signup_discount_buy_x_get_y_free_returns_zero(discount_service):
    # Arrange
    order_total = 100.0
    # Act
    discount = discount_service.calculate_discount("BUY1GET1", order_total)
    # Assert
    # BUY_X_GET_Y_FREE is handled at item level, so should return 0.0
    assert discount == 0.0

def test_signup_discount_unknown_code(discount_service):
    # Arrange
    order_total = 100.0
    # Act & Assert
    with pytest.raises(InvalidDiscountError) as exc:
        discount_service.calculate_discount("UNKNOWN", order_total)
    assert "Unknown discount code" in str(exc.value)

def test_signup_discount_negative_value_rejected():
    # Arrange, Act & Assert
    with pytest.raises(InvalidDiscountError) as exc:
        Discount(
            code="NEGATIVE",
            discount_type=DiscountType.FIXED_AMOUNT,
            value=-5.0
        )
    assert "cannot be negative" in str(exc.value)

def test_signup_discount_remove_and_list(discount_service):
    # Arrange
    discount_service.remove_discount("FIXED5")
    # Act
    discounts = discount_service.list_discounts()
    codes = [d.code for d in discounts]
    # Assert
    assert "FIXED5" not in codes
    assert "PERC10" in codes
    assert "BUY1GET1" in codes

def test_signup_discount_remove_unknown(discount_service):
    # Arrange, Act & Assert
    with pytest.raises(InvalidDiscountError) as exc:
        discount_service.remove_discount("DOESNOTEXIST")
    assert "Unknown discount code" in str(exc.value)

def test_signup_discount_clear(discount_service):
    # Arrange
    discount_service.clear()
    # Act
    discounts = discount_service.list_discounts()
    # Assert
    assert discounts == []

def test_signup_discount_zero_order_total(discount_service):
    # Arrange
    order_total = 0.0
    # Act
    discount = discount_service.calculate_discount("FIXED5", order_total)
    # Assert
    assert discount == 0.0

def test_signup_discount_percentage_zero_value(discount_service):
    # Arrange
    zero_discount = Discount(
        code="PERC0",
        discount_type=DiscountType.PERCENTAGE,
        value=0.0,
        min_order_amount=0.0
    )
    discount_service.add_discount(zero_discount)
    order_total = 100.0
    # Act
    discount = discount_service.calculate_discount("PERC0", order_total)
    # Assert
    assert discount == 0.0

def test_signup_discount_percentage_boundary_min_order(discount_service):
    # Arrange
    order_total = 50.0  # Exactly at min_order_amount for PERC10
    # Act
    discount = discount_service.calculate_discount("PERC10", order_total)
    # Assert
    # 10% of 50 = 5.0, below cap
    assert discount == 5.0
