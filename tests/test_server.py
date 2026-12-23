"""`BackendServer`: a ponte entre a request interna e o app Flask, e a tradução de toda falha em resposta.

Cenários:
- a request chega à rota pelo método e caminho; a resposta volta com status, cabeçalhos e corpo;
- falha da fonte de dados responde o status da tabela e o corpo com código e mensagens;
- `BackendError` levantado direto responde o próprio status;
- exceção inesperada nunca sai do servidor: responde 500 `SERVER_ERROR`, sem o texto da exceção no campo do usuário;
- o ambiente do construtor chega aos repositórios: produção chama o ViaCEP real e teste só o falso; sem
  argumento é produção;
- uso da API da planilha: um evento `DATA_SOURCE_API` no observador por request que leu ou gravou (só leitura, só escrita), nenhuma
  quando não houve chamada, e a contagem não vaza de uma request para a seguinte.

Fora deste arquivo: o que cada rota passa ao serviço (`test_route.py` de cada feature) e o texto dos erros
(`test_mapper.py`).
"""

import pytest

from maria_cacau_backend import Environment, HTTPMethod, HTTPRequest, _server
from maria_cacau_backend.data_source import current_api_usage
from maria_cacau_backend.data_source.errors._errors import (
    ApiQuotaExceededError,
    SheetNotFoundError,
)
from maria_cacau_backend.errors import BackendError
from maria_cacau_backend.features.address import repository as address_repository
from maria_cacau_backend.features.orders import route as orders_route
from maria_cacau_backend.features.orders.subfeatures.deliveries import (
    route as deliveries_route,
)
from maria_cacau_backend.features.orders.subfeatures.deliveries.models import (
    DeliveriesSummary,
    DeliveryTypeCount,
)
from maria_cacau_backend.features.sheet import route as sheet_route
from tests.mocks.network import CallSpy, DataSourceStub
from tests.mocks.observer import ObserverSpy
from tests.mocks.viacep import ViaCepGetSpy


@pytest.fixture
def server(observer: ObserverSpy) -> _server.BackendServer:
    return _server.BackendServer(Environment.TEST, observer)


class UsageService:
    """Mock: serviço que consome a cota da planilha na request atual e devolve um resumo vazio."""

    def __init__(self, reads: int = 0, writes: int = 0) -> None:
        self._reads, self._writes = reads, writes

    def remove(self) -> None:
        usage = current_api_usage()
        usage.reads += self._reads
        usage.writes += self._writes


def delete_sheet(server: _server.BackendServer):
    return server.execute(HTTPRequest(path="/sheet", method=HTTPMethod.DELETE))


class TestBackendServerBridge:
    def test_response_carries_status_headers_and_body(
        self, server, monkeypatch
    ) -> None:
        """Status, cabeçalhos e corpo da rota voltam como `HTTPResponse`."""
        # Given
        summary = DeliveriesSummary(
            unique=1, total=4, deliveries=[DeliveryTypeCount(type="Motoboy", count=4)]
        )
        monkeypatch.setattr(orders_route, "data_source", DataSourceStub(ready=True))
        monkeypatch.setattr(deliveries_route, "_service", CallSpy(result=summary))

        # When
        response = server.execute(
            HTTPRequest(path="/orders/deliveries", params={"date": "13/12/2026"})
        )

        # Then
        assert response.status_code == 200
        assert response.json() == {
            "unique": 1,
            "total": 4,
            "deliveries": [{"type": "Motoboy", "count": 4}],
        }
        assert response.headers["Content-Type"] == "application/json"
        assert isinstance(response.body, bytes)

    def test_method_and_empty_body_reach_the_route(self, server, monkeypatch) -> None:
        """O método da request escolhe a rota; sem corpo, nada é enviado."""
        # Given
        spy = CallSpy()
        monkeypatch.setattr(sheet_route, "_service", spy)

        # When
        response = delete_sheet(server)

        # Then
        assert response.status_code == 204
        assert spy.calls == [("remove", ())]


class TestBackendServerErrors:
    def test_data_source_error_answers_status_and_structured_body(
        self, server, monkeypatch
    ) -> None:
        """Planilha inexistente responde 404 com código e mensagens no corpo."""
        # Given
        monkeypatch.setattr(
            sheet_route, "_service", CallSpy(error=SheetNotFoundError())
        )

        # When
        response = delete_sheet(server)

        # Then
        assert response.status_code == 404
        assert response.json() == {
            "code": "DS10",
            "user_message": "Planilha não encontrada.",
            "dev_message": "Spreadsheet not found.",
        }

    def test_quota_error_answers_429(self, server, monkeypatch) -> None:
        """Cota estourada responde 429 com o código da cota."""
        # Given
        monkeypatch.setattr(
            sheet_route, "_service", CallSpy(error=ApiQuotaExceededError())
        )

        # When
        response = delete_sheet(server)

        # Then
        assert (response.status_code, response.json()["code"]) == (429, "DS14")

    def test_backend_error_answers_its_own_status(self, server, monkeypatch) -> None:
        """Um `BackendError` levantado direto responde com o status e o corpo que ele leva."""
        # Given
        error = BackendError("x")
        error.code, error.user_message, error.dev_message, error.http_status = (
            "B1",
            "Usuário",
            "Técnico",
            418,
        )
        monkeypatch.setattr(sheet_route, "_service", CallSpy(error=error))

        # When
        response = delete_sheet(server)

        # Then
        assert response.status_code == 418
        assert response.json() == {
            "code": "B1",
            "user_message": "Usuário",
            "dev_message": "Técnico",
        }

    @pytest.mark.parametrize(
        "error", [RuntimeError("boom"), KeyError("campo"), ZeroDivisionError("x")]
    )
    def test_unexpected_exception_never_escapes(
        self, server, monkeypatch, error: Exception
    ) -> None:
        """Qualquer exceção desconhecida vira resposta 500 com texto genérico ao usuário."""
        # Given
        monkeypatch.setattr(sheet_route, "_service", CallSpy(error=error))

        # When
        response = delete_sheet(server)

        # Then
        assert response.status_code == 500
        body = response.json()
        assert body["code"] == "SERVER_ERROR"
        assert body["user_message"] == "Erro interno do servidor."
        assert body["dev_message"] == f"{type(error).__name__}: {error}"


class TestBackendServerEnvironment:
    @pytest.fixture
    def real_get(self, monkeypatch: pytest.MonkeyPatch) -> ViaCepGetSpy:
        spy = ViaCepGetSpy()
        monkeypatch.setattr(address_repository.requests, "get", spy)
        return spy

    @pytest.mark.parametrize(
        ("environment", "real_calls", "fake_calls"),
        [(Environment.PROD, 1, 0), (Environment.TEST, 0, 1)],
    )
    def test_environment_reaches_the_repositories(
        self,
        viacep: ViaCepGetSpy,
        real_get: ViaCepGetSpy,
        environment: Environment,
        real_calls: int,
        fake_calls: int,
    ) -> None:
        """Produção consulta o ViaCEP de verdade e teste só usa o falso."""
        # Given
        server = _server.BackendServer(environment)

        # When
        response = server.execute(HTTPRequest(path="/address/01001000"))

        # Then
        assert response.status_code == 200
        assert (len(real_get.calls), len(viacep.calls)) == (real_calls, fake_calls)

    def test_default_environment_is_production(
        self, viacep: ViaCepGetSpy, real_get: ViaCepGetSpy
    ) -> None:
        """Sem ambiente no construtor, o back age como produção."""
        # Given
        server = _server.BackendServer()

        # When
        server.execute(HTTPRequest(path="/address/01001000"))

        # Then
        assert (len(real_get.calls), len(viacep.calls)) == (1, 0)


class TestBackendServerUsageLog:
    @pytest.mark.parametrize(("reads", "writes"), [(2, 0), (0, 3), (1, 1)])
    def test_request_that_used_the_api_is_logged(
        self, server, monkeypatch, observer: ObserverSpy, reads: int, writes: int
    ) -> None:
        """Leitura sozinha, escrita sozinha ou as duas chegam ao observador com as contagens."""
        # Given
        monkeypatch.setattr(sheet_route, "_service", UsageService(reads, writes))

        # When
        delete_sheet(server)

        # Then
        assert [(event.value, extra) for event, extra in observer.calls] == [
            (
                "DATA_SOURCE_API",
                {
                    "path": "/sheet",
                    "method": "DELETE",
                    "reads": reads,
                    "writes": writes,
                },
            )
        ]

    def test_request_without_api_calls_is_not_logged(
        self, server, monkeypatch, observer: ObserverSpy
    ) -> None:
        """Sem leitura nem escrita, não há evento de uso."""
        # Given
        monkeypatch.setattr(sheet_route, "_service", UsageService(0, 0))

        # When
        delete_sheet(server)

        # Then
        assert observer.calls == []

    def test_usage_does_not_leak_to_next_request(
        self, server, monkeypatch, observer: ObserverSpy
    ) -> None:
        """A request que não chamou a API não herda a contagem da anterior."""
        # Given
        monkeypatch.setattr(sheet_route, "_service", UsageService(5, 5))
        delete_sheet(server)
        monkeypatch.setattr(sheet_route, "_service", UsageService(0, 0))
        observer.calls.clear()

        # When
        delete_sheet(server)

        # Then
        assert observer.calls == []
