"""Produtos: como a tela soma os itens dos pedidos do período.

Cenários:
- MCBDD-3: soma o mesmo produto de pedidos diferentes;
- MCBDD-4: inclui os pedidos do primeiro e do último dia do período;
- MCBDD-5: soma os itens de "Outro Espec." aos produtos do pedido;
- MCBDD-6: soma o mesmo produto escrito com maiúsculas diferentes (falha hoje, KTK-211);
- MCBDD-21: nomes escritos de forma diferente ficam em linhas separadas.
"""

from datetime import date

import pytest

from tests.support.screens.products import ProductsScreen


class TestProductsSum:
    @pytest.mark.scenario("MCBDD-3")
    def test_sums_same_product_across_orders(self, products: ProductsScreen):
        # Given
        products.set_period(date(2026, 12, 7), date(2026, 12, 13))

        # When
        products.query()

        # Then
        assert products.quantities == {"Bombom": 30, "Pirulito": 25, "Trufa": 25}
        assert products.grand_total == 80

    @pytest.mark.scenario("MCBDD-4")
    def test_includes_first_and_last_day_of_period(self, products: ProductsScreen):
        # Given
        products.set_period(date(2026, 12, 8), date(2026, 12, 15))

        # When
        products.query()

        # Then
        assert products.orders_count == "3"
        assert products.items_count == "62"
        assert products.unique_count == "4"
        assert products.quantities == {"Bombom": 30, "Pão de Mel": 12, "Pirulito": 5, "Trufa": 15}

    @pytest.mark.scenario("MCBDD-5")
    def test_sums_other_specified_items_into_order_products(self, products: ProductsScreen):
        # Given
        products.set_period(date(2026, 12, 21), date(2026, 12, 21))

        # When
        products.query()

        # Then
        assert products.quantities == {"Pirulito": 23, "Trufa": 15}

    @pytest.mark.scenario("MCBDD-6")
    def test_sums_same_product_with_different_case(self, products: ProductsScreen):
        # Given
        products.set_period(date(2026, 12, 28), date(2026, 12, 29))

        # When
        products.query()

        # Then
        assert products.quantities == {"Brownie": 8}

    @pytest.mark.scenario("MCBDD-21")
    def test_keeps_differently_spelled_names_in_separate_rows(self, products: ProductsScreen):
        # Given
        products.set_period(date(2027, 1, 4), date(2027, 1, 5))

        # When
        products.query()

        # Then
        assert products.quantities == {"Pirulito": 20, "Pirulitos": 5}
        assert products.unique_count == "2"
