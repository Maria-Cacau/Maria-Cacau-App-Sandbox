"""`OrdersService` e `OrdersMapper`: pedidos do período em ordem de entrega, pedido único e resposta JSON.

Cenários:
- período: ordenado pela data de entrega (nos dois formatos de ano), vazio sem pedidos;
- pedido único: encontrado, ou `OrderNotFoundError` com o número;
- resposta: total de pedidos e pedidos como dicionários.

Fora deste arquivo: a montagem de cada pedido (mapper) e a conversão numérica (repositório).
"""

import pytest

from maria_cacau_backend.data_source import SheetCols
from maria_cacau_backend.data_source.errors._errors import OrderNotFoundError
from maria_cacau_backend.features.orders import repository as repository_module
from maria_cacau_backend.features.orders.service import OrdersMapper, OrdersService
from tests.mocks.data_source import MockDataSource


def _row(number: str, date: str) -> dict[str, str]:
    return {SheetCols.ORDER: number, SheetCols.DELIVERY_DATE: date}


def _service(monkeypatch: pytest.MonkeyPatch, sheet: MockDataSource) -> OrdersService:
    monkeypatch.setattr(repository_module, "data_source", sheet)
    return OrdersService()


class TestOrdersServiceByPeriod:
    def test_orders_are_sorted_by_delivery_date(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """Ordem cronológica, não alfabética: 05/12/26 antes de 10/01/2027, que vem antes de 25/12/2026 no texto."""
        # Given
        rows = [_row("a", "10/01/2027"), _row("b", "25/12/2026"), _row("c", "05/12/26")]

        # When
        orders = _service(monkeypatch, MockDataSource(rows=rows)).get_by_period(
            "01/12/2026", "31/01/2027"
        )

        # Then
        assert [o.number for o in orders] == ["c", "b", "a"]

    def test_no_orders_gives_an_empty_list(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """Período sem pedidos devolve lista vazia."""
        # Given
        service = _service(monkeypatch, MockDataSource())

        # When
        orders = service.get_by_period("01/12/2026", "02/12/2026")

        # Then
        assert orders == []


class TestOrdersServiceByNumber:
    def test_returns_the_order(self, monkeypatch: pytest.MonkeyPatch) -> None:
        """O pedido encontrado vem montado."""
        # Given
        sheet = MockDataSource(by_number=_row("26766,0", "10/12/2026"))

        # When
        order = _service(monkeypatch, sheet).get_by_number("26766")

        # Then
        assert (order.number, order.delivery.date) == ("26766,0", "10/12/2026")

    def test_missing_order_raises_with_the_number(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """Número inexistente levanta o erro de pedido não encontrado, com o número pedido."""
        # Given
        service = _service(monkeypatch, MockDataSource(by_number=None))

        # When
        with pytest.raises(OrderNotFoundError) as raised:
            service.get_by_number("999")

        # Then
        assert raised.value.number == "999"


class TestOrdersMapper:
    def test_response_has_the_total_and_the_orders(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """ "total" conta os pedidos e cada um vira dicionário."""
        # Given
        rows = [_row("1", "10/12/2026"), _row("2", "11/12/2026")]
        orders = _service(monkeypatch, MockDataSource(rows=rows)).get_by_period(
            "10/12/2026", "11/12/2026"
        )

        # When
        response = OrdersMapper.to_response(orders)

        # Then
        assert response["total"] == 2
        assert [o["number"] for o in response["orders"]] == ["1", "2"]
        assert response["orders"][1]["delivery"]["date"] == "11/12/2026"

    def test_empty_response(self) -> None:
        """Sem pedidos: total zero e lista vazia."""
        # Given
        orders: list = []

        # When
        response = OrdersMapper.to_response(orders)

        # Then
        assert response == {"total": 0, "orders": []}

    def test_item_response_is_the_order_as_a_dict(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """Pedido único vira dicionário com os mesmos campos da lista."""
        # Given
        order = _service(
            monkeypatch, MockDataSource(by_number=_row("7", "10/12/2026"))
        ).get_by_number("7")

        # When
        response = OrdersMapper.to_item_response(order)

        # Then
        assert (response["number"], response["delivery"]["date"]) == ("7", "10/12/2026")
