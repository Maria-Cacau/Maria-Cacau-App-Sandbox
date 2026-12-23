"""`LocalClient`: entrega a request ao backend e registra a chamada no log.

Cenários:
- a request chega ao pacote com os tipos dele, sem perder campo, e a resposta volta nos tipos do app;
- o log registra path, método, status e duração, e nunca o corpo, os cabeçalhos ou a query;
- a duração é arredondada em milésimos;
- erro do backend sobe como veio.

Fora deste arquivo: o backend em si, testado no pacote `maria-cacau-backend`.
"""

import logging

import maria_cacau_backend as backend_package
import pytest

from maria_cacau.core.network import (
    HTTPMethod,
    HTTPRequest,
    HTTPResponse,
    LocalClient,
    _observability,
)
from tests.mocks.network import FailingClient, RecordingClient, json_response


class ClockStub:
    """Mock: relógio que devolve os instantes dados, um por leitura."""

    def __init__(self, *instants: float) -> None:
        self._instants = iter(instants)

    def perf_counter(self) -> float:
        return next(self._instants)


class TestLocalClient:
    def test_request_reaches_backend_and_response_returns(self) -> None:
        """Nada é alterado no caminho de ida nem de volta."""
        # Given
        response = backend_package.HTTPResponse(200, {"X-A": "1"}, b'{"ok": 1}')
        backend = RecordingClient(response)
        request = HTTPRequest("/orders", HTTPMethod.PUT, headers={"X-B": "3"}, params={"b": "2"}, body={"a": 1})

        # When
        result = LocalClient(backend).execute(request)

        # Then
        assert backend.requests == [backend_package.HTTPRequest(
            "/orders", backend_package.HTTPMethod.PUT, headers={"X-B": "3"}, params={"b": "2"}, body={"a": 1},
        )]
        assert result == HTTPResponse(200, {"X-A": "1"}, b'{"ok": 1}')

    def test_backend_error_propagates(self) -> None:
        """Falha do backend não é engolida."""
        # Given
        client = LocalClient(FailingClient(RuntimeError("boom")))

        # When / Then
        with pytest.raises(RuntimeError, match="boom"):
            client.execute(HTTPRequest(path="/x"))


class TestLocalClientLog:
    def test_log_has_path_method_status_and_duration(
        self, caplog: pytest.LogCaptureFixture, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """Uma linha por chamada, com o que aconteceu e quanto demorou (em segundos, 3 casas)."""
        # Given
        monkeypatch.setattr(_observability, "time", ClockStub(10.0, 10.12349))
        client = LocalClient(RecordingClient(HTTPResponse(404, {}, b"")))

        # When
        with caplog.at_level(logging.INFO, logger="maria_cacau"):
            client.execute(HTTPRequest(path="/orders/7", method=HTTPMethod.DELETE))

        # Then
        assert caplog.messages == ['HTTP_REQUEST  path="/orders/7"  method="DELETE"  status=404  duration_s=0.123']

    def test_log_never_has_secrets(self, caplog: pytest.LogCaptureFixture) -> None:
        """Credencial no corpo, token no cabeçalho e segredo na query ficam fora do log."""
        # Given
        request = HTTPRequest(
            path="/auth", method=HTTPMethod.POST,
            headers={"Authorization": "Bearer s3cr3t-header"},
            params={"token": "s3cr3t-query"},
            body={"credentials": {"private_key": "s3cr3t-body"}},
        )
        client = LocalClient(RecordingClient(json_response(201, {"echo": "s3cr3t-response"})))

        # When
        with caplog.at_level(logging.DEBUG, logger="maria_cacau"):
            client.execute(request)

        # Then
        assert "s3cr3t" not in caplog.text
