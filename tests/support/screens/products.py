"""Tela de Produtos (resumo por período)."""

import re
from dataclasses import dataclass
from datetime import date

import pytest
from mc_designsystem.components import (DSBadge, DSDateInput, DSLabel, DSTable,
                                        DSTabs)
from mc_designsystem.helpers import DSIdentifierPart, ds_part_name
from PyQt6.QtCore import Qt
from pytestqt.qtbot import QtBot

from maria_cacau.core.ids import ProductsId, ProductsTab
from maria_cacau.features.home.sub_features.sidebar.domain.models import \
    SidebarItem
from maria_cacau.features.home.sub_features.summary.domain.signals import \
    signals

from ._report import ReportScreen

_DAY_SUMMARY = re.compile(r"(\d+) pedido\(s\) · ([\d.]+) itens")


@dataclass(frozen=True)
class DayGroup:
    date: str
    orders: int
    items: int
    quantities: dict[str, int]


@dataclass(frozen=True)
class OrderGroup:
    number: str
    delivery: str
    phone: str
    quantities: dict[str, int]


def _quantity(cell: str) -> int:
    """Extrai o número de células como "30 un" ou "1.234 un/kits"."""
    return int(cell.split()[0].replace(".", ""))


class ProductsScreen(ReportScreen):
    _ids = ProductsId
    _signals = signals
    sidebar_item = SidebarItem.PRODUCTS

    def set_period(self, start: date, end: date) -> None:
        self.find(DSDateInput, ProductsId.DATE_START).set_date(start)
        self.find(DSDateInput, ProductsId.DATE_END).set_date(end)

    def open_tab(self, tab: ProductsTab) -> None:
        tabs = self.find(DSTabs, ProductsId.TABS)
        self._qtbot.mouseClick(
            tabs, Qt.MouseButton.LeftButton, pos=tabs.option_rect(tab).center()
        )

    @property
    def current_tab(self) -> ProductsTab:
        return ProductsTab(self.find(DSTabs, ProductsId.TABS).current_key)

    @property
    def period(self) -> tuple[date, date]:
        return (
            self.find(DSDateInput, ProductsId.DATE_START).date,
            self.find(DSDateInput, ProductsId.DATE_END).date,
        )

    @property
    def day_groups(self) -> list[DayGroup]:
        groups = []
        for table in self._visible_groups(ProductsId.DAY):
            name = table.objectName()
            text = self._part(table, DSLabel, name, DSIdentifierPart.SUBTITLE).text()
            summary = _DAY_SUMMARY.fullmatch(text)
            assert summary, f"Resumo do dia fora do formato esperado: {text!r}"
            groups.append(DayGroup(
                date=self._part(table, DSLabel, name, DSIdentifierPart.TITLE).text(),
                orders=int(summary.group(1)),
                items=int(summary.group(2).replace(".", "")),
                quantities=_group_quantities(table),
            ))
        return groups

    @property
    def order_groups(self) -> list[OrderGroup]:
        groups = []
        for table in self._visible_groups(ProductsId.ORDER):
            name = table.objectName()
            groups.append(OrderGroup(
                number=self._part(table, DSLabel, name, DSIdentifierPart.TITLE).text().removeprefix("#"),
                delivery=self._part(table, DSBadge, name, DSIdentifierPart.SUBTITLE).text,
                phone=self._part(table, DSLabel, name, DSIdentifierPart.TRAILING).text(),
                quantities=_group_quantities(table),
            ))
        return groups

    def _visible_groups(self, prefix: ProductsId) -> list[DSTable]:
        return [
            table for table in self._window.findChildren(DSTable)
            if table.objectName().startswith(f"{prefix}.") and table.isVisible()
        ]

    @staticmethod
    def _part(table: DSTable, widget_type: type, group: str, part: DSIdentifierPart):
        matches = table.findChildren(widget_type, ds_part_name(group, part))
        assert len(matches) == 1, f"Esperada 1 parte {part.value} em {group}"
        return matches[0]

    @property
    def orders_count(self) -> str:
        return self._stat_value(ProductsId.STAT_ORDERS)

    @property
    def items_count(self) -> str:
        return self._stat_value(ProductsId.STAT_ITEMS)

    @property
    def unique_count(self) -> str:
        return self._stat_value(ProductsId.STAT_UNIQUE)

    @property
    def quantities(self) -> dict[str, int]:
        """Linhas da tabela do período como o usuário as vê: nome do produto -> quantidade."""
        lines = self._table_lines()
        return {name: _quantity(cell) for name, cell in (line.split("\t") for line in lines[1:-1])}

    @property
    def grand_total(self) -> int:
        return _quantity(self._table_lines()[-1].split("\t")[1])

    def _table_lines(self) -> list[str]:
        return self.find(DSTable, ProductsId.TABLE).to_text().split("\n")


def _group_quantities(table: DSTable) -> dict[str, int]:
    lines = table.to_text().split("\n")[1:]
    return {name: _quantity(cell) for cell, name in (line.split("\t") for line in lines)}


@pytest.fixture
def products(qtbot: QtBot, main_window) -> ProductsScreen:
    screen = ProductsScreen(qtbot, main_window)
    screen.open()
    screen.clear()
    return screen
