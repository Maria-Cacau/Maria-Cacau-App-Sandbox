"""Configurações: primeira configuração e reabertura do app.

Cenários:
- MCBDD-43: sem nada, selecionar o certificado e conectar uma planilha deixa o app pronto;
- MCBDD-49: fechar e abrir o app mantém certificado, planilhas e a planilha em uso (falha hoje).
"""

from collections.abc import Callable
from datetime import date
from pathlib import Path

import pytest

from maria_cacau.assets import strings
from tests.support.certificate import write_certificate
from tests.support.guards import DialogAnswer
from tests.support.screens.products import ProductsScreen
from tests.support.screens.settings import (Certificate, SettingsScreen,
                                            SheetRow)
from tests.support.system import OpenDialog

from ._data import OTHER_ID, OTHER_NAME, SHEET_ID, SHEET_NAME, link

_ACCOUNT = "store@example.com"


@pytest.fixture
def empty_app(settings: SettingsScreen, expected_dialog: Callable) -> SettingsScreen:
    with expected_dialog(DialogAnswer.CONFIRM):
        settings.clear_certificate()
    with expected_dialog(DialogAnswer.CONFIRM):
        settings.remove(SHEET_ID)
    return settings


class TestSetup:
    @pytest.mark.scenario("MCBDD-43")
    def test_first_setup_leaves_the_app_ready(
        self,
        empty_app: SettingsScreen,
        products: ProductsScreen,
        open_dialog: OpenDialog,
        tmp_path: Path,
    ):
        # Given
        empty_app.open()
        assert empty_app.has_no_certificate
        assert empty_app.has_no_sheets
        open_dialog.choose(write_certificate(tmp_path, "cert.json", _ACCOUNT))

        # When
        empty_app.select_certificate()
        empty_app.connect(link(OTHER_ID), OTHER_NAME)

        # Then
        assert empty_app.certificate == Certificate("Configurado", _ACCOUNT, "cert.json")
        assert empty_app.sheets == [SheetRow(OTHER_NAME, OTHER_ID, in_use=True)]
        assert empty_app.status_bar == strings.SB_PLANILHA.format(nome=OTHER_NAME, id=OTHER_ID)
        products.open()
        products.set_period(date(2026, 12, 7), date(2026, 12, 13))
        products.query()
        assert not products.is_empty

    @pytest.mark.scenario("MCBDD-49")
    def test_reopening_keeps_certificate_sheets_and_the_one_in_use(
        self, settings: SettingsScreen
    ):
        # Given
        settings.connect(link(OTHER_ID), OTHER_NAME)
        settings.use(SHEET_ID)
        sheets = settings.sheets
        certificate = settings.certificate
        assert settings.sheet_in_use == SHEET_ID

        # When
        settings.reopen_app()

        # Then
        assert settings.certificate == certificate
        assert settings.sheets == sheets
        assert settings.sheet_in_use == SHEET_ID
        assert settings.status_bar == strings.SB_PLANILHA.format(nome=SHEET_NAME, id=SHEET_ID)
