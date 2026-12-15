"""`OrdersRepository` (entregas): chama o backend, converte erro HTTP no erro do app e sempre avisa o fim.

Cenários, para as entregas e para os pagamentos pendentes:
- sucesso: resposta mapeada, caminho e data enviados, e a ordem início, chamada, fim com o serviço certo;
- erro HTTP com corpo JSON: o erro do backend, e o fim avisado;
- erro HTTP sem corpo JSON: erro genérico com o status, e o fim avisado;
- falha antes da resposta (sem rede): o erro segue como está e o fim é avisado.

Fora deste arquivo: o mapeamento dos campos e a conversão do corpo de erro em detalhe (arquivo do resumo).
"""

from collections.abc import Callable, Iterator

import pytest

from maria_cacau.core.error import ErrorModel
from maria_cacau.core.network import HTTPRequestError, override
from maria_cacau.core.services import Services
from maria_cacau.features.home.sub_features.delivery.data.repository import \
    OrdersRepository
from tests.mocks.reports import (MockHTTPClient, RequestSignals, failing,
                                 json_response, raw_response)

DELIVERIES_BODY = {"unique": 1, "total": 4, "deliveries": [{"type": "Motoboy", "count": 4}]}
PAYMENTS_BODY = {"total": 1, "orders": [{
    "number": "9", "customer": {"name": "Ana", "phone": "11 9"},
    "delivery": {"type": "Sedex"}, "financial": {"amount_pendent": 12.5},
}]}

CASES = [
    pytest.param(OrdersRepository.get_deliveries, "/orders/deliveries", Services.DELIVERY,
                 DELIVERIES_BODY, id="deliveries"),
    pytest.param(OrdersRepository.get_pendent_payments, "/orders/payments-pendent", Services.PAYMENTS,
                 PAYMENTS_BODY, id="payments"),
]


@pytest.fixture
def signals() -> Iterator[RequestSignals]:
    spy = RequestSignals()
    yield spy
    spy.close()


class TestOrdersRepository:
    @pytest.mark.parametrize(("call", "path", "service", "body"), CASES)
    def test_success_sends_the_date_and_announces_the_request(
        self, signals: RequestSignals, call: Callable, path: str, service: Services, body: dict,
    ) -> None:
        """A busca vai ao caminho certo com a data, devolve o resultado e avisa início e fim."""
        # Given
        client = MockHTTPClient(json_response(body), events=signals.events)
        override(client)

        # When
        result = call(OrdersRepository(), "06/12/26")

        # Then
        assert result
        assert [(r.path, r.params) for r in client.requests] == [(path, {"date": "06/12/26"})]
        assert signals.events == [("started", service), ("call", path), ("finished", service)]

    @pytest.mark.parametrize(("call", "path", "service", "body"), CASES)
    def test_http_error_becomes_the_backend_error(
        self, signals: RequestSignals, call: Callable, path: str, service: Services, body: dict,
    ) -> None:
        """O erro do corpo chega à tela e o fim da requisição é avisado mesmo assim."""
        # Given
        error_body = b'{"code": "DS99", "user_message": "Falhou.", "dev_message": "x"}'
        override(MockHTTPClient(raw_response(error_body, 500), events=signals.events))

        # When
        with pytest.raises(ErrorModel) as raised:
            call(OrdersRepository(), "06/12/26")

        # Then
        assert (raised.value.code, raised.value.user_message) == ("DS99", "Falhou.")
        assert signals.events == [("started", service), ("call", path), ("finished", service)]

    @pytest.mark.parametrize(("call", "path", "service", "body"), CASES)
    def test_error_without_json_becomes_the_generic_error(
        self, signals: RequestSignals, call: Callable, path: str, service: Services, body: dict,
    ) -> None:
        """Corpo de erro que não é JSON dá o erro genérico com o status."""
        # Given
        override(MockHTTPClient(raw_response(b"gateway", 503), events=signals.events))

        # When
        with pytest.raises(ErrorModel) as raised:
            call(OrdersRepository(), "06/12/26")

        # Then
        assert raised.value.code == "HTTP503"
        assert signals.events == [("started", service), ("call", path), ("finished", service)]

    @pytest.mark.parametrize(("call", "path", "service", "body"), CASES)
    def test_failure_before_the_response_still_finishes_the_request(
        self, signals: RequestSignals, call: Callable, path: str, service: Services, body: dict,
    ) -> None:
        """Sem conexão o erro segue como está e o fim da requisição é avisado."""
        # Given
        client = MockHTTPClient(json_response(body), events=signals.events)
        client.execute = failing(HTTPRequestError("sem rede"))
        override(client)

        # When
        with pytest.raises(HTTPRequestError):
            call(OrdersRepository(), "06/12/26")

        # Then
        assert signals.events == [("started", service), ("finished", service)]
