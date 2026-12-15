from collections.abc import Callable

from PyQt6.QtWidgets import QHBoxLayout, QStackedWidget, QVBoxLayout, QWidget

from ..sub_features.sidebar.domain import SidebarItem, SidebarScreen
from .models import HomeFeaturesModel


class HomeView(QWidget):
    """As telas são criadas na primeira vez que o item é aberto e ficam vivas na pilha depois disso."""

    def __init__(self) -> None:
        super().__init__()
        self._factories: dict[SidebarItem, Callable[[], SidebarScreen]] = {}
        self._screens: dict[SidebarItem, SidebarScreen] = {}
        self._stack = QStackedWidget()

    def setup_layout(self, features: HomeFeaturesModel) -> None:
        self._factories = {model.item: model.make_screen for model in features.items}

        body = QHBoxLayout()
        body.setContentsMargins(0, 0, 0, 0)
        body.setSpacing(0)
        body.addWidget(features.sidebar)
        body.addWidget(self._stack, stretch=1)

        main_layout = QVBoxLayout(self)
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)
        main_layout.addLayout(body, stretch=1)
        main_layout.addWidget(features.status_bar)

    def show_screen(self, item: SidebarItem) -> None:
        if item not in self._screens:
            self._screens[item] = self._factories[item]()
            self._stack.addWidget(self._screens[item].view)
        self._stack.setCurrentWidget(self._screens[item].view)
