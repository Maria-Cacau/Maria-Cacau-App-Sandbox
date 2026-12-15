"""Base das telas: localiza widgets pelo identificador e age sobre eles como o usuário."""

from typing import TypeVar

from mc_designsystem.helpers import DSIdentifierPart, ds_part_name
from PyQt6.QtCore import Qt
from PyQt6.QtWidgets import QWidget
from pytestqt.qtbot import QtBot

from maria_cacau.core.ids import SidebarId
from maria_cacau.features.home.sub_features.sidebar.domain.models import \
    SidebarItem

T = TypeVar("T", bound=QWidget)


class Screen:
    sidebar_item: SidebarItem

    def __init__(self, qtbot: QtBot, window: QWidget) -> None:
        self._qtbot = qtbot
        self._window = window

    def find(self, widget_type: type[T], identifier: str) -> T:
        matches = self._window.findChildren(widget_type, str(identifier))
        assert len(matches) == 1, (
            f"Esperado 1 {widget_type.__name__} com identificador {str(identifier)!r}, "
            f"encontrados {len(matches)}"
        )
        return matches[0]

    def click(self, identifier: str) -> None:
        widget = self.find(QWidget, identifier)
        assert widget.isVisible(), f"{str(identifier)!r} não está visível"
        assert widget.isEnabled(), f"{str(identifier)!r} está desabilitado"
        self._qtbot.mouseClick(widget, Qt.MouseButton.LeftButton)

    def double_click(self, identifier: str) -> None:
        """Segundo clique sem esperar o botão: ele pode já estar desabilitado pelo primeiro."""
        self.click(identifier)
        self._qtbot.mouseClick(self.find(QWidget, identifier), Qt.MouseButton.LeftButton)

    def is_enabled(self, identifier: str) -> bool:
        return self.find(QWidget, identifier).isEnabled()

    def open(self) -> None:
        """Entra na tela pelo item da sidebar, como o usuário."""
        self.click(ds_part_name(SidebarId.ROOT, DSIdentifierPart.ITEM, self.sidebar_item))
