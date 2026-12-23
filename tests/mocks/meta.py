"""Dublês do envio para a Meta: cliente HTTP e resposta do backend."""

import json

from maria_cacau.core.network import HTTPRequest, HTTPResponse


class ClientStub:
    """Mock do cliente HTTP: devolve a resposta dada e guarda as requests recebidas."""

    def __init__(self, response: HTTPResponse) -> None:
        self.response = response
        self.requests: list[HTTPRequest] = []

    def execute(self, request: HTTPRequest) -> HTTPResponse:
        self.requests.append(request)
        return self.response


def http_response(status_code: int = 200, body: object | bytes = b"") -> HTTPResponse:
    """Resposta do backend; um `dict` vira corpo JSON, `bytes` vão como estão."""
    raw = body if isinstance(body, bytes) else json.dumps(body).encode()
    return HTTPResponse(status_code=status_code, headers={}, body=raw)
