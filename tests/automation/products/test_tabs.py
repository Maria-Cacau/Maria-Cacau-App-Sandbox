"""Produtos: as abas do resultado.

Cenários:
- MCBDD-11: Por Dia agrupa os produtos por data de entrega;
- MCBDD-12: Por Pedido mostra cada pedido com seus produtos.
"""

from datetime import date

import pytest

from maria_cacau.core.ids import ProductsTab
from tests.support.screens.products import ProductsScreen


class TestProductsTabs:
    @pytest.mark.scenario("MCBDD-11")
    def test_by_day_groups_products_by_delivery_date(self, products: ProductsScreen):
        # Given
        products.set_period(date(2026, 12, 7), date(2026, 12, 13))
        products.query()

        # When
        products.open_tab(ProductsTab.DAY)

        # Then
        assert [(g.date, g.orders, g.items) for g in products.day_groups] == [
            ("07/12/2026", 1, 30),
            ("08/12/2026", 2, 50),
        ]

    @pytest.mark.scenario("MCBDD-12")
    def test_by_order_shows_each_order_with_its_products(self, products: ProductsScreen):
        # Given
        products.set_period(date(2026, 12, 7), date(2026, 12, 13))
        products.query()

        # When
        products.open_tab(ProductsTab.ORDER)

        # Then
        assert [(g.number, g.delivery, g.phone, g.quantities) for g in products.order_groups] == [
            ("90001,0", "Retirada", "11 90000-0001", {"Pirulito": 20, "Trufa": 10}),
            ("90002,0", "Motoboy", "11 90000-0002", {"Bombom": 30, "Pirulito": 5}),
            ("90003,0", "Correio", "11 90000-0003", {"Trufa": 15}),
        ]
