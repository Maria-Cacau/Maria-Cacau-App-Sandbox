"""`MetaConversionRepository`: chamadas ao backend, aviso de requisição em andamento e erros.

Cenários:
- `get_order`: GET do pedido com o número escapado na URL; o corpo vira o pedido da tela;
- `send`: PUT da conversão do pedido, sem retorno;
- erro do backend (JSON com código e mensagens, ou corpo que não é JSON) vira `ErrorModel`;
- cada chamada avisa o início e o fim da requisição do serviço da Meta, também quando falha.

Fora deste arquivo: leitura do corpo (mapper).
"""

from collections.abc import Iterator

import pytest

from maria_cacau.core.bus import bus
from maria_cacau.core.error import ErrorModel
from maria_cacau.core.network import HTTPMethod
from maria_cacau.core.network import _config as network
from maria_cacau.core.services import Services
from maria_cacau.features.home.sub_features.meta_conversion.data import (
    MetaConversionRepository,
)
from tests.mocks.meta import ClientStub, http_response

ORDER_BODY = {
    "number": "91001,0",
    "customer": {"name": "Cliente Um"},
    "financial": {"total": 25.0, "payments": []},
    "delivery": {},
}


@pytest.fixture
def signals() -> Iterator[list[tuple[str, Services]]]:
    seen: list[tuple[str, Services]] = []

    def on_started(service: Services) -> None:
        seen.append(("started", service))

    def on_finished(service: Services) -> None:
        seen.append(("finished", service))

    bus.request_started.connect(on_started)
    bus.request_finished.connect(on_finished)
    yield seen
    bus.request_started.disconnect(on_started)
    bus.request_finished.disconnect(on_finished)


def use_client(client: ClientStub) -> ClientStub:
    network.override(client)
    return client


class TestMetaConversionRepositoryGetOrder:
    def test_requests_the_order_and_maps_the_body(self) -> None:
        """A tela recebe o pedido que o backend devolveu para aquele número."""
        # Given
        client = use_client(ClientStub(http_response(200, ORDER_BODY)))

        # When
        order = MetaConversionRepository().get_order("91001,0")

        # Then
        assert order.number == "91001,0"
        [request] = client.requests
        assert request.method is HTTPMethod.GET
        assert request.path == "/orders/91001%2C0"

    @pytest.mark.parametrize(("number", "path"), [
        ("91001,0", "/orders/91001%2C0"),
        ("26/512", "/orders/26%2F512"),
        ("a b", "/orders/a%20b"),
    ])
    def test_number_is_escaped_in_the_path(self, number: str, path: str) -> None:
        """Número digitado com barra ou espaço não muda a rota."""
        # Given
        client = use_client(ClientStub(http_response(200, ORDER_BODY)))

        # When
        MetaConversionRepository().get_order(number)

        # Then
        assert client.requests[0].path == path


class TestMetaConversionRepositorySend:
    def test_puts_the_conversion_of_the_order(self) -> None:
        """O envio é um PUT na rota de conversão do pedido."""
        # Given
        client = use_client(ClientStub(http_response(204)))

        # When
        result = MetaConversionRepository().send("91001,1")

        # Then
        assert result is None
        [request] = client.requests
        assert request.method is HTTPMethod.PUT
        assert request.path == "/orders/91001%2C1/conversion"


class TestMetaConversionRepositoryErrors:
    @pytest.mark.parametrize("operation", ["get_order", "send"])
    def test_backend_error_becomes_error_model(self, operation: str) -> None:
        """O erro do backend chega à tela com o código e as mensagens dele."""
        # Given
        error = {"code": "CV04", "user_message": "Fora do prazo.", "dev_message": "Window."}
        use_client(ClientStub(http_response(422, error)))

        # When / Then
        with pytest.raises(ErrorModel) as raised:
            getattr(MetaConversionRepository(), operation)("91001,0")
        assert (raised.value.code, raised.value.user_message, raised.value.dev_message) == (
            "CV04", "Fora do prazo.", "Window.",
        )

    def test_body_that_is_not_json_becomes_http_error(self) -> None:
        """Erro sem JSON vira o erro genérico com o status da resposta."""
        # Given
        use_client(ClientStub(http_response(502, b"<html>bad gateway</html>")))

        # When / Then
        with pytest.raises(ErrorModel) as raised:
            MetaConversionRepository().send("91001,0")
        assert raised.value.code == "HTTP502"


class TestMetaConversionRepositoryProgress:
    def test_success_announces_start_then_finish(self, signals: list[tuple[str, Services]]) -> None:
        """A tela mostra o andamento: início e fim do serviço da Meta, nessa ordem."""
        # Given
        use_client(ClientStub(http_response(200, ORDER_BODY)))

        # When
        MetaConversionRepository().get_order("91001,0")

        # Then
        assert signals == [("started", Services.META_CONVERSION), ("finished", Services.META_CONVERSION)]

    def test_failure_still_announces_the_finish(self, signals: list[tuple[str, Services]]) -> None:
        """Se a chamada falha o andamento termina mesmo assim, ou a tela ficaria presa."""
        # Given
        use_client(ClientStub(http_response(500, {"code": "X", "user_message": "u", "dev_message": "d"})))

        # When
        with pytest.raises(ErrorModel):
            MetaConversionRepository().send("91001,0")

        # Then
        assert signals == [("started", Services.META_CONVERSION), ("finished", Services.META_CONVERSION)]
