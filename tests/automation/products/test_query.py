"""Produtos: a consulta por período, seus erros e o estado da tela.

Cenários:
- MCBDD-7: período sem pedidos mostra os cards zerados, sem erro;
- MCBDD-8: data final antes da inicial mostra o erro e mantém a tela vazia;
- MCBDD-9: falha na consulta mantém o resultado que estava na tela;
- MCBDD-10: depois de uma falha, consultar de novo funciona;
- MCBDD-13: nova consulta substitui o resultado e volta ao Resumo do Período;
- MCBDD-18: Limpar volta para a tela vazia;
- MCBDD-19: Limpar fica desativado durante a consulta (falha hoje);
- MCBDD-22: cards, tabela e abas mostram o mesmo total;
- MCBDD-23: clicar duas vezes em Consultar não dobra a soma.
"""

from collections.abc import Callable
from datetime import date, timedelta

import pytest
import requests

from maria_cacau.core.ids import ProductsId, ProductsTab
from tests.support.screens.products import ProductsScreen

_WEEK = (date(2026, 12, 7), date(2026, 12, 13))
_WEEK_QUANTITIES = {"Bombom": 30, "Pirulito": 25, "Trufa": 25}


def _offline() -> requests.exceptions.ConnectionError:
    return requests.exceptions.ConnectionError()


class TestProductsQuery:
    @pytest.mark.scenario("MCBDD-7")
    def test_period_without_orders_shows_zeroed_cards(self, products: ProductsScreen):
        # Given
        products.set_period(date(2026, 11, 2), date(2026, 11, 8))

        # When
        products.query()

        # Then
        assert not products.is_empty
        assert products.orders_count == "0"
        assert products.items_count == "0"
        assert products.unique_count == "0"

    @pytest.mark.scenario("MCBDD-8")
    def test_end_before_start_shows_error_and_keeps_screen_empty(
        self, products: ProductsScreen, expected_dialog: Callable
    ):
        # Given
        assert products.is_empty
        products.set_period(date(2026, 12, 13), date(2026, 12, 7))

        # When
        with expected_dialog() as dialog:
            products.query_failing()

        # Then
        assert dialog.title == "Erro DS13"
        assert "Período inválido" in dialog.message
        assert products.is_empty
        assert products.is_enabled(ProductsId.QUERY)

    @pytest.mark.scenario("MCBDD-9")
    def test_failed_query_keeps_previous_result(
        self, products: ProductsScreen, sheet_fault: Callable, expected_dialog: Callable
    ):
        # Given
        products.set_period(*_WEEK)
        products.query()
        assert products.quantities == _WEEK_QUANTITIES
        sheet_fault(_offline())

        # When
        with expected_dialog() as dialog:
            products.query_failing()

        # Then
        assert dialog.title == "Erro DS06"
        assert not products.is_empty
        assert products.quantities == _WEEK_QUANTITIES
        assert products.grand_total == 80

    @pytest.mark.scenario("MCBDD-10")
    def test_query_works_again_after_failure(
        self, products: ProductsScreen, sheet_fault: Callable, expected_dialog: Callable
    ):
        # Given
        products.set_period(*_WEEK)
        sheet_fault(_offline())
        with expected_dialog() as dialog:
            products.query_failing()
        assert dialog.title == "Erro DS06"

        # When
        products.query()

        # Then
        assert products.orders_count == "3"
        assert products.quantities == _WEEK_QUANTITIES

    @pytest.mark.scenario("MCBDD-13")
    def test_new_query_replaces_result_and_returns_to_period_summary(
        self, products: ProductsScreen
    ):
        # Given
        products.set_period(*_WEEK)
        products.query()
        products.open_tab(ProductsTab.ORDER)
        assert products.current_tab is ProductsTab.ORDER

        # When
        products.set_period(date(2026, 12, 8), date(2026, 12, 8))
        products.query()

        # Then
        assert products.orders_count == "2"
        assert products.items_count == "50"
        assert products.current_tab is ProductsTab.PERIOD

    @pytest.mark.scenario("MCBDD-18")
    def test_clear_returns_to_empty_screen(self, products: ProductsScreen):
        # Given
        products.set_period(*_WEEK)
        products.query()
        today = date.today()
        monday = today - timedelta(days=today.weekday())

        # When
        products.clear()

        # Then
        assert products.is_empty
        assert products.period == (monday, monday + timedelta(days=6))
        assert not products.is_enabled(ProductsId.SAVE)
        assert not products.is_enabled(ProductsId.COPY)

    @pytest.mark.scenario("MCBDD-19")
    def test_clear_is_disabled_while_querying(
        self, products: ProductsScreen, sheet_fault: Callable, expected_dialog: Callable
    ):
        # Given
        products.set_period(*_WEEK)
        querying = products.begin_query()

        # When
        disabled_while_querying = not products.is_enabled(ProductsId.CLEAR)
        products.finish_query(querying)

        # Then
        assert disabled_while_querying
        assert products.is_enabled(ProductsId.CLEAR)
        sheet_fault(_offline())
        with expected_dialog():
            failing = products.begin_query(failing=True)
            assert not products.is_enabled(ProductsId.CLEAR)
            products.finish_query(failing)
        assert products.is_enabled(ProductsId.CLEAR)

    @pytest.mark.scenario("MCBDD-22")
    def test_cards_table_and_tabs_show_same_total(self, products: ProductsScreen):
        # Given
        products.set_period(*_WEEK)
        products.query()

        # When
        products.open_tab(ProductsTab.DAY)
        days = products.day_groups
        products.open_tab(ProductsTab.ORDER)
        orders = products.order_groups

        # Then
        assert products.items_count == "80"
        assert products.grand_total == 80
        assert sum(day.items for day in days) == 80
        assert sum(sum(order.quantities.values()) for order in orders) == 80
        assert products.orders_count == "3"
        assert sum(day.orders for day in days) == 3
        assert len(orders) == 3

    @pytest.mark.scenario("MCBDD-23")
    def test_double_click_on_query_does_not_double_the_sum(self, products: ProductsScreen):
        # Given
        products.set_period(*_WEEK)

        # When
        products.query_twice()

        # Then
        assert products.orders_count == "3"
        assert products.items_count == "80"
