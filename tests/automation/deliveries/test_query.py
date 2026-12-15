"""Entregas: a consulta, seus erros e o estado da tela.

Cenários:
- MCBDD-32: nova consulta substitui o resultado;
- MCBDD-33: falha com a tela vazia mantém a tela vazia e permite tentar de novo;
- MCBDD-36: falha na consulta mantém o resultado que estava na tela;
- MCBDD-34: abre com a data de hoje;
- MCBDD-37: Limpar volta para a tela vazia;
- MCBDD-38: Limpar fica desativado durante a consulta (falha hoje);
- MCBDD-35: clicar duas vezes em Consultar não muda o resultado.
"""

from collections.abc import Callable
from datetime import date

import pytest
import requests

from maria_cacau.core.ids import DeliveriesId
from tests.support.screens.deliveries import DeliveriesScreen
from tests.support.screens.products import ProductsScreen

_PENDENT_DAY = date(2026, 12, 8)
_PAID_DAY = date(2026, 12, 7)


def _offline() -> requests.exceptions.ConnectionError:
    return requests.exceptions.ConnectionError()


class TestDeliveriesQuery:
    @pytest.mark.scenario("MCBDD-32")
    def test_new_query_replaces_result(self, deliveries: DeliveriesScreen):
        # Given
        deliveries.set_date(_PENDENT_DAY)
        deliveries.query()
        assert len(deliveries.pendencies) == 1

        # When
        deliveries.set_date(_PAID_DAY)
        deliveries.query()

        # Then
        assert deliveries.total_count == "1"
        assert deliveries.deliveries_by_type == {"Retirada": 1}
        assert deliveries.pendencies == []

    @pytest.mark.scenario("MCBDD-33")
    def test_failure_on_empty_screen_keeps_it_empty_and_allows_retry(
        self, deliveries: DeliveriesScreen, sheet_fault: Callable, expected_dialog: Callable
    ):
        # Given
        deliveries.set_date(_PENDENT_DAY)
        sheet_fault(_offline())

        # When
        with expected_dialog() as dialog:
            deliveries.query_failing()

        # Then
        assert dialog.title == "Erro DS06"
        assert deliveries.is_empty
        deliveries.query()
        assert deliveries.total_count == "2"

    @pytest.mark.scenario("MCBDD-36")
    def test_failed_query_keeps_previous_result(
        self, deliveries: DeliveriesScreen, sheet_fault: Callable, expected_dialog: Callable
    ):
        # Given
        deliveries.set_date(_PENDENT_DAY)
        deliveries.query()
        deliveries.set_date(_PAID_DAY)
        sheet_fault(_offline())

        # When
        with expected_dialog() as dialog:
            deliveries.query_failing()

        # Then
        assert dialog.title == "Erro DS06"
        assert not deliveries.is_empty
        assert deliveries.total_count == "2"
        assert deliveries.deliveries_by_type == {"Motoboy": 1, "Correio": 1}

    @pytest.mark.scenario("MCBDD-34")
    def test_opens_with_todays_date(self, products: ProductsScreen, deliveries: DeliveriesScreen):
        # Given
        products.open()

        # When
        deliveries.open()

        # Then
        assert deliveries.date == date.today()
        assert deliveries.is_empty

    @pytest.mark.scenario("MCBDD-37")
    def test_clear_returns_to_empty_screen(self, deliveries: DeliveriesScreen):
        # Given
        deliveries.set_date(_PENDENT_DAY)
        deliveries.query()

        # When
        deliveries.clear()

        # Then
        assert deliveries.is_empty
        assert deliveries.date == date.today()

    @pytest.mark.scenario("MCBDD-38")
    def test_clear_is_disabled_while_querying(
        self, deliveries: DeliveriesScreen, sheet_fault: Callable, expected_dialog: Callable
    ):
        # Given
        deliveries.set_date(_PENDENT_DAY)
        querying = deliveries.begin_query()

        # When
        disabled_while_querying = not deliveries.is_enabled(DeliveriesId.CLEAR)
        deliveries.finish_query(querying)

        # Then
        assert disabled_while_querying
        assert deliveries.is_enabled(DeliveriesId.CLEAR)
        sheet_fault(_offline())
        with expected_dialog():
            failing = deliveries.begin_query(failing=True)
            assert not deliveries.is_enabled(DeliveriesId.CLEAR)
            deliveries.finish_query(failing)
        assert deliveries.is_enabled(DeliveriesId.CLEAR)

    @pytest.mark.scenario("MCBDD-35")
    def test_double_click_on_query_does_not_change_the_result(self, deliveries: DeliveriesScreen):
        # Given
        deliveries.set_date(_PENDENT_DAY)

        # When
        deliveries.query_twice()

        # Then
        assert deliveries.total_count == "2"
        assert deliveries.pendent_count == "1"
