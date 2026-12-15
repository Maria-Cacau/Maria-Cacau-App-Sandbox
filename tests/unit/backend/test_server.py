"""`BackendServer`: a ponte entre a request interna e o app Flask, e a tradução de toda falha em resposta.

Cenários:
- a request chega à rota pelo método e caminho; a resposta volta com status, cabeçalhos e corpo;
- falha da fonte de dados responde o status da tabela e o corpo com código e mensagens;
- `BackendError` levantado direto responde o próprio status;
- exceção inesperada nunca sai do servidor: responde 500 `SERVER_ERROR`, sem o texto da exceção no campo do usuário;
- uso da API da planilha: uma linha de log por request que leu ou gravou (só leitura, só escrita), nenhuma
  quando não houve chamada, e a contagem não vaza de uma request para a seguinte.

Fora deste arquivo: o que cada rota passa ao serviço (`test_route.py` de cada feature) e o texto dos erros
(`test_mapper.py`).
"""

import logging

import pytest

from maria_cacau.backend import _server
from maria_cacau.backend.data_source import current_api_usage
from maria_cacau.backend.data_source.errors._errors import (
    ApiQuotaExceededError, SheetNotFoundError)
from maria_cacau.backend.errors import BackendError
from maria_cacau.backend.features.orders import route as orders_route
from maria_cacau.backend.features.orders.subfeatures.deliveries import \
    route as deliveries_route
from maria_cacau.backend.features.orders.subfeatures.deliveries.models import (
    DeliveriesSummary, DeliveryTypeCount)
from maria_cacau.backend.features.sheet import route as sheet_route
from maria_cacau.core.network import HTTPMethod, HTTPRequest
from tests.mocks.network import CallSpy, DataSourceStub


@pytest.fixture
def server() -> _server.BackendServer:
    return _server.BackendServer()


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
    def test_response_carries_status_headers_and_body(self, server, monkeypatch) -> None:
        """Status, cabeçalhos e corpo da rota voltam como `HTTPResponse`."""
        # Given
        summary = DeliveriesSummary(unique=1, total=4, deliveries=[DeliveryTypeCount(type="Motoboy", count=4)])
        monkeypatch.setattr(orders_route, "data_source", DataSourceStub(ready=True))
        monkeypatch.setattr(deliveries_route, "_service", CallSpy(result=summary))

        # When
        response = server.execute(HTTPRequest(path="/orders/deliveries", params={"date": "13/12/2026"}))

        # Then
        assert response.status_code == 200
        assert response.json() == {"unique": 1, "total": 4, "deliveries": [{"type": "Motoboy", "count": 4}]}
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
    def test_data_source_error_answers_status_and_structured_body(self, server, monkeypatch) -> None:
        """Planilha inexistente responde 404 com código e mensagens no corpo."""
        # Given
        monkeypatch.setattr(sheet_route, "_service", CallSpy(error=SheetNotFoundError()))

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
        monkeypatch.setattr(sheet_route, "_service", CallSpy(error=ApiQuotaExceededError()))

        # When
        response = delete_sheet(server)

        # Then
        assert (response.status_code, response.json()["code"]) == (429, "DS14")

    def test_backend_error_answers_its_own_status(self, server, monkeypatch) -> None:
        """Um `BackendError` levantado direto responde com o status e o corpo que ele leva."""
        # Given
        error = BackendError("x")
        error.code, error.user_message, error.dev_message, error.http_status = "B1", "Usuário", "Técnico", 418
        monkeypatch.setattr(sheet_route, "_service", CallSpy(error=error))

        # When
        response = delete_sheet(server)

        # Then
        assert response.status_code == 418
        assert response.json() == {"code": "B1", "user_message": "Usuário", "dev_message": "Técnico"}

    @pytest.mark.parametrize("error", [RuntimeError("boom"), KeyError("campo"), ZeroDivisionError("x")])
    def test_unexpected_exception_never_escapes(self, server, monkeypatch, error: Exception) -> None:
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


class TestBackendServerUsageLog:
    @pytest.mark.parametrize(
        ("reads", "writes", "line"),
        [
            (2, 0, 'DATA_SOURCE_API  path="/sheet"  method="DELETE"  reads=2  writes=0'),
            (0, 3, 'DATA_SOURCE_API  path="/sheet"  method="DELETE"  reads=0  writes=3'),
            (1, 1, 'DATA_SOURCE_API  path="/sheet"  method="DELETE"  reads=1  writes=1'),
        ],
    )
    def test_request_that_used_the_api_is_logged(
        self, server, monkeypatch, caplog, reads: int, writes: int, line: str
    ) -> None:
        """Leitura sozinha, escrita sozinha ou as duas geram uma linha com as contagens."""
        # Given
        monkeypatch.setattr(sheet_route, "_service", UsageService(reads, writes))

        # When
        with caplog.at_level(logging.INFO, logger="maria_cacau"):
            delete_sheet(server)

        # Then
        assert [m for m in caplog.messages if m.startswith("DATA_SOURCE_API")] == [line]

    def test_request_without_api_calls_is_not_logged(self, server, monkeypatch, caplog) -> None:
        """Sem leitura nem escrita, não há linha de uso."""
        # Given
        monkeypatch.setattr(sheet_route, "_service", UsageService(0, 0))
        caplog.clear()

        # When
        with caplog.at_level(logging.INFO, logger="maria_cacau"):
            delete_sheet(server)

        # Then
        assert not [m for m in caplog.messages if m.startswith("DATA_SOURCE_API")]

    def test_usage_does_not_leak_to_next_request(self, server, monkeypatch, caplog) -> None:
        """A request que não chamou a API não herda a contagem da anterior."""
        # Given
        monkeypatch.setattr(sheet_route, "_service", UsageService(5, 5))
        delete_sheet(server)
        monkeypatch.setattr(sheet_route, "_service", UsageService(0, 0))
        caplog.clear()

        # When
        with caplog.at_level(logging.INFO, logger="maria_cacau"):
            delete_sheet(server)

        # Then
        assert not [m for m in caplog.messages if m.startswith("DATA_SOURCE_API")]
