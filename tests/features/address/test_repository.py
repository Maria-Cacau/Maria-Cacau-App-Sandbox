"""`ViaCepRepository`: a chamada ao ViaCEP e a leitura da resposta.

Cenários:
- chamada: URL com os 8 dígitos, timeout (5, 5), uma chamada só por consulta (sem retry, sem cache);
- sucesso: devolve o corpo do ViaCEP como veio;
- CEP inexistente: 200 com a chave `erro` (texto, booleano ou qualquer valor) é `ZipNotFoundError`;
- indisponível: exceção do requests (conexão, timeout), status diferente de 200 (429 e 5xx incluídos),
  corpo que não é JSON, JSON que não é objeto, cidade ou UF ausentes ou vazias; cada um sozinho;
- o status ruim vence a chave `erro`; a chave `erro` vence a cidade e UF presentes;
- escolha da chamada: em produção vai por `requests.get` de verdade (aqui com o transporte trocado) e
  nunca pela resposta falsa; em teste é o contrário.

Fora deste arquivo: validação e formato do CEP, montagem do endereço (service) e o corpo da resposta
HTTP (route).
"""

from typing import Any

import pytest
import requests

from maria_cacau_backend import Environment
from maria_cacau_backend._runtime import runtime
from maria_cacau_backend.features.address.errors import (
    ZipLookupUnavailableError,
    ZipNotFoundError,
)
from maria_cacau_backend.features.address.repository import ViaCepRepository
from tests.mocks.viacep import ViaCepGetSpy, ViaCepResponse


def city_body(**overrides: Any) -> dict[str, Any]:
    return {"logradouro": "Rua A", "localidade": "Campinas", "uf": "SP", **overrides}


class TestViaCepRepositoryCall:
    @pytest.mark.parametrize(
        ("zip_code", "url"),
        [
            ("01001000", "https://viacep.com.br/ws/01001000/json/"),
            ("13083970", "https://viacep.com.br/ws/13083970/json/"),
        ],
    )
    def test_calls_viacep_once_with_url_and_timeout(
        self, viacep: ViaCepGetSpy, zip_code: str, url: str
    ) -> None:
        """Uma consulta é uma chamada, na URL do CEP, com 5 s para conectar e 5 s para ler."""
        # Given
        repository = ViaCepRepository()

        # When
        repository.fetch(zip_code)

        # Then
        assert viacep.calls == [(url, (5, 5))]

    def test_failure_is_not_retried(self, viacep: ViaCepGetSpy) -> None:
        """A primeira chamada falha e a segunda responderia certo: só há a primeira."""
        # Given
        viacep.enqueue(ViaCepResponse(503))
        viacep.enqueue(ViaCepResponse(200, city_body()))

        # When
        with pytest.raises(ZipLookupUnavailableError):
            ViaCepRepository().fetch("13083970")

        # Then
        assert len(viacep.calls) == 1

    def test_same_zip_twice_queries_twice(self, viacep: ViaCepGetSpy) -> None:
        """Sem cache: a segunda consulta do mesmo CEP vê a resposta nova do ViaCEP."""
        # Given
        viacep.enqueue(ViaCepResponse(200, city_body(logradouro="Rua A")))
        viacep.enqueue(ViaCepResponse(200, city_body(logradouro="Rua B")))
        repository = ViaCepRepository()

        # When
        first = repository.fetch("13083970")
        second = repository.fetch("13083970")

        # Then
        assert (first["logradouro"], second["logradouro"]) == ("Rua A", "Rua B")
        assert len(viacep.calls) == 2


class TestViaCepRepositoryResponse:
    @pytest.mark.parametrize(
        "body",
        [
            city_body(),
            {
                "logradouro": "",
                "bairro": "",
                "complemento": "",
                "localidade": "Pindamonhangaba",
                "uf": "SP",
                "ddd": "12",
            },
        ],
    )
    def test_success_returns_the_body(self, viacep: ViaCepGetSpy, body: dict) -> None:
        """200 com cidade e UF devolve o corpo como veio, inclusive o CEP geral de cidade."""
        # Given
        viacep.enqueue(ViaCepResponse(200, body))

        # When
        result = ViaCepRepository().fetch("13083970")

        # Then
        assert result == body

    @pytest.mark.parametrize("erro", ["true", True, "false", False, ""])
    def test_erro_key_means_zip_not_found(
        self, viacep: ViaCepGetSpy, erro: object
    ) -> None:
        """O ViaCEP real manda `"erro": "true"`; a presença da chave basta, qualquer que seja o valor."""
        # Given
        viacep.enqueue(ViaCepResponse(200, {"erro": erro}))

        # When / Then
        with pytest.raises(ZipNotFoundError):
            ViaCepRepository().fetch("99999999")

    def test_erro_key_wins_over_city_and_state(self, viacep: ViaCepGetSpy) -> None:
        """Com `erro` e cidade e UF no mesmo corpo, o CEP é inexistente."""
        # Given
        viacep.enqueue(ViaCepResponse(200, city_body(erro="true")))

        # When / Then
        with pytest.raises(ZipNotFoundError):
            ViaCepRepository().fetch("99999999")


class TestViaCepRepositoryUnavailable:
    @pytest.mark.parametrize(
        "error",
        [
            requests.exceptions.ConnectionError("recusou"),
            requests.exceptions.ConnectTimeout("conexão"),
            requests.exceptions.ReadTimeout("leitura"),
            requests.exceptions.RequestException("outra"),
        ],
    )
    def test_requests_exception(self, viacep: ViaCepGetSpy, error: Exception) -> None:
        """Qualquer exceção do requests vira indisponibilidade, não 404."""
        # Given
        viacep.enqueue(error)

        # When / Then
        with pytest.raises(ZipLookupUnavailableError):
            ViaCepRepository().fetch("13083970")

    @pytest.mark.parametrize("status", [201, 204, 301, 400, 404, 429, 500, 502, 503])
    def test_status_other_than_200(self, viacep: ViaCepGetSpy, status: int) -> None:
        """Só 200 é resposta; o corpo é um endereço bom para provar que o status é o motivo."""
        # Given
        viacep.enqueue(ViaCepResponse(status, city_body()))

        # When / Then
        with pytest.raises(ZipLookupUnavailableError):
            ViaCepRepository().fetch("13083970")

    def test_bad_status_wins_over_erro_key(self, viacep: ViaCepGetSpy) -> None:
        """500 com `erro` no corpo é falha do serviço, não CEP inexistente."""
        # Given
        viacep.enqueue(ViaCepResponse(500, {"erro": "true"}))

        # When / Then
        with pytest.raises(ZipLookupUnavailableError):
            ViaCepRepository().fetch("13083970")

    def test_body_that_is_not_json(self, viacep: ViaCepGetSpy) -> None:
        """200 com texto solto ou JSON truncado."""
        # Given
        viacep.enqueue(ViaCepResponse(200, invalid_json=True))

        # When / Then
        with pytest.raises(ZipLookupUnavailableError):
            ViaCepRepository().fetch("13083970")

    @pytest.mark.parametrize("body", [[], [city_body()], "texto", 42, True, None])
    def test_json_that_is_not_an_object(
        self, viacep: ViaCepGetSpy, body: object
    ) -> None:
        """JSON válido que não é objeto não vira endereço (nem 404)."""
        # Given
        viacep.enqueue(ViaCepResponse(200, body))

        # When / Then
        with pytest.raises(ZipLookupUnavailableError):
            ViaCepRepository().fetch("13083970")

    @pytest.mark.parametrize(
        "body",
        [
            {"localidade": "", "uf": "SP"},
            {"localidade": "Campinas", "uf": ""},
            {"localidade": None, "uf": "SP"},
            {"localidade": "Campinas", "uf": None},
            {"uf": "SP"},
            {"localidade": "Campinas"},
            {},
        ],
    )
    def test_city_or_state_missing(self, viacep: ViaCepGetSpy, body: dict) -> None:
        """Cidade e UF são obrigatórias, cada uma sozinha."""
        # Given
        viacep.enqueue(ViaCepResponse(200, body))

        # When / Then
        with pytest.raises(ZipLookupUnavailableError):
            ViaCepRepository().fetch("13083970")


class _AdapterSpy:
    def __init__(self, outcome: requests.Response | Exception) -> None:
        self.outcome = outcome
        self.sent: list[tuple[str, object]] = []

    def send(
        self, request: requests.PreparedRequest, **kwargs: Any
    ) -> requests.Response:
        self.sent.append((request.url or "", kwargs.get("timeout")))
        if isinstance(self.outcome, Exception):
            raise self.outcome
        return self.outcome


def real_response(status: int, body: bytes) -> requests.Response:
    response = requests.Response()
    response.status_code = status
    response._content = body
    return response


class TestViaCepRepositoryTransport:
    @pytest.fixture
    def production(self, monkeypatch: pytest.MonkeyPatch) -> None:
        monkeypatch.setattr(runtime, "environment", Environment.PROD)

        def forbidden(*args: object, **kwargs: object) -> None:
            raise AssertionError("resposta falsa usada em produção")

        monkeypatch.setattr("maria_cacau_backend.testing.fake_viacep_get", forbidden)

    def install(
        self, monkeypatch: pytest.MonkeyPatch, outcome: requests.Response | Exception
    ) -> _AdapterSpy:
        spy = _AdapterSpy(outcome)
        monkeypatch.setattr(requests.adapters.HTTPAdapter, "send", spy.send)
        return spy

    def test_production_goes_through_requests(
        self, production: None, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """Em produção a chamada sai pelo `requests` real, na URL do CEP e com o timeout (5, 5)."""
        # Given
        body = b'{"localidade": "Campinas", "uf": "SP", "logradouro": "Rua A"}'
        spy = self.install(monkeypatch, real_response(200, body))

        # When
        result = ViaCepRepository().fetch("13083970")

        # Then
        assert result == {"localidade": "Campinas", "uf": "SP", "logradouro": "Rua A"}
        assert spy.sent == [("https://viacep.com.br/ws/13083970/json/", (5, 5))]

    def test_production_invalid_json_is_unavailable(
        self, production: None, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """O erro de JSON que a versão instalada do requests levanta é tratado como indisponibilidade."""
        # Given
        self.install(monkeypatch, real_response(200, b"<html>manutencao</html>"))

        # When / Then
        with pytest.raises(ZipLookupUnavailableError):
            ViaCepRepository().fetch("13083970")

    @pytest.mark.parametrize(
        "error",
        [
            requests.exceptions.ConnectionError("recusou"),
            requests.exceptions.ReadTimeout("lento"),
        ],
    )
    def test_production_network_failure_is_unavailable(
        self, production: None, monkeypatch: pytest.MonkeyPatch, error: Exception
    ) -> None:
        """Falha de rede levantada pelo transporte real vira indisponibilidade."""
        # Given
        self.install(monkeypatch, error)

        # When / Then
        with pytest.raises(ZipLookupUnavailableError):
            ViaCepRepository().fetch("13083970")

    def test_test_environment_never_uses_requests(
        self, viacep: ViaCepGetSpy, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        """No ambiente de teste a resposta vem do dublê e o transporte real nem é tocado."""
        # Given
        spy = self.install(monkeypatch, AssertionError("rede real"))

        # When
        ViaCepRepository().fetch("13083970")

        # Then
        assert spy.sent == []
        assert len(viacep.calls) == 1
