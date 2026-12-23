"""Dublês do ViaCEP: resposta com corpo ou status dados e spy do `requests.get` que registra URL e timeout."""

from typing import Any

from maria_cacau_backend import testing

SE_BODY: dict[str, Any] = {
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


_EXAMPLE = object()


class ViaCepResponse:
    """Mock da resposta do ViaCEP: status, corpo e, opcionalmente, corpo que não é JSON."""

    def __init__(
        self,
        status_code: int = 200,
        body: Any = _EXAMPLE,
        *,
        invalid_json: bool = False,
    ) -> None:
        self.status_code = status_code
        self.ok = status_code < 400
        self._body = dict(SE_BODY) if body is _EXAMPLE else body
        self._invalid_json = invalid_json

    def json(self) -> Any:
        if self._invalid_json:
            raise ValueError("Expecting value")
        return self._body


class ViaCepGetSpy:
    """Spy de `requests.get` do ViaCEP: guarda (url, timeout) de cada chamada e devolve, na ordem, os
    resultados enfileirados (resposta ou exceção); com a fila vazia devolve o endereço da Praça da Sé."""

    def __init__(self, *outcomes: ViaCepResponse | Exception) -> None:
        self.calls: list[tuple[str, tuple[float, float]]] = []
        self._outcomes = list(outcomes)

    def enqueue(self, outcome: ViaCepResponse | Exception) -> None:
        self._outcomes.append(outcome)

    def __call__(self, url: str, timeout: tuple[float, float]) -> ViaCepResponse:
        self.calls.append((url, timeout))
        outcome = self._outcomes.pop(0) if self._outcomes else ViaCepResponse()
        if isinstance(outcome, Exception):
            raise outcome
        return outcome


def install_viacep_spy(
    monkeypatch: Any, *outcomes: ViaCepResponse | Exception
) -> ViaCepGetSpy:
    spy = ViaCepGetSpy(*outcomes)
    monkeypatch.setattr(testing, "fake_viacep_get", spy)
    return spy
