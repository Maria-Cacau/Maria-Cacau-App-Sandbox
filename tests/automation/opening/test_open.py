"""Abertura: o app abre sobre o que está guardado, mesmo quando falta algo ou o backend recusa.

Cenários:
- MCBDD-80: abrir sem certificado guardado mostra a barra sem credenciais e consultar dá erro;
- MCBDD-81: abrir com certificado e sem planilha mostra a barra sem planilha e consultar dá erro;
- MCBDD-82: abrir com certificado ilegível deixa a janela utilizável, a barra sem credenciais e consultar dá erro.
"""

from collections.abc import Callable
from datetime import date

import pytest

from maria_cacau.assets import strings
from maria_cacau.core.session import session
from tests.support.screens.products import ProductsScreen
from tests.support.screens.settings import SettingsScreen

_WEEK = (date(2026, 12, 7), date(2026, 12, 13))


class TestOpen:
    @pytest.mark.scenario("MCBDD-80")
    def test_open_without_certificate_shows_error_on_query(
        self,
        settings: SettingsScreen,
        products: ProductsScreen,
        expected_dialog: Callable,
    ):
        # Given
        settings.reopen_app_with(certificate=False)
        assert settings.status_bar == strings.SB_SEM_CREDENCIAIS
        products.open()
        products.set_period(*_WEEK)

        # When
        with expected_dialog() as dialog:
            products.query_failing()

        # Then
        assert dialog.title
        assert products.is_empty

    @pytest.mark.scenario("MCBDD-81")
    def test_open_with_certificate_and_no_sheet_shows_error_on_query(
        self,
        settings: SettingsScreen,
        products: ProductsScreen,
        expected_dialog: Callable,
    ):
        # Given
        settings.reopen_app_with(sheet=False)
        assert settings.status_bar == strings.SB_SEM_PLANILHA
        products.open()
        products.set_period(*_WEEK)

        # When
        with expected_dialog() as dialog:
            products.query_failing()

        # Then
        assert dialog.title
        assert products.is_empty

    @pytest.mark.scenario("MCBDD-82")
    def test_open_with_refused_certificate_keeps_window_usable(
        self,
        main_window,
        settings: SettingsScreen,
        products: ProductsScreen,
        connect_fault: Callable,
        expected_dialog: Callable,
    ):
        # Given
        connect_fault(ValueError("certificate refused"))

        # When
        settings.reopen_app_with()

        # Then
        assert main_window.isVisible()
        assert not session.is_authenticated
        assert settings.status_bar == strings.SB_SEM_CREDENCIAIS
        products.open()
        products.set_period(*_WEEK)
        with expected_dialog() as dialog:
            products.query_failing()
        assert dialog.title
        assert products.is_empty
