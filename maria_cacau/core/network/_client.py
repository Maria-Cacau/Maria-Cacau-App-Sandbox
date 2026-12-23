"""Realiza as request de fato"""

from typing import Protocol

import maria_cacau_backend as backend

from . import _observability as observability
from ._request import HTTPRequest
from ._response import HTTPResponse

### MARK: - CONTRACTS

## Protocol = duck typing explícito: não precisa herdar, só implementar execute().
class HTTPClientContract(Protocol):
    """Contrato que qualquer client precisa cumprir."""
    def execute(self, request: HTTPRequest) -> HTTPResponse: ...


### MARK: - IMPLEMENTATIONS

class LocalClient:
    """
    Roteia requests para o pacote do backend (in-process).
    Nenhuma rede envolvida — Python chamando Python diretamente. Os tipos do pacote não passam daqui.
    """
    def __init__(self, server: backend.BackendServer) -> None:
        self._server = server

    def execute(self, request: HTTPRequest) -> HTTPResponse:
        return observability.track(request, lambda: self._send(request))

    def _send(self, request: HTTPRequest) -> HTTPResponse:
        response = self._server.execute(backend.HTTPRequest(
            path=request.path,
            method=backend.HTTPMethod(request.method),
            headers=request.headers,
            params=request.params,
            body=request.body,
        ))
        return HTTPResponse(status_code=response.status_code, headers=response.headers, body=response.body)
