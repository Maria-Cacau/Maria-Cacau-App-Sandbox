"""`DeliveriesRepository`: pedidos de uma data como DataFrame bruto.

Cenários:
- a data chega à planilha;
- sem pedidos: DataFrame vazio;
- valores ficam como texto, sem conversão numérica.

Fora deste arquivo: a contagem por tipo (serviço).
"""

import pytest

from maria_cacau_backend.data_source import SheetCols
from maria_cacau_backend.features.orders.subfeatures.deliveries import (
    repository as repository_module,
)
from maria_cacau_backend.features.orders.subfeatures.deliveries.repository import (
    DeliveriesRepository,
)
from tests.mocks.data_source import MockDataSource


class TestDeliveriesRepository:
    def test_asks_the_sheet_for_the_date_and_keeps_text(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """A data chega à planilha e "1.234,56" continua texto."""
        # Given
        sheet = MockDataSource(
            rows=[{SheetCols.DELIVERY_TYPE: "Motoboy", SheetCols.TOTAL: "1.234,56"}]
        )
        monkeypatch.setattr(repository_module, "data_source", sheet)

        # When
        frame = DeliveriesRepository().get_by_date("06/12/2026")

        # Then
        assert sheet.calls == [("date", "06/12/2026")]
        assert frame.iloc[0].to_dict() == {
            SheetCols.DELIVERY_TYPE: "Motoboy",
            SheetCols.TOTAL: "1.234,56",
        }

    def test_no_orders_gives_an_empty_frame(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """Data sem pedidos devolve DataFrame vazio."""
        # Given
        monkeypatch.setattr(repository_module, "data_source", MockDataSource())

        # When
        frame = DeliveriesRepository().get_by_date("06/12/2026")

        # Then
        assert frame.empty
