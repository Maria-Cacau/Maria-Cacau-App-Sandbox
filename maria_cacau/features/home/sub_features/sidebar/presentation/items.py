from mc_designsystem.tokens import DSIcon

from maria_cacau.assets import strings
from maria_cacau.features.home.sub_features.delivery.presentation import (
    DeliveryController,
)
from maria_cacau.features.home.sub_features.meta_conversion import (
    MetaConversionController,
)
from maria_cacau.features.home.sub_features.settings import SettingsController
from maria_cacau.features.home.sub_features.summary import SummaryController

from ..domain.models import SidebarItem, SidebarItemModel


def make_sidebar_items() -> list[SidebarItemModel]:
    """Itens da sidebar, na ordem em que aparecem, cada um com a fábrica da tela que exibe."""
    return [
        SidebarItemModel(
            item        = SidebarItem.PRODUCTS,
            group       = strings.SIDEBAR_GROUP_QUERIES,
            title       = strings.SIDEBAR_NAV_PRODUCTS,
            icon        = DSIcon.PRODUCTS,
            make_screen = SummaryController,
        ),
        SidebarItemModel(
            item        = SidebarItem.DELIVERIES,
            group       = strings.SIDEBAR_GROUP_QUERIES,
            title       = strings.SIDEBAR_NAV_DELIVERIES,
            icon        = DSIcon.DELIVERY,
            make_screen = DeliveryController,
        ),
        SidebarItemModel(
            item        = SidebarItem.META,
            group       = strings.SIDEBAR_GROUP_INTEGRATIONS,
            title       = strings.SIDEBAR_NAV_META,
            icon        = DSIcon.META,
            make_screen = MetaConversionController,
        ),
        SidebarItemModel(
            item        = SidebarItem.SETTINGS,
            group       = strings.SIDEBAR_GROUP_SYSTEM,
            title       = strings.SIDEBAR_NAV_SETTINGS,
            icon        = DSIcon.SETTINGS,
            make_screen = SettingsController,
        ),
    ]
