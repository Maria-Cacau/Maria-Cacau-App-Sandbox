from ..domain.models import SidebarItemModel
from .items import make_sidebar_items
from .view import SidebarView


class SidebarController:
    def __init__(self) -> None:
        self.items: list[SidebarItemModel] = make_sidebar_items()

        self.view = SidebarView()
        self.view.setup_items(self.items)
