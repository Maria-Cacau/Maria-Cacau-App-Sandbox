"""Tela de Entregas (resumo do dia e pagamentos pendentes)."""

from dataclasses import dataclass
from datetime import date

import pytest
from mc_designsystem.components import (DSBarChart, DSDateInput, DSLabel,
                                        DSTable)
from pytestqt.qtbot import QtBot

from maria_cacau.core.ids import DeliveriesId
from maria_cacau.features.home.sub_features.delivery.domain.signals import \
    signals
from maria_cacau.features.home.sub_features.sidebar.domain.models import \
    SidebarItem

from ._report import ReportScreen


@dataclass(frozen=True)
class Pendency:
    number: str
    name: str
    delivery: str
    phone: str
    amount: str


class DeliveriesScreen(ReportScreen):
    _ids = DeliveriesId
    _signals = signals
    sidebar_item = SidebarItem.DELIVERIES

    def set_date(self, day: date) -> None:
        self.find(DSDateInput, DeliveriesId.DATE).set_date(day)

    @property
    def date(self) -> date:
        return self.find(DSDateInput, DeliveriesId.DATE).date

    @property
    def total_count(self) -> str:
        return self._stat_value(DeliveriesId.STAT_TOTAL)

    @property
    def pendent_count(self) -> str:
        return self._stat_value(DeliveriesId.STAT_PENDENT)

    @property
    def carriers_count(self) -> str:
        return self._stat_value(DeliveriesId.STAT_CARRIERS)

    @property
    def deliveries_by_type(self) -> dict[str, int]:
        """Barras do gráfico, na ordem em que aparecem: tipo de entrega -> pedidos."""
        chart = self.find(DSBarChart, DeliveriesId.CHART)
        return {item.label: int(item.value) for item in chart.items}

    @property
    def pendencies(self) -> list[Pendency]:
        """Linhas da tabela de pendências; vazia quando a tabela não aparece."""
        table = self.find(DSTable, DeliveriesId.TABLE)
        if not table.isVisible():
            return []
        lines = table.to_text().split("\n")[1:]
        return [Pendency(*line.split("\t")) for line in lines]

    @property
    def no_pendency_message(self) -> str | None:
        label = self.find(DSLabel, DeliveriesId.NO_PENDENT)
        return label.text() if label.isVisible() else None


@pytest.fixture
def deliveries(qtbot: QtBot, main_window):
    screen = DeliveriesScreen(qtbot, main_window)
    screen.open()
    screen.clear()
    yield screen
    screen.clear()
