"""`DeliveriesService` e `DeliveriesMapper`: pedidos do dia contados por tipo de entrega.

Cenários:
- contagem por tipo, do maior para o menor, com únicos e total;
- dia sem pedidos: tudo zero;
- resposta em JSON.

Fora deste arquivo: a leitura da planilha (repositório) e a tela que mostra a contagem.
"""

import pytest

from maria_cacau_backend.data_source import SheetCols
from maria_cacau_backend.features.orders.subfeatures.deliveries import (
    repository as repository_module,
)
from maria_cacau_backend.features.orders.subfeatures.deliveries.models import (
    DeliveriesSummary,
    DeliveryTypeCount,
)
from maria_cacau_backend.features.orders.subfeatures.deliveries.service import (
    DeliveriesMapper,
    DeliveriesService,
)
from tests.mocks.data_source import MockDataSource


def _service(monkeypatch: pytest.MonkeyPatch, types: list[str]) -> DeliveriesService:
    rows = [{SheetCols.DELIVERY_TYPE: kind} for kind in types]
    monkeypatch.setattr(repository_module, "data_source", MockDataSource(rows=rows))
    return DeliveriesService()


class TestDeliveriesService:
    def test_counts_orders_per_type(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """Seis pedidos em três tipos: contagem de cada um, únicos e total."""
        # Given
        service = _service(
            monkeypatch,
            ["Sedex", "Fábrica", "Motoboy", "Fábrica", "Motoboy", "Motoboy"],
        )

        # When
        summary = service.get_by_date("06/12/2026")

        # Then
        assert summary == DeliveriesSummary(
            unique=3,
            total=6,
            deliveries=[
                DeliveryTypeCount("Motoboy", 3),
                DeliveryTypeCount("Fábrica", 2),
                DeliveryTypeCount("Sedex", 1),
            ],
        )

    def test_a_single_type(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """Um tipo só: um único e total igual à contagem."""
        # Given
        service = _service(monkeypatch, ["Sedex"] * 4)

        # When
        summary = service.get_by_date("06/12/2026")

        # Then
        assert (summary.unique, summary.total, summary.deliveries) == (
            1,
            4,
            [DeliveryTypeCount("Sedex", 4)],
        )

    def test_day_without_orders(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """Sem pedidos tudo é zero."""
        # Given
        service = _service(monkeypatch, [])

        # When
        summary = service.get_by_date("06/12/2026")

        # Then
        assert summary == DeliveriesSummary(unique=0, total=0, deliveries=[])


class TestDeliveriesMapper:
    def test_response_is_a_plain_dict(self) -> None:
        """A resposta traz únicos, total e os tipos como dicionários."""
        # Given
        summary = DeliveriesSummary(
            unique=1, total=2, deliveries=[DeliveryTypeCount("Sedex", 2)]
        )

        # When
        response = DeliveriesMapper.to_response(summary)

        # Then
        assert response == {
            "unique": 1,
            "total": 2,
            "deliveries": [{"type": "Sedex", "count": 2}],
        }
