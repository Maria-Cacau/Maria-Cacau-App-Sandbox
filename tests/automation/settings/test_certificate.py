"""Configurações: o certificado de acesso.

Cenários:
- MCBDD-45: limpar o certificado volta ao estado vazio e mantém as planilhas;
- MCBDD-46: selecionar o certificado de novo devolve a planilha que estava em uso;
- MCBDD-47: consultar Produtos sem certificado mostra erro;
- MCBDD-58: cancelar a limpeza não muda nada;
- MCBDD-59: arquivo que não é certificado mostra erro e mantém o anterior;
- MCBDD-86: sem certificado, conectar, usar e renomear planilha mantém a barra sem credenciais, e ao
  selecionar o certificado ela mostra a planilha em uso;
- MCBDD-84: cancelar a janela do arquivo do certificado não muda nada.
"""

from collections.abc import Callable
from datetime import date
from pathlib import Path

import pytest

from maria_cacau.assets import strings
from tests.support.certificate import (write_certificate,
                                       write_invalid_certificate)
from tests.support.guards import DialogAnswer
from tests.support.screens.products import ProductsScreen
from tests.support.screens.settings import Certificate, SettingsScreen
from tests.support.system import OpenDialog

from ._data import (OTHER_ID, OTHER_NAME, SEEDED, SHEET_ID, SHEET_NAME,
                    THIRD_NAME, link)

_ACCOUNT = "store@example.com"
_STATUS = "Configurado"
_NOT_CONFIGURED_MESSAGE = "Planilha ou certificado não configurados."
_INVALID_FILE_MESSAGE = "Dados inválidos. Confirme se o arquivo está correto e tente novamente."


class TestCertificate:
    @pytest.mark.scenario("MCBDD-45")
    def test_clear_certificate_returns_to_empty_state_and_keeps_sheets(
        self, settings: SettingsScreen, expected_dialog: Callable
    ):
        # Given
        assert settings.certificate is not None

        # When
        with expected_dialog(DialogAnswer.CONFIRM):
            settings.clear_certificate()

        # Then
        assert settings.has_no_certificate
        assert settings.certificate is None
        assert settings.status_bar == strings.SB_SEM_CREDENCIAIS
        assert settings.sheets == [SEEDED]

    @pytest.mark.scenario("MCBDD-46")
    def test_select_certificate_again_restores_the_sheet_in_use(
        self,
        settings: SettingsScreen,
        open_dialog: OpenDialog,
        expected_dialog: Callable,
        tmp_path: Path,
    ):
        # Given
        settings.connect(link(OTHER_ID), OTHER_NAME)
        with expected_dialog(DialogAnswer.CONFIRM):
            settings.clear_certificate()
        open_dialog.choose(write_certificate(tmp_path, "cert.json", _ACCOUNT))

        # When
        settings.select_certificate()

        # Then
        assert settings.sheet_in_use == OTHER_ID
        assert settings.status_bar == strings.SB_PLANILHA.format(nome=OTHER_NAME, id=OTHER_ID)

    @pytest.mark.scenario("MCBDD-86")
    def test_sheet_changes_without_certificate_keep_the_bar_without_credentials(
        self,
        settings: SettingsScreen,
        open_dialog: OpenDialog,
        expected_dialog: Callable,
        tmp_path: Path,
    ):
        # Given
        with expected_dialog(DialogAnswer.CONFIRM):
            settings.clear_certificate()

        # When
        settings.connect(link(OTHER_ID), OTHER_NAME)
        settings.rename(OTHER_ID, THIRD_NAME)
        settings.use(OTHER_ID)

        # Then
        assert settings.status_bar == strings.SB_SEM_CREDENCIAIS

        # When
        open_dialog.choose(write_certificate(tmp_path, "cert.json", _ACCOUNT))
        settings.select_certificate()

        # Then
        assert settings.status_bar == strings.SB_PLANILHA.format(nome=THIRD_NAME, id=OTHER_ID)

    @pytest.mark.scenario("MCBDD-47")
    def test_query_without_certificate_shows_error(
        self,
        settings: SettingsScreen,
        products: ProductsScreen,
        expected_dialog: Callable,
    ):
        # Given
        settings.open()
        with expected_dialog(DialogAnswer.CONFIRM):
            settings.clear_certificate()
        products.open()
        products.set_period(date(2026, 12, 7), date(2026, 12, 13))

        # When
        with expected_dialog() as dialog:
            products.query_failing()

        # Then
        assert dialog.message == _NOT_CONFIGURED_MESSAGE
        assert products.is_empty

    @pytest.mark.scenario("MCBDD-58")
    def test_clear_cancelled_changes_nothing(
        self, settings: SettingsScreen, expected_dialog: Callable
    ):
        # Given
        before = settings.certificate

        # When
        with expected_dialog(DialogAnswer.CANCEL):
            settings.clear_certificate_declined()

        # Then
        assert settings.certificate == before
        assert settings.status_bar == strings.SB_PLANILHA.format(nome=SHEET_NAME, id=SHEET_ID)
        assert settings.sheets == [SEEDED]

    @pytest.mark.scenario("MCBDD-59")
    def test_invalid_file_shows_error_and_keeps_the_previous_certificate(
        self,
        settings: SettingsScreen,
        open_dialog: OpenDialog,
        expected_dialog: Callable,
        tmp_path: Path,
    ):
        # Given
        open_dialog.choose(write_certificate(tmp_path, "valid.json", _ACCOUNT))
        settings.select_certificate()
        assert settings.certificate == Certificate(_STATUS, _ACCOUNT, "valid.json")
        open_dialog.choose(write_invalid_certificate(tmp_path, "invalid.json"))

        # When
        with expected_dialog() as dialog:
            settings.select_certificate_failing()

        # Then
        assert dialog.title
        assert dialog.message == _INVALID_FILE_MESSAGE
        assert settings.certificate == Certificate(_STATUS, _ACCOUNT, "valid.json")

    @pytest.mark.scenario("MCBDD-84")
    def test_file_window_cancelled_changes_nothing(
        self, settings: SettingsScreen, open_dialog: OpenDialog
    ):
        # Given
        before = settings.certificate
        assert before is not None
        open_dialog.cancel()

        # When
        settings.select_certificate_cancelled()

        # Then
        assert settings.certificate == before
        assert settings.status_bar == strings.SB_PLANILHA.format(nome=SHEET_NAME, id=SHEET_ID)
        assert settings.sheets == [SEEDED]
