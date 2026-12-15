"""Dublês do envio para a Meta: planilha em memória, cliente HTTP e resposta do backend."""

import json
from collections.abc import Callable

from maria_cacau.core.network import HTTPRequest, HTTPResponse


class SheetSpy:
    """Spy da planilha: devolve os pedidos dados e registra cada gravação, na ordem."""

    def __init__(
        self, orders: dict[str, dict[str, str]] | None = None,
        on_update: Callable[[], None] | None = None,
    ) -> None:
        self.orders = orders or {}
        self.updates: list[tuple[str, dict[str, str]]] = []
        self.fetched: list[str] = []
        self._on_update = on_update

    def fetch_order_by_number(self, number: str) -> dict[str, str] | None:
        self.fetched.append(number)
        return self.orders.get(number)

    def update_order(self, number: str, fields: dict[str, str]) -> None:
        if self._on_update:
            self._on_update()
        self.updates.append((number, {str(key): value for key, value in fields.items()}))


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


class GraphResponse:
    """Mock da resposta da Graph API: status, corpo e, opcionalmente, corpo que não é JSON."""

    def __init__(self, status_code: int = 200, body: object = None, *, invalid_json: bool = False) -> None:
        self.status_code = status_code
        self.ok = status_code < 400
        self._body = {"events_received": 1} if body is None else body
        self._invalid_json = invalid_json

    def json(self) -> object:
        if self._invalid_json:
            raise ValueError("Expecting value")
        return self._body


def graph_error(status_code: int, code: object, message: str = "erro", fbtrace_id: str = "TRACE") -> GraphResponse:
    return GraphResponse(
        status_code, {"error": {"code": code, "message": message, "fbtrace_id": fbtrace_id}}
    )


class PostSpy:
    """Spy de `requests.post` da Meta: guarda url, dados e timeout e devolve a resposta (ou levanta)."""

    def __init__(self, outcome: GraphResponse | Exception | None = None) -> None:
        self.outcome = outcome or GraphResponse()
        self.calls: list[tuple[str, dict, float]] = []

    def __call__(self, url: str, data: dict, timeout: float) -> GraphResponse:
        self.calls.append((url, data, timeout))
        if isinstance(self.outcome, Exception):
            raise self.outcome
        return self.outcome
