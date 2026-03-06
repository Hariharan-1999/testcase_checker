import pytest
from shopping_cart.models.product import Product

def test_product_happy_path_minimal_fields():
    # Arrange
    product_id = "P123"
    name = "Widget"
    price = 19.99

    # Act
    product = Product(product_id=product_id, name=name, price=price)

    # Assert
    assert product.product_id == product_id
    assert product.name == name
    assert product.price == price
    assert product.category == "general"
    assert product.description is None

def test_product_happy_path_all_fields():
    # Arrange
    product_id = "P456"
    name = "Gadget"
    price = 49.99
    category = "electronics"
    description = "A useful gadget."

    # Act
    product = Product(
        product_id=product_id,
        name=name,
        price=price,
        category=category,
        description=description
    )

    # Assert
    assert product.product_id == product_id
    assert product.name == name
    assert product.price == price
    assert product.category == category
    assert product.description == description

def test_product_zero_price_boundary():
    # Arrange
    product_id = "P789"
    name = "Freebie"
    price = 0.0

    # Act
    product = Product(product_id=product_id, name=name, price=price)

    # Assert
    assert product.price == 0.0

def test_product_negative_price_raises_value_error():
    # Arrange
    product_id = "P000"
    name = "Faulty"
    price = -1.0

    # Act & Assert
    with pytest.raises(ValueError) as excinfo:
        Product(product_id=product_id, name=name, price=price)
    assert "Price cannot be negative" in str(excinfo.value)

def test_product_empty_product_id_raises_value_error():
    # Arrange
    product_id = ""
    name = "Nameless"
    price = 10.0

    # Act & Assert
    with pytest.raises(ValueError) as excinfo:
        Product(product_id=product_id, name=name, price=price)
    assert "Product ID cannot be empty" in str(excinfo.value)

def test_product_empty_name_raises_value_error():
    # Arrange
    product_id = "P111"
    name = ""
    price = 10.0

    # Act & Assert
    with pytest.raises(ValueError) as excinfo:
        Product(product_id=product_id, name=name, price=price)
    assert "Product name cannot be empty" in str(excinfo.value)

def test_product_none_description():
    # Arrange
    product_id = "P222"
    name = "NoDesc"
    price = 5.0

    # Act
    product = Product(product_id=product_id, name=name, price=price, description=None)

    # Assert
    assert product.description is None

def test_product_default_category():
    # Arrange
    product_id = "P333"
    name = "DefaultCat"
    price = 15.0

    # Act
    product = Product(product_id=product_id, name=name, price=price)

    # Assert
    assert product.category == "general"

def test_product_custom_category():
    # Arrange
    product_id = "P444"
    name = "CustomCat"
    price = 25.0
    category = "toys"

    # Act
    product = Product(product_id=product_id, name=name, price=price, category=category)

    # Assert
    assert product.category == category

def test_product_repr_and_eq():
    # Arrange
    product1 = Product(product_id="P555", name="EqTest", price=10.0)
    product2 = Product(product_id="P555", name="EqTest", price=10.0)
    product3 = Product(product_id="P556", name="EqTest", price=10.0)

    # Act & Assert
    assert product1 == product2
    assert product1 != product3
    assert "Product" in repr(product1)
    assert "P555" in repr(product1)
    assert "EqTest" in repr(product1)
