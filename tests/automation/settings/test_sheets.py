"""Configurações: conectar, usar, renomear e remover planilhas.

Cenários:
- MCBDD-44: usar outra planilha troca a marcação, o botão Usar e a barra juntos;
- MCBDD-48: remover a planilha em uso deixa o app sem planilha;
- MCBDD-50: conectar com outra em uso faz a nova ser a em uso;
- MCBDD-51: conectar um link já salvo avisa com o nome e não duplica;
- MCBDD-52: link inválido ou nome vazio mostram o erro no campo;
- MCBDD-53: renomear a planilha em uso muda a tabela e a barra;
- MCBDD-54: renomear uma planilha fora de uso muda só a tabela;
- MCBDD-55: renomear com nome vazio mostra erro; cancelar mantém o nome;
- MCBDD-56: remover e cancelar na confirmação não muda nada;
- MCBDD-57: remover uma planilha fora de uso mantém a em uso;
- MCBDD-60: só um formulário aberto por vez;
- MCBDD-61: duplo clique em Salvar ao conectar cria uma linha só;
- MCBDD-85: cancelar o formulário de conectar o fecha, não salva e reabre vazio;
- MCBDD-117: usar a planilha que já está em uso não muda nada.
"""

from collections.abc import Callable

import pytest

from maria_cacau.assets import strings
from tests.support.guards import DialogAnswer
from tests.support.screens.settings import SettingsScreen, SheetRow

from ._data import (OTHER_ID, OTHER_NAME, SEEDED, SHEET_ID, SHEET_NAME,
                    THIRD_NAME, link)

_OTHER_IN_USE = SheetRow(OTHER_NAME, OTHER_ID, in_use=True)
_SEEDED_IDLE = SheetRow(SHEET_NAME, SHEET_ID, in_use=False)


def _in_use_bar(name: str, sheet_id: str) -> str:
    return strings.SB_PLANILHA.format(nome=name, id=sheet_id)


class TestSheets:
    @pytest.mark.scenario("MCBDD-44")
    def test_use_other_sheet(self, settings: SettingsScreen):
        # Given
        settings.connect(link(OTHER_ID), OTHER_NAME)

        # When
        settings.use(SHEET_ID)

        # Then
        assert settings.sheets == [SEEDED, SheetRow(OTHER_NAME, OTHER_ID, in_use=False)]
        assert not settings.can_use(SHEET_ID)
        assert settings.can_use(OTHER_ID)
        assert settings.status_bar == _in_use_bar(SHEET_NAME, SHEET_ID)

    @pytest.mark.scenario("MCBDD-48")
    def test_remove_sheet_in_use_leaves_none_selected(
        self, settings: SettingsScreen, expected_dialog: Callable
    ):
        # Given
        settings.connect(link(OTHER_ID), OTHER_NAME)

        # When
        with expected_dialog(DialogAnswer.CONFIRM):
            settings.remove(OTHER_ID)

        # Then
        assert settings.sheets == [_SEEDED_IDLE]
        assert settings.sheet_in_use is None
        assert settings.status_bar == strings.SB_SEM_PLANILHA

    @pytest.mark.scenario("MCBDD-50")
    def test_connect_with_another_in_use_selects_the_new_one(self, settings: SettingsScreen):
        # Given
        assert settings.sheet_in_use == SHEET_ID

        # When
        settings.connect(link(OTHER_ID), OTHER_NAME)

        # Then
        assert settings.sheets == [_SEEDED_IDLE, _OTHER_IN_USE]
        assert settings.status_bar == _in_use_bar(OTHER_NAME, OTHER_ID)
        assert not settings.connect_form_open

    @pytest.mark.scenario("MCBDD-51")
    def test_connect_saved_link_warns_without_duplicating(self, settings: SettingsScreen):
        # Given
        settings.open_connect_form()
        settings.fill_connect_form(link(SHEET_ID), "Outro nome")

        # When
        settings.save_connect_form()

        # Then
        assert settings.existing_notice == strings.SETTINGS_SHEET_EXISTS.format(name=SHEET_NAME)
        assert settings.sheets == [SEEDED]
        settings.open_rename_form_from_notice()
        assert settings.rename_form_open
        assert settings.new_name == SHEET_NAME

    @pytest.mark.scenario("MCBDD-52")
    def test_invalid_link_or_empty_name_shows_field_error(self, settings: SettingsScreen):
        # Given
        settings.open_connect_form()
        settings.fill_connect_form("not a spreadsheet link", OTHER_NAME)

        # When
        settings.save_connect_form()

        # Then
        assert settings.link_error is not None
        assert settings.connect_form_open

        # When
        settings.fill_connect_form(link(OTHER_ID), "")
        settings.save_connect_form()

        # Then
        assert settings.link_error is None
        assert settings.name_error is not None
        assert settings.connect_form_open
        assert settings.sheets == [SEEDED]

    @pytest.mark.scenario("MCBDD-53")
    def test_rename_sheet_in_use_updates_table_and_status_bar(self, settings: SettingsScreen):
        # Given
        assert settings.sheet_in_use == SHEET_ID

        # When
        settings.rename(SHEET_ID, OTHER_NAME)

        # Then
        assert settings.sheets == [SheetRow(OTHER_NAME, SHEET_ID, in_use=True)]
        assert settings.status_bar == _in_use_bar(OTHER_NAME, SHEET_ID)
        assert not settings.rename_form_open

    @pytest.mark.scenario("MCBDD-54")
    def test_rename_sheet_not_in_use_updates_only_the_table(self, settings: SettingsScreen):
        # Given
        settings.connect(link(OTHER_ID), OTHER_NAME)

        # When
        settings.rename(SHEET_ID, THIRD_NAME)

        # Then
        assert settings.sheets == [SheetRow(THIRD_NAME, SHEET_ID, in_use=False), _OTHER_IN_USE]
        assert settings.status_bar == _in_use_bar(OTHER_NAME, OTHER_ID)

    @pytest.mark.scenario("MCBDD-55")
    def test_rename_with_empty_name_shows_error_and_cancel_keeps_the_name(
        self, settings: SettingsScreen
    ):
        # Given
        settings.open_rename_form(SHEET_ID)
        settings.fill_rename_form("")

        # When
        settings.save_rename_form()

        # Then
        assert settings.new_name_error is not None
        assert settings.rename_form_open

        # When
        settings.cancel_rename_form()

        # Then
        assert not settings.rename_form_open
        assert settings.sheets == [SEEDED]
        assert settings.status_bar == _in_use_bar(SHEET_NAME, SHEET_ID)

    @pytest.mark.scenario("MCBDD-56")
    def test_remove_cancelled_changes_nothing(
        self, settings: SettingsScreen, expected_dialog: Callable
    ):
        # Given
        assert settings.sheets == [SEEDED]

        # When
        with expected_dialog(DialogAnswer.CANCEL) as dialog:
            settings.remove_declined(SHEET_ID)

        # Then
        assert SHEET_NAME in dialog.title
        assert settings.sheets == [SEEDED]
        assert settings.status_bar == _in_use_bar(SHEET_NAME, SHEET_ID)

    @pytest.mark.scenario("MCBDD-57")
    def test_remove_sheet_not_in_use_keeps_the_one_in_use(
        self, settings: SettingsScreen, expected_dialog: Callable
    ):
        # Given
        settings.connect(link(OTHER_ID), OTHER_NAME)

        # When
        with expected_dialog(DialogAnswer.CONFIRM):
            settings.remove(SHEET_ID)

        # Then
        assert settings.sheets == [_OTHER_IN_USE]
        assert settings.status_bar == _in_use_bar(OTHER_NAME, OTHER_ID)

    @pytest.mark.scenario("MCBDD-60")
    def test_only_one_form_at_a_time(self, settings: SettingsScreen):
        # Given
        settings.open_connect_form()
        assert settings.connect_form_open
        assert not settings.can_connect

        # When
        settings.open_rename_form(SHEET_ID)

        # Then
        assert settings.rename_form_open
        assert not settings.connect_form_open
        assert not settings.can_connect

        # When
        settings.cancel_rename_form()

        # Then
        assert settings.can_connect

    @pytest.mark.scenario("MCBDD-61")
    def test_double_click_on_save_adds_one_row(self, settings: SettingsScreen):
        # Given
        assert settings.sheets == [SEEDED]

        # When
        settings.connect_double_click(link(OTHER_ID), OTHER_NAME)

        # Then
        assert settings.sheets == [_SEEDED_IDLE, _OTHER_IN_USE]

    @pytest.mark.scenario("MCBDD-85")
    def test_cancel_connect_form_closes_it_and_reopens_empty(self, settings: SettingsScreen):
        # Given
        settings.open_connect_form()
        settings.fill_connect_form(link(OTHER_ID), OTHER_NAME)

        # When
        settings.cancel_connect_form()

        # Then
        assert not settings.connect_form_open
        assert settings.can_connect
        assert settings.sheets == [SEEDED]
        assert settings.status_bar == _in_use_bar(SHEET_NAME, SHEET_ID)

        # When
        settings.open_connect_form()

        # Then
        assert settings.link == ""
        assert settings.name == ""

    @pytest.mark.scenario("MCBDD-117")
    def test_use_the_sheet_already_in_use_changes_nothing(self, settings: SettingsScreen):
        # Given
        settings.connect(link(OTHER_ID), OTHER_NAME)
        settings.use(SHEET_ID)

        # When
        settings.press_disabled_use(SHEET_ID)

        # Then
        assert settings.sheets == [SEEDED, SheetRow(OTHER_NAME, OTHER_ID, in_use=False)]
        assert not settings.can_use(SHEET_ID)
        assert settings.can_use(OTHER_ID)
        assert settings.status_bar == _in_use_bar(SHEET_NAME, SHEET_ID)
