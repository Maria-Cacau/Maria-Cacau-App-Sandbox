"""Tela de Configurações (planilhas conectadas, certificado de acesso e ajuda)."""

from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass

import pytest
from mc_designsystem.components import (DSDetailList, DSStatusBar, DSTable,
                                        DSTextInput)
from mc_designsystem.helpers import DSIdentifierPart, ds_part_name
from PyQt6.QtCore import QCoreApplication, QEvent, Qt
from PyQt6.QtWidgets import QLabel, QWidget
from pytestqt.qtbot import QtBot

from maria_cacau.assets import strings
from maria_cacau.core.ids import SettingsId, StatusBarId
from maria_cacau.features.auth.domain.signals import signals as auth_signals
from maria_cacau.features.home.sub_features.settings.domain.signals import \
    signals
from maria_cacau.features.home.sub_features.settings.presentation.view import \
    SettingsView
from maria_cacau.features.home.sub_features.sidebar.domain.models import \
    SidebarItem

from ..app import open_app_with, reopen_app, restore_standard_state
from ._screen import Screen

_LOAD_TIMEOUT_MS = 5_000


@dataclass(frozen=True)
class SheetRow:
    name: str
    sheet_id: str
    in_use: bool


@dataclass(frozen=True)
class Certificate:
    status: str
    account: str
    file: str | None


class SettingsScreen(Screen):
    sidebar_item = SidebarItem.SETTINGS

    def open(self) -> None:
        """A tela é criada na primeira abertura e carrega sozinha; espera esse carregamento."""
        if self._window.findChildren(SettingsView):
            super().open()
            return
        with self._loading():
            super().open()

    def reopen_app(self) -> None:
        reopen_app(self._qtbot)
        self.discard_replaced_widgets()

    def reopen_app_with(self, *, certificate: bool = True, sheet: bool = True) -> None:
        open_app_with(self._qtbot, certificate=certificate, sheet=sheet)
        self.discard_replaced_widgets()

    def discard_replaced_widgets(self) -> None:
        """A tabela recria os botões das linhas a cada carregamento; os antigos só saem da árvore
        quando o Qt processa a destruição agendada, e até lá repetiriam os identificadores."""
        QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)

    def close_forms(self) -> None:
        if self.connect_form_open:
            self.click(SettingsId.CONNECT_CANCEL)
        if self.rename_form_open:
            self.click(SettingsId.RENAME_CANCEL)

    ## Planilhas: ações

    def open_connect_form(self) -> None:
        self.click(SettingsId.CONNECT)

    def fill_connect_form(self, link: str, name: str) -> None:
        self.find(DSTextInput, SettingsId.LINK).set_text(link)
        self.find(DSTextInput, SettingsId.NAME).set_text(name)

    def save_connect_form(self) -> None:
        """Salva sem esperar o carregamento: serve para quando o formulário recusa o envio."""
        self.click(SettingsId.CONNECT_SAVE)

    def cancel_connect_form(self) -> None:
        self.click(SettingsId.CONNECT_CANCEL)

    def connect(self, link: str, name: str) -> None:
        self.open_connect_form()
        self.fill_connect_form(link, name)
        with self._loading():
            self.click(SettingsId.CONNECT_SAVE)

    def connect_double_click(self, link: str, name: str) -> None:
        self.open_connect_form()
        self.fill_connect_form(link, name)
        with self._loading():
            self.double_click(SettingsId.CONNECT_SAVE)

    def use(self, sheet_id: str) -> None:
        with self._loading():
            self.click(self._row_button(SettingsId.SHEET_USE, sheet_id))

    def press_disabled_use(self, sheet_id: str) -> None:
        """Clica no Usar desativado da linha, como quem tenta de novo: o clique não deve fazer nada."""
        button = self.find(QWidget, self._row_button(SettingsId.SHEET_USE, sheet_id))
        assert button.isVisible() and not button.isEnabled(), "O Usar desta linha deveria estar visível e desativado"
        self._qtbot.mouseClick(button, Qt.MouseButton.LeftButton)

    def open_rename_form(self, sheet_id: str) -> None:
        self.click(self._row_button(SettingsId.SHEET_RENAME, sheet_id))

    def open_rename_form_from_notice(self) -> None:
        self.click(SettingsId.EXISTS_RENAME)

    def fill_rename_form(self, name: str) -> None:
        self.find(DSTextInput, SettingsId.NEW_NAME).set_text(name)

    def save_rename_form(self) -> None:
        """Salva sem esperar o carregamento: serve para quando o formulário recusa o envio."""
        self.click(SettingsId.RENAME_SAVE)

    def cancel_rename_form(self) -> None:
        self.click(SettingsId.RENAME_CANCEL)

    def rename(self, sheet_id: str, name: str) -> None:
        self.open_rename_form(sheet_id)
        self.fill_rename_form(name)
        with self._loading():
            self.click(SettingsId.RENAME_SAVE)

    def remove(self, sheet_id: str) -> None:
        """Confirma a remoção: o teste declara o diálogo de confirmação."""
        with self._loading():
            self.click(self._row_button(SettingsId.SHEET_REMOVE, sheet_id))

    def remove_declined(self, sheet_id: str) -> None:
        """Clica em Remover e cancela na confirmação: nada é recarregado."""
        self.click(self._row_button(SettingsId.SHEET_REMOVE, sheet_id))

    ## Certificado: ações

    def select_certificate(self) -> None:
        with self._loading():
            self._click_visible(SettingsId.CERT_SELECT, SettingsId.CERT_PICK)

    def select_certificate_failing(self) -> None:
        with self._qtbot.waitSignal(auth_signals.error, timeout=_LOAD_TIMEOUT_MS):
            self._click_visible(SettingsId.CERT_SELECT, SettingsId.CERT_PICK)

    def select_certificate_cancelled(self) -> None:
        """Abre a janela do arquivo e cancela: nada é carregado, então não há o que esperar."""
        self._click_visible(SettingsId.CERT_SELECT, SettingsId.CERT_PICK)

    def clear_certificate(self) -> None:
        """Confirma a limpeza: o teste declara o diálogo de confirmação."""
        with self._loading():
            self.click(SettingsId.CERT_CLEAR)

    def clear_certificate_declined(self) -> None:
        """Clica em Limpar e cancela na confirmação: nada é recarregado."""
        self.click(SettingsId.CERT_CLEAR)

    ## Ajuda: ações

    def open_documentation(self) -> None:
        self.click(SettingsId.HELP_DOCUMENTATION)

    def report_problem(self) -> None:
        self.click(SettingsId.HELP_REPORT_PROBLEM)

    ## Leitura

    @property
    def sheets(self) -> list[SheetRow]:
        """Linhas da tabela de planilhas; vazia quando a tabela não aparece."""
        table = self.find(DSTable, SettingsId.TABLE)
        if not table.isVisible():
            return []
        lines = table.to_text().split("\n")[1:]
        rows = []
        for line in lines:
            name, sheet_id, status, _ = line.split("\t")
            rows.append(SheetRow(name, sheet_id, status == strings.SETTINGS_BADGE_IN_USE))
        return rows

    @property
    def sheet_in_use(self) -> str | None:
        in_use = [row.sheet_id for row in self.sheets if row.in_use]
        assert len(in_use) <= 1, f"Mais de uma planilha em uso: {in_use}"
        return in_use[0] if in_use else None

    @property
    def has_no_sheets(self) -> bool:
        return self.find(QWidget, SettingsId.SHEETS_EMPTY).isVisible()

    def can_use(self, sheet_id: str) -> bool:
        return self.is_enabled(self._row_button(SettingsId.SHEET_USE, sheet_id))

    @property
    def connect_form_open(self) -> bool:
        return self.find(QWidget, SettingsId.CONNECT_FORM).isVisible()

    @property
    def rename_form_open(self) -> bool:
        return self.find(QWidget, SettingsId.RENAME_FORM).isVisible()

    @property
    def can_connect(self) -> bool:
        return self.is_enabled(SettingsId.CONNECT)

    @property
    def link(self) -> str:
        return self.find(DSTextInput, SettingsId.LINK).text

    @property
    def name(self) -> str:
        return self.find(DSTextInput, SettingsId.NAME).text

    @property
    def new_name(self) -> str:
        return self.find(DSTextInput, SettingsId.NEW_NAME).text

    @property
    def link_error(self) -> str | None:
        return self._error(SettingsId.LINK)

    @property
    def name_error(self) -> str | None:
        return self._error(SettingsId.NAME)

    @property
    def new_name_error(self) -> str | None:
        return self._error(SettingsId.NEW_NAME)

    @property
    def existing_notice(self) -> str | None:
        notice = self.find(QWidget, SettingsId.EXISTS_NOTICE)
        if not notice.isVisible():
            return None
        return self.find(QLabel, ds_part_name(SettingsId.EXISTS_NOTICE, DSIdentifierPart.TEXT)).text()

    @property
    def certificate(self) -> Certificate | None:
        """Detalhes do certificado; `None` quando a seção mostra o estado vazio."""
        if not self.find(QWidget, SettingsId.CERT_CARD).isVisible():
            return None
        values = {row.label: row.value for row in self.find(DSDetailList, SettingsId.CERT_DETAILS).rows}
        return Certificate(
            values[strings.SETTINGS_CERT_STATUS],
            values[strings.SETTINGS_CERT_ACCOUNT],
            values.get(strings.SETTINGS_CERT_FILE),
        )

    @property
    def has_no_certificate(self) -> bool:
        return self.find(QWidget, SettingsId.CERT_EMPTY).isVisible()

    @property
    def status_bar(self) -> str:
        return self.find(DSStatusBar, StatusBarId.ROOT).text

    ## Interno

    @contextmanager
    def _loading(self) -> Iterator[None]:
        with self._qtbot.waitSignal(signals.screen_loaded, timeout=_LOAD_TIMEOUT_MS):
            yield
        self.discard_replaced_widgets()

    @staticmethod
    def _row_button(kind: SettingsId, sheet_id: str) -> str:
        return ds_part_name(kind, sheet_id)

    def _click_visible(self, *identifiers: SettingsId) -> None:
        visible = [i for i in identifiers if self.find(QWidget, i).isVisible()]
        assert len(visible) == 1, f"Esperado 1 botão visível entre {[str(i) for i in identifiers]}"
        self.click(visible[0])

    def _error(self, field: SettingsId) -> str | None:
        label = self.find(QLabel, ds_part_name(field, DSIdentifierPart.ERROR))
        return label.text() if label.isVisible() else None


@pytest.fixture
def settings(qtbot: QtBot, main_window):
    screen = SettingsScreen(qtbot, main_window)
    screen.open()
    restore_standard_state(qtbot)
    screen.discard_replaced_widgets()
    yield screen
    screen.open()
    screen.close_forms()
    restore_standard_state(qtbot)
    screen.discard_replaced_widgets()
