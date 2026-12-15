from mc_designsystem.components import (DSAvatarProfile, DSImage, DSNavItem,
                                        DSSidebar)

from maria_cacau.assets import strings
from maria_cacau.core.ids import SidebarId

from ..domain.models import SidebarItem, SidebarItemModel


class SidebarView(DSSidebar):
    def __init__(self) -> None:
        super().__init__(header=DSAvatarProfile(
            strings.SIDEBAR_PROFILE_TITLE,
            strings.SIDEBAR_PROFILE_SUBTITLE,
            initials=strings.SIDEBAR_PROFILE_INITIALS,
        ), identifier=SidebarId.ROOT)

    def setup_items(self, items: list[SidebarItemModel]) -> None:
        groups: dict[str, list[DSNavItem]] = {}
        for i in items:
            groups.setdefault(i.group, []).append(
                DSNavItem(i.item, i.title, DSImage.from_icon(i.icon))
            )
        for title, nav_items in groups.items():
            self.add_group(title, nav_items)

    def select(self, item: SidebarItem) -> None:
        self.set_current(item)
