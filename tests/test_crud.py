import pytest
from app.crud import calculate_nutrition
from app.models import Product

def make_product(calories, proteins, fats, carbs):
    p = Product()
    p.calories = calories
    p.proteins = proteins
    p.fats = fats
    p.carbohydrates = carbs
    return p

class TestCalculateNutrition:
    @pytest.mark.asyncio
    @pytest.mark.parametrize(
        "products_map, composition, expected",
        [
            # ----- Эквивалентное разбиение -----
            # Класс 1: один продукт, ненулевые БЖУ
            (
                {1: (100, 10, 5, 20)},
                [{"product_id": 1, "quantity": 100}],
                (100.0, 10.0, 5.0, 20.0)
            ),
            # Класс 2: один продукт, другое количество
            (
                {1: (200, 15, 10, 30)},
                [{"product_id": 1, "quantity": 50}],
                (100.0, 7.5, 5.0, 15.0)
            ),
            # Класс 3: два продукта с разными БЖУ
            (
                {1: (100, 10, 5, 20), 2: (50, 3, 2, 10)},
                [{"product_id": 1, "quantity": 100}, {"product_id": 2, "quantity": 200}],
                (200.0, 16.0, 9.0, 40.0)
            ),
            # Класс 4: продукт с нулевыми БЖУ
            (
                {1: (0, 0, 0, 0)},
                [{"product_id": 1, "quantity": 300}],
                (0.0, 0.0, 0.0, 0.0)
            ),
            # Класс 5: смесь, один продукт с нулевыми БЖУ
            (
                {1: (77, 2, 0.4, 16.3), 2: (0, 0, 0, 0)},
                [{"product_id": 1, "quantity": 150}, {"product_id": 2, "quantity": 100}],
                (115.5, 3.0, 0.6, 24.45)
            ),
            # ----- Анализ граничных значений -----
            # Граница: quantity = 0
            (
                {1: (100, 10, 5, 20)},
                [{"product_id": 1, "quantity": 0}],
                (0.0, 0.0, 0.0, 0.0)
            ),
            # Граница: quantity очень маленькое (0.001) — округление до 2 знаков даёт нули
            (
                {1: (100, 10, 5, 20)},
                [{"product_id": 1, "quantity": 0.001}],
                (0.0, 0.0, 0.0, 0.0)
            ),
            # Граница: quantity очень большое (1e6)
            (
                {1: (100, 10, 5, 20)},
                [{"product_id": 1, "quantity": 1e6}],
                (1000000.0, 100000.0, 50000.0, 200000.0)
            ),
            # Граница: сумма БЖУ ровно 100 (белки=100, жиры=0, углеводы=0)
            (
                {1: (400, 100, 0, 0)},
                [{"product_id": 1, "quantity": 200}],
                (800.0, 200.0, 0.0, 0.0)
            ),
            # Граница: калорийность 0, БЖУ 0, quantity 0
            (
                {1: (0, 0, 0, 0)},
                [{"product_id": 1, "quantity": 0}],
                (0.0, 0.0, 0.0, 0.0)
            ),
        ]
    )
    async def test_calculate_nutrition_valid(
        self, products_map, composition, expected, mock_get_product, mock_db
    ):
        async def get_product_side_effect(db, product_id):
            if product_id in products_map:
                p = make_product(*products_map[product_id])
                p.id = product_id
                return p
            return None

        mock_get_product.side_effect = get_product_side_effect
        result = await calculate_nutrition(mock_db, composition)
        assert result == expected

    @pytest.mark.asyncio
    async def test_product_not_found_raises_error(self, mock_get_product, mock_db):
        mock_get_product.return_value = None
        with pytest.raises(ValueError, match="не найден"):
            await calculate_nutrition(mock_db, [{"product_id": 999, "quantity": 100}])

    @pytest.mark.asyncio
    async def test_rounding_to_two_decimals(self, mock_get_product, mock_db):
        products_map = {
            1: (0.123456, 0.654321, 0.111111, 0.999999)
        }
        async def side_effect(db, pid):
            p = make_product(*products_map[pid])
            p.id = pid
            return p
        mock_get_product.side_effect = side_effect

        result = await calculate_nutrition(mock_db, [{"product_id": 1, "quantity": 100}])
        expected = (
            round(0.123456, 2),
            round(0.654321, 2),
            round(0.111111, 2),
            round(0.999999, 2)
        )
        assert result == expected