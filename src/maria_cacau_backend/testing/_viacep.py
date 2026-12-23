"""Substituto de `requests.get` para o ViaCEP.

Falhas programadas, no mesmo estilo das da Meta: valem para uma chamada só, desligadas por
padrão."""

import threading
from typing import Any

_EXAMPLE_BODY: dict[str, Any] = {
    "cep": "01001-000",
    "logradouro": "Praça da Sé",
    "complemento": "lado ímpar",
    "unidade": "",
    "bairro": "Sé",
    "localidade": "São Paulo",
    "uf": "SP",
    "estado": "São Paulo",
    "regiao": "Sudeste",
    "ibge": "3550308",
    "gia": "1004",
    "ddd": "11",
    "siafi": "7107",
}


class _FakeResponse:
    def __init__(self, status_code: int = 200, body: Any = None) -> None:
        self.status_code = status_code
        self.ok = status_code < 400
        self._body = dict(_EXAMPLE_BODY) if body is None else body

    def json(self) -> Any:
        if hasattr(self._body, "json"):
            return self._body.json()
        return self._body


_lock = threading.Lock()
_pending: list[Exception | _FakeResponse] = []


def viacep_response(status_code: int = 200, body: Any = None) -> _FakeResponse:
    """`body` pode ser um JSON qualquer ou um objeto cujo `.json()` levanta `ValueError` (corpo inválido)."""
    return _FakeResponse(status_code, body)


def fail_next_viacep_get(outcome: Exception | _FakeResponse) -> None:
    """A próxima chamada levanta a exceção dada ou devolve a resposta dada."""
    with _lock:
        _pending.append(outcome)


def reset_viacep_get() -> int:
    """Descarta as falhas que nenhuma chamada consumiu; devolve quantas sobravam."""
    with _lock:
        left = len(_pending)
        _pending.clear()
    return left


def fake_viacep_get(url: str, **kwargs: Any) -> _FakeResponse:
    with _lock:
        outcome = _pending.pop(0) if _pending else None
    if isinstance(outcome, Exception):
        raise outcome
    return outcome or _FakeResponse()
