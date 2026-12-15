"""`API`: monta a request, chama o client configurado e separa sucesso de erro.

Cenários:
- a request sai com o path, o método, o corpo e a query que a subclasse definiu; o padrão é GET sem corpo;
- sucesso devolve a resposta do client; `entity` monta o tipo com o JSON;
- status fora de 2xx levanta `HTTPResponseError` com o status e a resposta;
- sem client configurado, `call` levanta `NetworkNotConfiguredError` e nada é enviado;
- override do client vale na chamada.

Fora deste arquivo: o formato do erro devolvido pelo backend (`test_error_mapper.py`) e o que cada rota
responde (testes de rota).
"""

from dataclasses import dataclass

import pytest

from maria_cacau.core.network import (API, HTTPMethod, HTTPResponseError,
                                      _config, configure, override)
from maria_cacau.core.network._errors import NetworkNotConfiguredError
from tests.mocks.network import RecordingClient, json_response


@pytest.fixture(autouse=True)
def clean_config(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(_config, "_active_client", None)
    monkeypatch.setattr(_config, "_override_client", None)


class OrdersAPI(API):
    path = "/orders"


class SaveAPI(API):
    path = "/orders/91001,0/conversion"

    def __init__(self) -> None:
        super().__init__()
        self.parameters.method = HTTPMethod.PUT
        self.parameters.body = {"force": True}
        self.parameters.params = {"start": "01/12/2026", "end": "13/12/2026"}


@dataclass
class Item:
    total: int
    name: str


class TestAPIRequest:
    def test_default_request_is_get_without_body(self) -> None:
        """Sem ajuste, a request é um GET só com o path."""
        # Given
        client = RecordingClient()
        configure(client)

        # When
        OrdersAPI().call()

        # Then
        request = client.requests[0]
        assert (request.path, request.method, request.body, request.params) == ("/orders", HTTPMethod.GET, None, None)

    def test_request_carries_method_body_and_query(self) -> None:
        """Método, corpo e query definidos pela subclasse chegam ao client."""
        # Given
        client = RecordingClient()
        configure(client)

        # When
        SaveAPI().call()

        # Then
        request = client.requests[0]
        assert request.path == "/orders/91001,0/conversion"
        assert request.method == "PUT"
        assert request.body == {"force": True}
        assert request.params == {"start": "01/12/2026", "end": "13/12/2026"}

    def test_each_instance_has_its_own_parameters(self) -> None:
        """Uma API alterada não contamina outra instância."""
        # Given
        first, second = OrdersAPI(), OrdersAPI()

        # When
        first.parameters.params = {"a": "1"}

        # Then
        assert second.parameters.params is None


class TestAPIResponse:
    def test_success_returns_client_response(self) -> None:
        """A resposta 2xx do client é devolvida como veio."""
        # Given
        response = json_response(201, {"ok": True})
        configure(RecordingClient(response))

        # When
        result = OrdersAPI().call()

        # Then
        assert result is response

    @pytest.mark.parametrize("status", [300, 400, 404, 429, 500, 503])
    def test_error_status_raises_with_status_and_response(self, status: int) -> None:
        """Status fora de 2xx levanta o erro, com o status e a resposta para o chamador ler o corpo."""
        # Given
        response = json_response(status, {"code": "DS10"})
        configure(RecordingClient(response))

        # When
        with pytest.raises(HTTPResponseError) as error:
            OrdersAPI().call()

        # Then
        assert error.value.status_code == status
        assert error.value.response is response
        assert str(error.value) == f"HTTP {status}"

    @pytest.mark.parametrize("payload", [{"total": 3, "name": "a"}, {"total": 9, "name": "b"}])
    def test_entity_builds_type_from_json(self, payload: dict) -> None:
        """`entity` monta o tipo com os campos do JSON, qualquer que seja o valor."""
        # Given
        configure(RecordingClient(json_response(200, payload)))

        # When
        item = OrdersAPI().entity(Item)

        # Then
        assert item == Item(**payload)

    def test_entity_of_error_response_raises(self) -> None:
        """`entity` também falha em resposta de erro, sem montar o tipo."""
        # Given
        configure(RecordingClient(json_response(500, {"total": 1, "name": "x"})))

        # When / Then
        with pytest.raises(HTTPResponseError):
            OrdersAPI().entity(Item)


class TestAPIClientChoice:
    def test_call_before_configure_raises_and_sends_nothing(self) -> None:
        """Usar a API antes de configurar a rede falha com o erro de orientação."""
        # Given / When / Then
        with pytest.raises(NetworkNotConfiguredError):
            OrdersAPI().call()

    def test_override_is_used_instead_of_configured(self) -> None:
        """Com override ativo, a request vai para ele e não para o client configurado."""
        # Given
        configured, overriding = RecordingClient(), RecordingClient()
        configure(configured)
        override(overriding)

        # When
        OrdersAPI().call()

        # Then
        assert (len(configured.requests), len(overriding.requests)) == (0, 1)
