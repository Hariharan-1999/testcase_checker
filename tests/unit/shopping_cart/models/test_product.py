import pytest
from shopping_cart.models.product import Product

class TestProductModel:
    def test_happy_path_minimal_fields(self):
        # Arrange
        product_id = "SKU123"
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
        product_id = "SKU456"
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
        product_id = "SKU789"
        name = "Freebie"
        price = 0.0

        # Act
        product = Product(product_id=product_id, name=name, price=price)

        # Assert
        assert product.price == 0.0

    def test_negative_price_raises_value_error(self):
        # Arrange
        product_id = "SKU000"
        name = "Faulty"
        price = -1.0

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
        product_id = "SKU111"
        name = ""
        price = 10.0

        # Act & Assert
        with pytest.raises(ValueError) as excinfo:
            Product(product_id=product_id, name=name, price=price)
        assert "Product name cannot be empty" in str(excinfo.value)

    def test_none_description_is_allowed(self):
        # Arrange
        product_id = "SKU222"
        name = "NoDesc"
        price = 5.0
        description = None

        # Act
        product = Product(product_id=product_id, name=name, price=price, description=description)

        # Assert
        assert product.description is None

    def test_empty_description_is_allowed(self):
        # Arrange
        product_id = "SKU333"
        name = "EmptyDesc"
        price = 15.0
        description = ""

        # Act
        product = Product(product_id=product_id, name=name, price=price, description=description)

        # Assert
        assert product.description == ""

    def test_default_category_is_general(self):
        # Arrange
        product_id = "SKU444"
        name = "DefaultCat"
        price = 25.0

        # Act
        product = Product(product_id=product_id, name=name, price=price)

        # Assert
        assert product.category == "general"

    def test_custom_category(self):
        # Arrange
        product_id = "SKU555"
        name = "CustomCat"
        price = 30.0
        category = "books"

        # Act
        product = Product(product_id=product_id, name=name, price=price, category=category)

        # Assert
        assert product.category == category

    def test_whitespace_product_id(self):
        # Arrange
        product_id = "   "
        name = "WhitespaceID"
        price = 12.0

        # Act
        product = Product(product_id=product_id, name=name, price=price)

        # Assert
        assert product.product_id == "   "

    def test_whitespace_name(self):
        # Arrange
        product_id = "SKU666"
        name = "   "
        price = 12.0

        # Act
        product = Product(product_id=product_id, name=name, price=price)

        # Assert
        assert product.name == "   "

    def test_large_price(self):
        # Arrange
        product_id = "SKU777"
        name = "Expensive"
        price = 1e9

        # Act
        product = Product(product_id=product_id, name=name, price=price)

        # Assert
        assert product.price == 1e9

    def test_repr_and_eq(self):
        # Arrange
        product1 = Product(product_id="SKU888", name="Equal", price=100.0)
        product2 = Product(product_id="SKU888", name="Equal", price=100.0)
        product3 = Product(product_id="SKU889", name="NotEqual", price=100.0)

        # Act & Assert
        assert product1 == product2
        assert product1 != product3
        assert "SKU888" in repr(product1)
        assert "Equal" in repr(product1)
        assert "100.0" in repr(product1)
