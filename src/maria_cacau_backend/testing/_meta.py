"""Substituto de `requests.post` para a Conversions API da Meta.

Falhas programadas, no mesmo estilo das da planilha: valem para uma chamada só, desligadas por
padrão. Cada chamada fica registrada, para o teste conferir o que a Meta recebeu."""

import json
import threading
from typing import Any


class _FakeResponse:
    def __init__(
        self, status_code: int = 200, body: dict[str, Any] | None = None
    ) -> None:
        self.status_code = status_code
        self.ok = status_code < 400
        self._body = {"events_received": 1} if body is None else body

    def json(self) -> dict[str, Any]:
        return self._body


_lock = threading.Lock()
_pending: list[Exception | _FakeResponse] = []
_received: list[dict[str, Any]] = []


def meta_error_response(
    status_code: int, code: int, message: str = "erro simulado"
) -> _FakeResponse:
    """Resposta de erro no formato da Graph API."""
    return _FakeResponse(status_code, {"error": {"code": code, "message": message}})


def fail_next_meta_post(outcome: Exception | _FakeResponse) -> None:
    """A próxima chamada levanta a exceção dada (como a falha de rede do `requests`) ou devolve a
    resposta de erro dada."""
    with _lock:
        _pending.append(outcome)


def received_meta_events() -> list[dict[str, Any]]:
    """Evento de cada chamada feita à Meta desde o último reset, inclusive as que falharam."""
    with _lock:
        return list(_received)


def reset_meta_post() -> int:
    """Descarta as falhas que nenhuma chamada consumiu e o registro de chamadas; devolve quantas
    falhas sobravam."""
    with _lock:
        left = len(_pending)
        _pending.clear()
        _received.clear()
    return left


def fake_meta_post(url: str, **kwargs: Any) -> _FakeResponse:
    event = json.loads(kwargs["data"]["data"])[0]
    with _lock:
        _received.append(event)
        outcome = _pending.pop(0) if _pending else None
    if isinstance(outcome, Exception):
        raise outcome
    return outcome or _FakeResponse()
