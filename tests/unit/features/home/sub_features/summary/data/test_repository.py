"""`SummaryRepository`: chama o backend, converte erro HTTP no erro do app e sempre avisa o fim da requisição.

Cenários:
- sucesso: pedidos mapeados, caminho e período enviados, início e fim avisados;
- erro HTTP com corpo JSON: o erro do backend, e o fim avisado;
- erro HTTP com corpo que não é JSON, ou JSON sem os campos: erro genérico/padrão, e o fim avisado;
- falha antes da resposta: segue como está, e o fim avisado.

Fora deste arquivo: o mapeamento dos campos (arquivo do mapper) e a soma dos produtos.
"""

from collections.abc import Iterator

import pytest

from maria_cacau.core.error import ErrorModel
from maria_cacau.core.network import HTTPRequestError, override
from maria_cacau.core.services import Services
from maria_cacau.features.home.sub_features.summary.data.repository import \
    SummaryRepository
from tests.mocks.reports import (MockHTTPClient, RequestSignals, failing,
                                 json_response, raw_response)


@pytest.fixture
def signals() -> Iterator[RequestSignals]:
    spy = RequestSignals()
    yield spy
    spy.close()


class TestSummaryRepository:
    def test_success_maps_orders_and_sends_the_period(self, signals: RequestSignals) -> None:
        """A busca vai para /orders com início e fim, e a resposta vira pedidos."""
        # Given
        client = MockHTTPClient(json_response({"orders": [{
            "number": "7", "customer": {"phone": "11 9"},
            "delivery": {"type": "Sedex", "date": "10/12/2026"},
            "products": [{"name": "Bolo", "quantity": 3}],
        }]}), events=signals.events)
        override(client)

        # When
        orders = SummaryRepository().get_by_period("10/12/2026", "12/12/2026")

        # Then
        assert [(o.number, o.products[0].quantity) for o in orders] == [("7", 3)]
        assert [(r.path, r.params) for r in client.requests] == [
            ("/orders", {"start": "10/12/2026", "end": "12/12/2026"})
        ]
        assert signals.events == [
            ("started", Services.SUMMARY), ("call", "/orders"), ("finished", Services.SUMMARY)]

    def test_http_error_becomes_the_backend_error(self, signals: RequestSignals) -> None:
        """O código e as mensagens do corpo do erro chegam à tela, e o fim da requisição é avisado."""
        # Given
        body = b'{"code": "DS22", "user_message": "Nao achou.", "dev_message": "detalhe"}'
        override(MockHTTPClient(raw_response(body, 404), events=signals.events))

        # When
        with pytest.raises(ErrorModel) as raised:
            SummaryRepository().get_by_period("10/12/2026", "12/12/2026")

        # Then
        assert (raised.value.code, raised.value.user_message, raised.value.dev_message) == (
            "DS22", "Nao achou.", "detalhe")
        assert signals.events == [
            ("started", Services.SUMMARY), ("call", "/orders"), ("finished", Services.SUMMARY)]

    def test_error_body_without_json_becomes_the_generic_http_error(self, signals: RequestSignals) -> None:
        """Corpo de erro que não é JSON dá o erro genérico com o status."""
        # Given
        override(MockHTTPClient(raw_response(b"<html>boom</html>", 502)))

        # When
        with pytest.raises(ErrorModel) as raised:
            SummaryRepository().get_by_period("10/12/2026", "12/12/2026")

        # Then
        assert raised.value.code == "HTTP502"
        assert signals.events[-1] == ("finished", Services.SUMMARY)

    def test_error_json_without_fields_gets_the_defaults(self, signals: RequestSignals) -> None:
        """JSON de erro sem código nem mensagens usa os padrões."""
        # Given
        override(MockHTTPClient(raw_response(b"{}", 500)))

        # When
        with pytest.raises(ErrorModel) as raised:
            SummaryRepository().get_by_period("10/12/2026", "12/12/2026")

        # Then
        assert (raised.value.code, raised.value.user_message, raised.value.dev_message) == (
            "NET", "Erro inesperado.", "HTTP 500")
        assert signals.events[-1] == ("finished", Services.SUMMARY)

    def test_failure_before_the_response_still_finishes_the_request(self, signals: RequestSignals) -> None:
        """Sem conexão o erro segue e a tela não fica esperando."""
        # Given
        client = MockHTTPClient(json_response({}), events=signals.events)
        client.execute = failing(HTTPRequestError("sem rede"))
        override(client)

        # When
        with pytest.raises(HTTPRequestError):
            SummaryRepository().get_by_period("10/12/2026", "12/12/2026")

        # Then
        assert signals.events == [("started", Services.SUMMARY), ("finished", Services.SUMMARY)]
