"""Tela da Meta (enviar um pedido pago como conversão)."""

from dataclasses import dataclass

import pytest
from maria_cacau_backend.testing import reset_meta_post
from mc_designsystem.components import (
    DSButton,
    DSDetailList,
    DSEmptyState,
    DSLabel,
    DSNotice,
    DSTextInput,
)
from mc_designsystem.helpers import DSIdentifierPart, ds_part_name
from mc_designsystem.tokens import DSStatusType
from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import QLineEdit
from pytestqt.qtbot import QtBot
from pytestqt.wait_signal import SignalBlocker

from maria_cacau.core.ids import MetaId
from maria_cacau.core.session import session
from maria_cacau.features.auth.data.apis import DisconnectMetaAPI
from maria_cacau.features.home.sub_features.meta_conversion.domain.signals import (
    signals,
)
from maria_cacau.features.home.sub_features.meta_conversion.presentation.view import (
    MetaConversionView,
)
from maria_cacau.features.home.sub_features.sidebar.domain.models import SidebarItem
from maria_cacau.testing import clear_meta_credentials, seed_meta_credentials

from ._screen import Screen

_RESULT_TIMEOUT_MS = 5_000


@dataclass(frozen=True)
class DataField:
    label: str
    value: str
    present: bool


class MetaScreen(Screen):
    sidebar_item = SidebarItem.META

    def reset_view(self) -> None:
        """A tela guarda o último resultado entre os testes: volta ao estado vazio de quem acabou de
        abrir."""
        self._view.show_placeholder()
        self.find(DSTextInput, MetaId.NUMBER).set_text("")

    @property
    def _view(self) -> MetaConversionView:
        views = self._window.findChildren(MetaConversionView)
        assert len(views) == 1, f"Esperada 1 tela da Meta, encontradas {len(views)}"
        return views[0]

    ## Configuração

    def configure_credentials(self) -> None:
        seed_meta_credentials()

    def remove_credentials(self) -> None:
        """Sem credencial no app nem no backend, como depois de limpar o certificado."""
        clear_meta_credentials()
        DisconnectMetaAPI().call()
        session.is_meta_connected = False

    ## Ações

    def type_number(self, number: str) -> None:
        self.find(DSTextInput, MetaId.NUMBER).set_text(number)

    def search(self, number: str) -> None:
        self.type_number(number)
        with self._qtbot.waitSignal(signals.order_loaded, timeout=_RESULT_TIMEOUT_MS):
            self.click(MetaId.SEARCH)

    def search_with_enter(self, number: str) -> None:
        self.type_number(number)
        with self._qtbot.waitSignal(signals.order_loaded, timeout=_RESULT_TIMEOUT_MS):
            self._qtbot.keyClick(self._number_editor, Qt.Key.Key_Return)

    def search_failing(self, number: str) -> None:
        """Busca que termina em erro: pedido inexistente ou falha de leitura da planilha."""
        self.type_number(number)
        with self._qtbot.waitSignal(signals.order_failed, timeout=_RESULT_TIMEOUT_MS):
            self.click(MetaId.SEARCH)

    def search_empty(self) -> None:
        """Busca com o campo vazio: nada é pedido, então não há resultado a esperar."""
        self.type_number("")
        self.click(MetaId.SEARCH)

    def search_empty_with_enter(self) -> None:
        self.type_number("")
        self._qtbot.keyClick(self._number_editor, Qt.Key.Key_Return)

    def send(self) -> None:
        with self._qtbot.waitSignal(signals.sent, timeout=_RESULT_TIMEOUT_MS):
            self.click(MetaId.SEND)

    def send_failing(self) -> None:
        with self._qtbot.waitSignal(signals.send_failed, timeout=_RESULT_TIMEOUT_MS):
            self.click(MetaId.SEND)

    def retry(self) -> None:
        self.send()

    def retry_failing(self) -> None:
        self.send_failing()

    def send_double_click(self) -> None:
        with self._qtbot.waitSignal(signals.sent, timeout=_RESULT_TIMEOUT_MS):
            self.double_click(MetaId.SEND)

    def begin_send(self) -> SignalBlocker:
        """Clica em Enviar sem esperar; `finish_send` espera o resultado."""
        pending = self._qtbot.waitSignal(signals.sent, timeout=_RESULT_TIMEOUT_MS)
        self.click(MetaId.SEND)
        return pending

    def finish_send(self, pending: SignalBlocker) -> None:
        pending.wait()

    ## Leitura

    @property
    def is_empty(self) -> bool:
        return self.find(DSEmptyState, MetaId.EMPTY_STATE).isVisible()

    @property
    def notice(self) -> str | None:
        """Texto da situação; `None` quando a tela está vazia."""
        notice = self.find(DSNotice, MetaId.NOTICE)
        return notice.text if notice.isVisible() else None

    @property
    def order(self) -> dict[str, str]:
        """Dados do pedido: rótulo -> valor; vazio quando não aparecem."""
        details = self.find(DSDetailList, MetaId.ORDER)
        return {row.label: row.value for row in details.rows} if details.isVisible() else {}

    @property
    def sent_data(self) -> list[DataField]:
        """Dados que vão para a Meta, na ordem da tela; vazia quando não aparecem."""
        details = self.find(DSDetailList, MetaId.DATA)
        if not details.isVisible():
            return []
        return [
            DataField(row.label, row.value, row.status is DSStatusType.SUCCESS)
            for row in details.rows
        ]

    @property
    def note(self) -> str | None:
        """Texto completo do aviso: o rótulo elide o que não cabe na largura, e isso muda com a fonte."""
        label = self.find(DSLabel, MetaId.NOTE)
        return label._full_text if label.isVisible() else None

    @property
    def can_send(self) -> bool:
        button = self.find(DSButton, MetaId.SEND)
        return button.isVisible() and button.isEnabled()

    @property
    def send_label(self) -> str | None:
        """Texto do botão de envio; `None` quando ele não aparece."""
        button = self.find(DSButton, MetaId.SEND)
        return button.text() if button.isVisible() else None

    @property
    def can_search(self) -> bool:
        return self.is_enabled(MetaId.SEARCH)

    @property
    def number_enabled(self) -> bool:
        return self.is_enabled(MetaId.NUMBER)

    @property
    def number(self) -> str:
        return self.find(DSTextInput, MetaId.NUMBER).text

    ## Interno

    @property
    def _number_editor(self) -> QLineEdit:
        return self.find(QLineEdit, ds_part_name(MetaId.NUMBER, DSIdentifierPart.FIELD))


@pytest.fixture
def meta(qtbot: QtBot, main_window, settings):
    """Abre a tela com credenciais da Meta configuradas. A fixture de Configurações vem junto: ela
    deixa a planilha e o armazenamento no estado padrão ao fim (e a reabertura do app espera o
    carregamento da tela dela)."""
    screen = MetaScreen(qtbot, main_window)
    reset_meta_post()
    screen.configure_credentials()
    screen.open()
    screen.reset_view()
    yield screen
    screen.reset_view()
