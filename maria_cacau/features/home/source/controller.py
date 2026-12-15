from maria_cacau.core.bus import bus
from maria_cacau.features.status_bar import StatusBarController
from maria_cacau.features.updates import UpdatesHandler

from ..sub_features import SidebarController
from ..sub_features.sidebar.domain import SidebarItem
from .models import HomeFeaturesModel
from .view import HomeView


class HomeController:
    def __init__(self) -> None:
        self._status_bar = StatusBarController()
        self._sidebar    = SidebarController()
        self._updates    = UpdatesHandler()

        self.view = HomeView()
        self.setup_view()

    def setup_view(self) -> None:
        features = HomeFeaturesModel(
            sidebar    = self._sidebar.view,
            items      = self._sidebar.items,
            status_bar = self._status_bar.view,
        )

        self.view.setup_layout(features)
        self._updates.connect_status_bar(self._status_bar.view)
        self._sidebar.view.item_selected.connect(self.on_item_selected)
        bus.app_init_finished.connect(self._updates.check_update_available)
        self.on_item_selected(SidebarItem.PRODUCTS)

    def on_item_selected(self, item: SidebarItem) -> None:
        self._sidebar.view.select(item)
        self.view.show_screen(item)
