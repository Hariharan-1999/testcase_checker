import pytest
from shopping_cart.models.product import Product

class TestProductModel:
    def test_happy_path_minimal_fields(self):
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

    def test_happy_path_all_fields(self):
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
            description=description,
        )

        # Assert
        assert product.product_id == product_id
        assert product.name == name
        assert product.price == price
        assert product.category == category
        assert product.description == description

    def test_price_zero_boundary(self):
        # Arrange
        product_id = "P789"
        name = "Freebie"
        price = 0.0

        # Act
        product = Product(product_id=product_id, name=name, price=price)

        # Assert
        assert product.price == 0.0

    def test_negative_price_raises_value_error(self):
        # Arrange
        product_id = "P321"
        name = "Faulty"
        price = -5.0

        # Act & Assert
        with pytest.raises(ValueError) as excinfo:
            Product(product_id=product_id, name=name, price=price)
        assert "Price cannot be negative" in str(excinfo.value)

    def test_empty_product_id_raises_value_error(self):
        # Arrange
        product_id = ""
        name = "Nameless"
        price = 10.0

        # Act & Assert
        with pytest.raises(ValueError) as excinfo:
            Product(product_id=product_id, name=name, price=price)
        assert "Product ID cannot be empty" in str(excinfo.value)

    def test_empty_name_raises_value_error(self):
        # Arrange
        product_id = "P654"
        name = ""
        price = 10.0

        # Act & Assert
        with pytest.raises(ValueError) as excinfo:
            Product(product_id=product_id, name=name, price=price)
        assert "Product name cannot be empty" in str(excinfo.value)

    def test_none_description_is_allowed(self):
        # Arrange
        product_id = "P777"
        name = "Mystery"
        price = 15.0
        description = None

        # Act
        product = Product(product_id=product_id, name=name, price=price, description=description)

        # Assert
        assert product.description is None

    def test_empty_description_is_allowed(self):
        # Arrange
        product_id = "P888"
        name = "BlankDesc"
        price = 12.0
        description = ""

        # Act
        product = Product(product_id=product_id, name=name, price=price, description=description)

        # Assert
        assert product.description == ""

    def test_custom_category(self):
        # Arrange
        product_id = "P999"
        name = "Special"
        price = 22.0
        category = "toys"

        # Act
        product = Product(product_id=product_id, name=name, price=price, category=category)

        # Assert
        assert product.category == "toys"

    def test_whitespace_product_id(self):
        # Arrange
        product_id = "   "
        name = "WhitespaceID"
        price = 5.0

        # Act
        product = Product(product_id=product_id, name=name, price=price)

        # Assert
        assert product.product_id == "   "

    def test_whitespace_name(self):
        # Arrange
        product_id = "P101"
        name = "   "
        price = 5.0

        # Act
        product = Product(product_id=product_id, name=name, price=price)

        # Assert
        assert product.name == "   "
