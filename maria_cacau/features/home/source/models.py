from dataclasses import dataclass

from PyQt6.QtWidgets import QWidget

from ..sub_features.sidebar.domain import SidebarItemModel


@dataclass
class HomeFeaturesModel:
    sidebar: QWidget
    items: list[SidebarItemModel]
    status_bar: QWidget
