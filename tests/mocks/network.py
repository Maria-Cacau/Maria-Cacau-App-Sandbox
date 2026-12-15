"""Dublês da camada de rede: client que devolve uma resposta pronta e serviços de rota que só anotam a chamada."""

import json
import threading

from maria_cacau.core.network import HTTPRequest, HTTPResponse


def json_response(status_code: int, payload: object = None) -> HTTPResponse:
    """Mock: resposta com o corpo em JSON (ou vazio quando `payload` é None)."""
    body = b"" if payload is None else json.dumps(payload).encode("utf-8")
    return HTTPResponse(status_code=status_code, headers={}, body=body)


class RecordingClient:
    """Mock: client que guarda cada request recebida e devolve sempre a mesma resposta."""

    def __init__(self, response: HTTPResponse | None = None) -> None:
        self.requests: list[HTTPRequest] = []
        self._response = response or json_response(200, {})

    def execute(self, request: HTTPRequest) -> HTTPResponse:
        self.requests.append(request)
        return self._response


class FailingClient:
    """Mock: client que levanta a exceção dada em toda chamada."""

    def __init__(self, error: Exception) -> None:
        self._error = error

    def execute(self, request: HTTPRequest) -> HTTPResponse:
        raise self._error


class CallSpy:
    """Mock: serviço de rota; qualquer método chamado anota (nome, argumentos) e devolve `result`
    ou levanta `error`."""

    def __init__(self, result: object = None, error: Exception | None = None) -> None:
        self.calls: list[tuple[str, tuple]] = []
        self._result = result
        self._error = error

    def __getattr__(self, name: str):
        def method(*args: object) -> object:
            self.calls.append((name, args))
            if self._error is not None:
                raise self._error
            return self._result

        return method


class DataSourceStub:
    """Mock: fonte de dados que só informa se está pronta."""

    def __init__(self, ready: bool) -> None:
        self._ready = ready

    def is_ready(self) -> bool:
        return self._ready


class GatedClient:
    """Mock: client que segura a chamada até `release()`, para observar a request em andamento."""

    def __init__(self, response: HTTPResponse | None = None) -> None:
        self.entered = threading.Event()
        self._gate = threading.Event()
        self._response = response or json_response(200, {})

    def release(self) -> None:
        self._gate.set()

    def execute(self, request: HTTPRequest) -> HTTPResponse:
        self.entered.set()
        self._gate.wait(timeout=5)
        return self._response
