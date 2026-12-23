"""Rotas de pedidos e suas subfeatures: parâmetros, status e a trava de fonte não configurada.

Cenários:
- `GET /orders` entrega `start` e `end` ao serviço; sem eles entrega `None`; responde 200 com total e lista;
- `GET /orders/<n>` entrega o número do caminho e responde 200 com o pedido;
- `GET /orders/payments-pendent` e `GET /orders/deliveries` vão para a sua rota (não para `<n>`) com `date`;
- `PUT /orders/<n>/conversion` entrega o número e responde 204 sem corpo;
- fonte de dados não pronta: todas as rotas de pedidos respondem 503 `DS18` sem chamar o serviço; as de
  autenticação e planilha seguem funcionando;
- erro do serviço responde o status do erro (pedido inexistente 404).

Fora deste arquivo: o conteúdo montado pelos serviços e a regra dos 7 dias do envio.
"""

from dataclasses import dataclass

import pytest

from maria_cacau_backend import Environment, HTTPMethod, HTTPRequest
from maria_cacau_backend._server import BackendServer
from maria_cacau_backend.data_source.errors._errors import OrderNotFoundError
from maria_cacau_backend.features.auth import route as auth_route
from maria_cacau_backend.features.orders import route
from maria_cacau_backend.features.orders.subfeatures.conversion import (
    route as conversion_route,
)
from maria_cacau_backend.features.orders.subfeatures.deliveries import (
    route as deliveries_route,
)
from maria_cacau_backend.features.orders.subfeatures.deliveries.models import (
    DeliveriesSummary,
)
from maria_cacau_backend.features.orders.subfeatures.payments import (
    route as payments_route,
)
from tests.mocks.network import CallSpy, DataSourceStub


@dataclass
class Row:
    number: str


@pytest.fixture(autouse=True)
def ready_data_source(monkeypatch) -> None:
    monkeypatch.setattr(route, "data_source", DataSourceStub(ready=True))


def get(path: str, params: dict | None = None, method: HTTPMethod = HTTPMethod.GET):
    return BackendServer(Environment.TEST).execute(
        HTTPRequest(path=path, method=method, params=params)
    )


class TestOrdersRoute:
    @pytest.mark.parametrize(
        ("start", "end"), [("01/12/2026", "13/12/2026"), ("05/01/2027", "06/01/2027")]
    )
    def test_list_passes_period_and_answers_200(
        self, monkeypatch, start: str, end: str
    ) -> None:
        """Início e fim da query chegam ao serviço e a resposta traz total e lista."""
        # Given
        spy = CallSpy(result=[Row("1,0"), Row("2,0")])
        monkeypatch.setattr(route, "_service", spy)
        monkeypatch.setattr(
            route.OrdersMapper,
            "to_response",
            staticmethod(lambda r: {"total": len(r), "orders": [x.number for x in r]}),
        )

        # When
        response = get("/orders", {"start": start, "end": end})

        # Then
        assert spy.calls == [("get_by_period", (start, end))]
        assert (response.status_code, response.json()) == (
            200,
            {"total": 2, "orders": ["1,0", "2,0"]},
        )

    def test_list_without_period_passes_none(self, monkeypatch) -> None:
        """Sem query, o serviço recebe vazio nos dois campos e valida."""
        # Given
        spy = CallSpy(result=[])
        monkeypatch.setattr(route, "_service", spy)

        # When
        response = get("/orders")

        # Then
        assert spy.calls == [("get_by_period", (None, None))]
        assert (response.status_code, response.json()) == (
            200,
            {"total": 0, "orders": []},
        )

    @pytest.mark.parametrize("number", ["91001,0", "26512,1"])
    def test_single_order_passes_path_number_and_answers_200(
        self, monkeypatch, number: str
    ) -> None:
        """O número do caminho chega ao serviço e o pedido volta no corpo."""
        # Given
        spy = CallSpy(result=Row(number))
        monkeypatch.setattr(route, "_service", spy)

        # When
        response = get(f"/orders/{number}")

        # Then
        assert spy.calls == [("get_by_number", (number,))]
        assert (response.status_code, response.json()) == (200, {"number": number})

    def test_unknown_order_answers_404(self, monkeypatch) -> None:
        """Pedido inexistente responde 404 com o código do pedido não encontrado."""
        # Given
        monkeypatch.setattr(route, "_service", CallSpy(error=OrderNotFoundError("9,0")))

        # When
        response = get("/orders/9,0")

        # Then
        assert (response.status_code, response.json()["code"]) == (404, "DS22")


class TestOrdersSubfeatureRoutes:
    @pytest.mark.parametrize("date", ["13/12/2026", "01/01/2027"])
    def test_payments_pendent_passes_date(self, monkeypatch, date: str) -> None:
        """A rota de pagamentos pendentes é atendida por ela mesma, não por `/orders/<n>`."""
        # Given
        spy = CallSpy(result=[])
        monkeypatch.setattr(payments_route, "_service", spy)
        orders_spy = CallSpy(result=Row("x"))
        monkeypatch.setattr(route, "_service", orders_spy)

        # When
        response = get("/orders/payments-pendent", {"date": date})

        # Then
        assert spy.calls == [("get_pendent", (date,))]
        assert orders_spy.calls == []
        assert (response.status_code, response.json()) == (
            200,
            {"total": 0, "orders": []},
        )

    def test_deliveries_passes_date(self, monkeypatch) -> None:
        """A rota de entregas recebe a data e responde 200 com o resumo."""
        # Given
        spy = CallSpy(result=DeliveriesSummary(unique=0, total=0, deliveries=[]))
        monkeypatch.setattr(deliveries_route, "_service", spy)
        orders_spy = CallSpy(result=Row("x"))
        monkeypatch.setattr(route, "_service", orders_spy)

        # When
        response = get("/orders/deliveries", {"date": "13/12/2026"})

        # Then
        assert spy.calls == [("get_by_date", ("13/12/2026",))]
        assert orders_spy.calls == []
        assert (response.status_code, response.json()) == (
            200,
            {"unique": 0, "total": 0, "deliveries": []},
        )

    def test_payments_and_deliveries_without_date_pass_none(self, monkeypatch) -> None:
        """Sem `date`, os serviços recebem vazio e validam."""
        # Given
        payments = CallSpy(result=[])
        deliveries = CallSpy(result=DeliveriesSummary(unique=0, total=0, deliveries=[]))
        monkeypatch.setattr(payments_route, "_service", payments)
        monkeypatch.setattr(deliveries_route, "_service", deliveries)

        # When
        get("/orders/payments-pendent")
        get("/orders/deliveries")

        # Then
        assert payments.calls == [("get_pendent", (None,))]
        assert deliveries.calls == [("get_by_date", (None,))]

    @pytest.mark.parametrize("number", ["91001,0", "26512,1"])
    def test_conversion_passes_number_and_answers_204(
        self, monkeypatch, number: str
    ) -> None:
        """O envio recebe o número do caminho e responde 204 sem corpo."""
        # Given
        spy = CallSpy()
        monkeypatch.setattr(conversion_route, "_service", spy)

        # When
        response = get(f"/orders/{number}/conversion", method=HTTPMethod.PUT)

        # Then
        assert spy.calls == [("send", (number,))]
        assert (response.status_code, response.body) == (204, b"")


class TestOrdersNotReady:
    @pytest.mark.parametrize(
        ("path", "method", "service"),
        [
            ("/orders", HTTPMethod.GET, route),
            ("/orders/91001,0", HTTPMethod.GET, route),
            ("/orders/payments-pendent", HTTPMethod.GET, payments_route),
            ("/orders/deliveries", HTTPMethod.GET, deliveries_route),
            ("/orders/91001,0/conversion", HTTPMethod.PUT, conversion_route),
        ],
    )
    def test_not_ready_answers_503_without_calling_service(
        self, monkeypatch, path: str, method: HTTPMethod, service
    ) -> None:
        """Sem credencial e planilha, toda rota de pedidos responde 503 e não chega ao serviço."""
        # Given
        spy = CallSpy(result=[])
        monkeypatch.setattr(service, "_service", spy)
        monkeypatch.setattr(route, "data_source", DataSourceStub(ready=False))

        # When
        response = get(path, method=method)

        # Then
        assert (response.status_code, response.json()["code"]) == (503, "DS18")
        assert spy.calls == []

    def test_auth_routes_do_not_require_ready_data_source(self, monkeypatch) -> None:
        """Conectar é o que deixa a fonte pronta: a trava não vale para `/auth`."""
        # Given
        monkeypatch.setattr(route, "data_source", DataSourceStub(ready=False))
        monkeypatch.setattr(auth_route, "_service", CallSpy())

        # When
        response = get("/auth", method=HTTPMethod.DELETE)

        # Then
        assert response.status_code == 204
