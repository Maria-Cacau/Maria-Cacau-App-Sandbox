"""`PaymentsService` e `PaymentsMapper`: pedidos do dia com valor a pagar.

Cenários:
- pendente só quando falta pagar mais que zero: 0,01 e 10 entram; zero, negativo (pagou a mais), vazio
  e texto não entram;
- dia sem pedidos: lista vazia;
- cada pendente sai montado, com o valor que falta;
- resposta em JSON com o total.

Fora deste arquivo: a leitura da planilha (repositório) e a montagem completa do pedido (mapper).
"""

import pytest

from maria_cacau_backend.data_source import SheetCols
from maria_cacau_backend.features.orders.subfeatures.payments import (
    repository as repository_module,
)
from maria_cacau_backend.features.orders.subfeatures.payments.service import (
    PaymentsMapper,
    PaymentsService,
)
from tests.mocks.data_source import MockDataSource


def _service(monkeypatch: pytest.MonkeyPatch, amounts: list[str]) -> PaymentsService:
    rows = [
        {SheetCols.ORDER: str(n), SheetCols.AMOUNT_PENDENT: amount}
        for n, amount in enumerate(amounts)
    ]
    monkeypatch.setattr(repository_module, "data_source", MockDataSource(rows=rows))
    return PaymentsService()


class TestPaymentsServicePendent:
    @pytest.mark.parametrize(
        ("amount", "pendent"),
        [
            ("0,01", True),
            ("10,00", True),
            ("1.234,50", True),
            ("0,00", False),
            ("0", False),
            ("-0,01", False),
            ("-5,00", False),
            ("", False),
            ("abc", False),
        ],
    )
    def test_pendent_only_when_the_missing_amount_is_above_zero(
        self,
        monkeypatch: pytest.MonkeyPatch,
        amount: str,
        pendent: bool,
    ) -> None:
        """Zero é pago e negativo é pago a mais: só valor positivo é pendência."""
        # Given
        service = _service(monkeypatch, [amount])

        # When
        orders = service.get_pendent("06/12/2026")

        # Then
        assert (len(orders) == 1) is pendent

    def test_only_the_pendent_ones_are_returned_in_order(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """Entre pagos e pendentes, só os pendentes saem, com o valor que falta e na ordem da planilha."""
        # Given
        service = _service(monkeypatch, ["10,50", "0,00", "-3,00", "2,25"])

        # When
        orders = service.get_pendent("06/12/2026")

        # Then
        assert [(o.number, o.financial.amount_pendent) for o in orders] == [
            ("0", 10.5),
            ("3", 2.25),
        ]

    def test_day_without_orders(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """Sem pedidos a lista é vazia."""
        # Given
        service = _service(monkeypatch, [])

        # When
        orders = service.get_pendent("06/12/2026")

        # Then
        assert orders == []


class TestPaymentsMapper:
    def test_response_has_the_total_and_the_orders(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """ "total" conta os pendentes e cada um vira dicionário."""
        # Given
        orders = _service(monkeypatch, ["5,00", "7,50"]).get_pendent("06/12/2026")

        # When
        response = PaymentsMapper.to_response(orders)

        # Then
        assert response["total"] == 2
        assert [o["financial"]["amount_pendent"] for o in response["orders"]] == [
            5.0,
            7.5,
        ]

    def test_empty_response(self) -> None:
        """Sem pendentes: total zero e lista vazia."""
        # Given
        orders: list = []

        # When
        response = PaymentsMapper.to_response(orders)

        # Then
        assert response == {"total": 0, "orders": []}
