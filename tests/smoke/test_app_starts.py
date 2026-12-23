"""Teste de fumaça: o app abre autenticado no ambiente de teste e consulta produtos.

Cenários:
- abre autenticado, com a planilha de teste ativa e Produtos no estado vazio;
- consultar o período dos pedidos de teste, por clique, atualiza os cards.
"""

from datetime import date

from maria_cacau_backend.testing.data import SHEET_NAME

from maria_cacau.core.session import session
from tests.support.screens.products import ProductsScreen


class TestAppStarts:
    def test_opens_authenticated_on_empty_products(self, main_window, products: ProductsScreen):
        # Given
        window = main_window

        # When
        screen = products

        # Then
        assert window.isVisible()
        assert session.is_authenticated
        assert session.active_sheet_name == SHEET_NAME
        assert screen.is_empty

    def test_query_by_click_updates_cards(self, products: ProductsScreen):
        # Given
        products.set_period(date(2026, 12, 7), date(2026, 12, 13))

        # When
        products.query()

        # Then
        assert products.orders_count == "3"
        assert products.items_count == "80"
        assert products.unique_count == "3"
        assert not products.is_empty
