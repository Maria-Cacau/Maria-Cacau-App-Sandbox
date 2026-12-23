"""Rota `GET /address/<cep>`: status e corpo da consulta de CEP, pelo servidor do back.

Cenários:
- sucesso: 200 com exatamente os 11 campos, igual com e sem hífen, ponto ou espaço; `gia`, `siafi` e `cep` do
  ViaCEP não aparecem; CEP geral de cidade é 200 com rua e bairro vazios;
- CEP malformado: 422 CP01 sem consultar o ViaCEP;
- CEP inexistente: 404 CP02;
- ViaCEP indisponível (conexão, timeout, status de erro, 429, corpo ilegível): 502 CP03, nunca 200 vazio nem 404;
- erros: corpo com `code`, `user_message` e `dev_message`, com os textos fixos;
- sem retry e sem cache: falha não repete a chamada; a segunda consulta do mesmo CEP chega ao ViaCEP;
- sem estado preso: depois de sucesso e de falha, a próxima chamada boa responde 200;
- não depende da planilha: sem fonte de dados conectada a rota responde.

Fora deste arquivo: cada tipo de falha do ViaCEP e a validação do CEP em detalhe (repository e service).
Chamadas simultâneas ficam de fora.
"""

import pytest
import requests

from maria_cacau_backend import Environment, HTTPMethod, HTTPRequest, HTTPResponse
from maria_cacau_backend._server import BackendServer
from maria_cacau_backend.data_source import data_source
from tests.mocks.viacep import SE_BODY, ViaCepGetSpy, ViaCepResponse

SE_RESPONSE = {
    "zip": "01001000",
    "street": "Praça da Sé",
    "complement": "lado ímpar",
    "unit": "",
    "neighborhood": "Sé",
    "city": "São Paulo",
    "state": "SP",
    "state_name": "São Paulo",
    "region": "Sudeste",
    "ibge_code": "3550308",
    "area_code": "11",
}


def get_address(zip_code: str) -> HTTPResponse:
    return BackendServer(Environment.TEST).execute(
        HTTPRequest(path=f"/address/{zip_code}", method=HTTPMethod.GET)
    )


class TestAddressRouteSuccess:
    @pytest.mark.parametrize(
        "zip_code", ["01001-000", "01001000", "01.001-000", "01.001%20000"]
    )
    def test_complete_address(self, viacep: ViaCepGetSpy, zip_code: str) -> None:
        """Qualquer formato aceito responde o mesmo endereço, com o CEP só em dígitos."""
        # When
        response = get_address(zip_code)

        # Then
        assert (response.status_code, response.json()) == (200, SE_RESPONSE)
        assert viacep.calls == [("https://viacep.com.br/ws/01001000/json/", (5, 5))]

    def test_other_zip_is_not_the_fixed_one(self, viacep: ViaCepGetSpy) -> None:
        """Outro CEP e outro endereço: o corpo acompanha o ViaCEP, não um valor fixo."""
        # Given
        viacep.enqueue(
            ViaCepResponse(
                200,
                {
                    "cep": "30140-071",
                    "logradouro": "Avenida Afonso Pena",
                    "complemento": "de 1 a 999",
                    "unidade": "",
                    "bairro": "Centro",
                    "localidade": "Belo Horizonte",
                    "uf": "MG",
                    "estado": "Minas Gerais",
                    "regiao": "Sudeste",
                    "ibge": "3106200",
                    "gia": "",
                    "ddd": "31",
                    "siafi": "4123",
                },
            )
        )

        # When
        response = get_address("30140-071")

        # Then
        assert response.json() == {
            "zip": "30140071",
            "street": "Avenida Afonso Pena",
            "complement": "de 1 a 999",
            "unit": "",
            "neighborhood": "Centro",
            "city": "Belo Horizonte",
            "state": "MG",
            "state_name": "Minas Gerais",
            "region": "Sudeste",
            "ibge_code": "3106200",
            "area_code": "31",
        }

    def test_city_wide_zip_is_success(self, viacep: ViaCepGetSpy) -> None:
        """CEP único de cidade, sem rua nem bairro, é 200 com esses campos vazios."""
        # Given
        viacep.enqueue(
            ViaCepResponse(
                200,
                {
                    "cep": "12400-000",
                    "logradouro": "",
                    "complemento": "",
                    "unidade": "",
                    "bairro": "",
                    "localidade": "Pindamonhangaba",
                    "uf": "SP",
                    "estado": "São Paulo",
                    "regiao": "Sudeste",
                    "ibge": "3538006",
                    "gia": "",
                    "ddd": "12",
                    "siafi": "6945",
                },
            )
        )

        # When
        response = get_address("12400000")

        # Then
        assert (response.status_code, response.json()) == (
            200,
            {
                "zip": "12400000",
                "street": "",
                "complement": "",
                "unit": "",
                "neighborhood": "",
                "city": "Pindamonhangaba",
                "state": "SP",
                "state_name": "São Paulo",
                "region": "Sudeste",
                "ibge_code": "3538006",
                "area_code": "12",
            },
        )

    def test_extra_viacep_fields_are_not_leaked(self, viacep: ViaCepGetSpy) -> None:
        """`gia`, `siafi`, `cep` e qualquer campo novo do ViaCEP ficam fora da resposta."""
        # Given
        viacep.enqueue(
            ViaCepResponse(200, SE_BODY | {"latitude": "-23.55", "longitude": "-46.63"})
        )

        # When
        keys = set(get_address("01001000").json())

        # Then
        assert keys == set(SE_RESPONSE)

    def test_works_without_the_sheet_connected(self, viacep: ViaCepGetSpy) -> None:
        """A planilha não está conectada e a consulta de CEP responde mesmo assim."""
        # Given
        assert data_source.is_ready() is False

        # When
        response = get_address("01001000")

        # Then
        assert (response.status_code, response.json()) == (200, SE_RESPONSE)


class TestAddressRouteErrors:
    @pytest.mark.parametrize(
        "zip_code", ["0100100", "010010000", "abcdefgh", "01001-00a"]
    )
    def test_malformed_zip_is_422_without_calling_viacep(
        self, viacep: ViaCepGetSpy, zip_code: str
    ) -> None:
        """7 dígitos, 9 dígitos, só letras, letra no meio: CP01 e nenhuma chamada externa."""
        # When
        response = get_address(zip_code)

        # Then
        assert (response.status_code, response.json()["code"]) == (422, "CP01")
        assert viacep.calls == []

    @pytest.mark.parametrize("zip_code", ["01001%2F000", "01001/000"])
    def test_slash_in_zip_is_422(self, viacep: ViaCepGetSpy, zip_code: str) -> None:
        """Barra é um caractere inválido como outro qualquer: CP01, não erro de servidor."""
        # When
        response = get_address(zip_code)

        # Then
        assert (response.status_code, response.json()["code"]) == (422, "CP01")
        assert viacep.calls == []

    def test_invalid_zip_body(self, viacep: ViaCepGetSpy) -> None:
        """O corpo do CP01 traz código e as duas mensagens."""
        # When
        response = get_address("0100100")

        # Then
        assert response.json() == {
            "code": "CP01",
            "user_message": "CEP inválido. Confira os 8 dígitos.",
            "dev_message": "Zip code must have exactly 8 digits.",
        }

    def test_zip_not_found(self, viacep: ViaCepGetSpy) -> None:
        """O ViaCEP real manda 200 com `"erro": "true"`; a rota responde 404 CP02 com os textos fixos."""
        # Given
        viacep.enqueue(ViaCepResponse(200, {"erro": "true"}))

        # When
        response = get_address("99999-999")

        # Then
        assert response.status_code == 404
        assert response.json() == {
            "code": "CP02",
            "user_message": "CEP não encontrado.",
            "dev_message": "ViaCEP has no address for this zip code.",
        }

    @pytest.mark.parametrize(
        "outcome",
        [
            requests.exceptions.ConnectionError("recusou"),
            requests.exceptions.ReadTimeout("lento"),
            ViaCepResponse(503),
            ViaCepResponse(429),
            ViaCepResponse(200, invalid_json=True),
        ],
    )
    def test_viacep_unavailable(self, viacep: ViaCepGetSpy, outcome: object) -> None:
        """Qualquer falha do ViaCEP é 502 CP03 com a mensagem para a pessoa."""
        # Given
        viacep.enqueue(outcome)

        # When
        response = get_address("01001000")

        # Then
        body = response.json()
        assert response.status_code == 502
        assert (body["code"], body["user_message"]) == (
            "CP03",
            "Não foi possível consultar o CEP agora. Preencha o endereço à mão ou tente de novo.",
        )
        assert body["dev_message"].startswith(
            "ViaCEP unreachable, timed out or returned an unexpected response:"
        )


class TestAddressRouteState:
    def test_failure_is_not_retried(self, viacep: ViaCepGetSpy) -> None:
        """A primeira chamada falha e a segunda responderia certo: o ViaCEP recebe uma só."""
        # Given
        viacep.enqueue(ViaCepResponse(500))
        viacep.enqueue(ViaCepResponse(200))

        # When
        response = get_address("01001000")

        # Then
        assert response.status_code == 502
        assert len(viacep.calls) == 1

    def test_same_zip_is_queried_every_time(self, viacep: ViaCepGetSpy) -> None:
        """Sem cache: a rua que o ViaCEP devolve depois chega ao app na segunda consulta."""
        # Given
        viacep.enqueue(ViaCepResponse(200, SE_BODY | {"logradouro": "Rua A"}))
        viacep.enqueue(ViaCepResponse(200, SE_BODY | {"logradouro": "Rua B"}))

        # When
        first = get_address("01001000").json()["street"]
        second = get_address("01001000").json()["street"]

        # Then
        assert (first, second) == ("Rua A", "Rua B")
        assert len(viacep.calls) == 2

    def test_next_call_works_after_failure(self, viacep: ViaCepGetSpy) -> None:
        """Parte de uma consulta bem-sucedida, falha, e a seguinte responde 200 com o endereço."""
        # Given
        viacep.enqueue(ViaCepResponse(200, SE_BODY | {"logradouro": "Rua A"}))
        viacep.enqueue(requests.exceptions.ConnectionError("caiu"))
        viacep.enqueue(ViaCepResponse(200, SE_BODY | {"logradouro": "Rua C"}))

        # When
        results = [get_address("01001000") for _ in range(3)]

        # Then
        assert [r.status_code for r in results] == [200, 502, 200]
        assert results[2].json() == SE_RESPONSE | {"street": "Rua C"}

    def test_next_call_works_after_invalid_zip_and_not_found(
        self, viacep: ViaCepGetSpy
    ) -> None:
        """CP01 e CP02 também não deixam nada preso."""
        # Given
        viacep.enqueue(ViaCepResponse(200, {"erro": "true"}))

        # When
        codes = [
            get_address("0100100").status_code,
            get_address("99999999").status_code,
        ]
        last = get_address("01001000")

        # Then
        assert codes == [422, 404]
        assert (last.status_code, last.json()) == (200, SE_RESPONSE)
