"""`DeliveriesMapper` e `PaymentsMapper`: resposta do backend vira os models da tela de entregas.

Cenários:
- entregas: únicos, total e a lista de tipos com quantidade;
- pagamentos: dois pedidos com valores diferentes em todos os campos; lista vazia.

Fora deste arquivo: o filtro de pendência (backend) e o erro HTTP (repositório).
"""

from maria_cacau.features.home.sub_features.delivery.data.mapper import (
    DeliveriesMapper,
    PaymentsMapper,
)
from maria_cacau.features.home.sub_features.delivery.domain.models import (
    DeliveriesSummary,
    DeliveryCount,
    PendentRowModel,
)
from tests.mocks.reports import json_response


def _order(number: str, name: str, phone: str, kind: str, amount: float) -> dict:
    return {
        "number": number, "customer": {"name": name, "phone": phone},
        "delivery": {"type": kind}, "financial": {"amount_pendent": amount},
    }


class TestDeliveriesMapper:
    def test_maps_the_summary(self) -> None:
        """Cada número e cada tipo vêm do campo certo."""
        # Given
        response = json_response({"unique": 2, "total": 7, "deliveries": [
            {"type": "Motoboy", "count": 5}, {"type": "Sedex", "count": 2},
        ]})

        # When
        summary = DeliveriesMapper.from_response(response)

        # Then
        assert summary == DeliveriesSummary(
            unique=2, total=7,
            deliveries=[DeliveryCount("Motoboy", 5), DeliveryCount("Sedex", 2)],
        )


class TestPaymentsMapper:
    def test_maps_each_pendent_order(self) -> None:
        """Número, nome, telefone, tipo e valor de cada pedido."""
        # Given
        response = json_response({"total": 2, "orders": [
            _order("1", "Ana", "11 1111", "Motoboy", 25.5),
            _order("2", "Bia", "21 2222", "Sedex", 0.1),
        ]})

        # When
        rows = PaymentsMapper.from_response(response)

        # Then
        assert rows == [
            PendentRowModel("1", "Ana", "11 1111", "Motoboy", 25.5),
            PendentRowModel("2", "Bia", "21 2222", "Sedex", 0.1),
        ]

    def test_no_orders(self) -> None:
        """Sem pendências a lista é vazia."""
        # Given
        response = json_response({"total": 0, "orders": []})

        # When
        rows = PaymentsMapper.from_response(response)

        # Then
        assert rows == []
