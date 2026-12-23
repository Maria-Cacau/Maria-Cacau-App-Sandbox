"""`OrdersSummaryMapper`: resposta do backend vira os pedidos da tela.

Cenários:
- dois pedidos com valores diferentes em todos os campos, cada um com seus produtos;
- lista vazia.

Fora deste arquivo: a regra de soma (caso de uso) e o erro HTTP (repositório).
"""

from maria_cacau.features.home.sub_features.summary.data.mapper import (
    OrdersSummaryMapper,
)
from maria_cacau.features.home.sub_features.summary.domain.models import (
    OrderModel,
    ProductRowModel,
)
from tests.mocks.reports import json_response


def _payload(number: str, phone: str, kind: str, date: str, products: list[dict]) -> dict:
    return {
        "number": number, "customer": {"phone": phone},
        "delivery": {"type": kind, "date": date}, "products": products,
    }


class TestOrdersSummaryMapper:
    def test_maps_every_field_of_each_order(self) -> None:
        """Cada campo vem do lugar certo da resposta."""
        # Given
        response = json_response({"total": 2, "orders": [
            _payload("1", "11 1111", "Motoboy", "10/12/2026", [
                {"name": "Bolo", "quantity": 2}, {"name": "Ovo", "quantity": 7},
            ]),
            _payload("2", "21 2222", "Sedex", "11/12/2026", [{"name": "Trufa", "quantity": 1}]),
        ]})

        # When
        orders = OrdersSummaryMapper.from_response(response)

        # Then
        assert orders == [
            OrderModel("1", "11 1111", "Motoboy", "10/12/2026",
                       [ProductRowModel("Bolo", 2), ProductRowModel("Ovo", 7)]),
            OrderModel("2", "21 2222", "Sedex", "11/12/2026", [ProductRowModel("Trufa", 1)]),
        ]

    def test_no_orders(self) -> None:
        """Resposta sem pedidos dá lista vazia."""
        # Given
        response = json_response({"total": 0, "orders": []})

        # When
        orders = OrdersSummaryMapper.from_response(response)

        # Then
        assert orders == []
