"""`AddressService` e `AddressMapper`: validação do CEP, normalização e montagem do endereço.

Cenários:
- formatos aceitos: dígitos, hífen, ponto e espaço, em qualquer posição; o ViaCEP recebe só os 8 dígitos;
- CEP recusado (`InvalidZipError`) sem consultar o ViaCEP: letra, outro caractere, tamanho diferente de 8
  depois de tirar os separadores, vazio e só separadores; cada motivo sozinho;
- montagem: cada campo vem da sua chave do ViaCEP, `zip` são os dígitos pedidos, ausente ou nulo vira `""`,
  número vira texto, CEP geral de cidade mantém rua e bairro vazios;
- resposta: o mapper devolve exatamente os 11 campos, sem `gia` nem `siafi`.

Fora deste arquivo: URL, timeout, retry e leitura da resposta do ViaCEP (repository) e status HTTP (route).
"""

import pytest

from maria_cacau_backend.features.address.errors import InvalidZipError
from maria_cacau_backend.features.address.models import ZipAddress
from maria_cacau_backend.features.address.service import AddressMapper, AddressService
from tests.mocks.viacep import SE_BODY, ViaCepGetSpy, ViaCepResponse


class TestAddressServiceZip:
    @pytest.mark.parametrize(
        ("raw", "digits"),
        [
            ("01001000", "01001000"),
            ("01001-000", "01001000"),
            ("01.001 000", "01001000"),
            ("01.001-000", "01001000"),
            ("0 1 0 0 1 0 0 0", "01001000"),
            ("13083-970", "13083970"),
            (" 13083970 ", "13083970"),
            ("-1.3.0.8.3.9.7.0", "13083970"),
        ],
    )
    def test_accepted_formats_query_only_the_digits(
        self, viacep: ViaCepGetSpy, raw: str, digits: str
    ) -> None:
        """Separadores saem; o ViaCEP é consultado com os 8 dígitos."""
        # Given
        service = AddressService()

        # When
        address = service.lookup(raw)

        # Then
        assert viacep.calls == [(f"https://viacep.com.br/ws/{digits}/json/", (5, 5))]
        assert address.zip == digits

    @pytest.mark.parametrize(
        "raw",
        [
            "abcdefgh",
            "01001000a",
            "a01001000",
            "0100a1000",
            "01001/000",
            "01001_000",
            "01001\t000",
            "01001000\n",
            "+01001000",
            "01001000x-",
            "\u0660\u0661\u0660\u0660\u0661\u0660\u0660\u0660",
        ],
    )
    def test_invalid_character_is_refused(self, viacep: ViaCepGetSpy, raw: str) -> None:
        """Letra ou qualquer caractere fora dos separadores recusa, mesmo com 8 dígitos no meio."""
        # When / Then
        with pytest.raises(InvalidZipError):
            AddressService().lookup(raw)
        assert viacep.calls == []

    @pytest.mark.parametrize(
        "raw",
        [
            "",
            "0100100",
            "010010000",
            "01001-00",
            "01.001.00",
            "0100100000",
            "........",
            "- - -",
            "1",
        ],
    )
    def test_wrong_length_is_refused(self, viacep: ViaCepGetSpy, raw: str) -> None:
        """Só caracteres permitidos, mas o total de dígitos não é 8."""
        # When / Then
        with pytest.raises(InvalidZipError):
            AddressService().lookup(raw)
        assert viacep.calls == []


class TestAddressServiceAddress:
    def test_each_field_comes_from_its_own_key(self, viacep: ViaCepGetSpy) -> None:
        """Valores distintos em cada chave: nenhum campo troca de lugar."""
        # Given
        viacep.enqueue(
            ViaCepResponse(
                200,
                {
                    "cep": "13083-970",
                    "logradouro": "Rua Sérgio Buarque",
                    "complemento": "até 99",
                    "unidade": "Bloco 7",
                    "bairro": "Cidade Universitária",
                    "localidade": "Campinas",
                    "uf": "SP",
                    "estado": "Estado de São Paulo",
                    "regiao": "Região Sudeste",
                    "ibge": "3509502",
                    "gia": "2446",
                    "ddd": "19",
                    "siafi": "6291",
                },
            )
        )

        # When
        address = AddressService().lookup("13083-970")

        # Then
        assert address == ZipAddress(
            zip="13083970",
            street="Rua Sérgio Buarque",
            complement="até 99",
            unit="Bloco 7",
            neighborhood="Cidade Universitária",
            city="Campinas",
            state="SP",
            state_name="Estado de São Paulo",
            region="Região Sudeste",
            ibge_code="3509502",
            area_code="19",
        )

    def test_zip_comes_from_the_request_digits(self, viacep: ViaCepGetSpy) -> None:
        """O `zip` é o pedido sem hífen, mesmo quando o corpo traz o `cep` com hífen."""
        # When
        address = AddressService().lookup("01001-000")

        # Then
        assert (SE_BODY["cep"], address.zip) == ("01001-000", "01001000")

    @pytest.mark.parametrize(
        "body",
        [
            {"localidade": "Campinas", "uf": "SP"},
            dict.fromkeys(SE_BODY) | {"localidade": "Campinas", "uf": "SP"},
        ],
    )
    def test_missing_or_null_fields_become_empty_text(
        self, viacep: ViaCepGetSpy, body: dict
    ) -> None:
        """Chave ausente e valor nulo viram `""`, nunca `None` nem `"None"`."""
        # Given
        viacep.enqueue(ViaCepResponse(200, body))

        # When
        address = AddressService().lookup("13083970")

        # Then
        assert address == ZipAddress(
            zip="13083970",
            street="",
            complement="",
            unit="",
            neighborhood="",
            city="Campinas",
            state="SP",
            state_name="",
            region="",
            ibge_code="",
            area_code="",
        )

    def test_numbers_become_text(self, viacep: ViaCepGetSpy) -> None:
        """IBGE e DDD que o ViaCEP mande como número saem como texto."""
        # Given
        viacep.enqueue(
            ViaCepResponse(
                200, {"localidade": "Campinas", "uf": "SP", "ibge": 3509502, "ddd": 19}
            )
        )

        # When
        address = AddressService().lookup("13083970")

        # Then
        assert (address.ibge_code, address.area_code) == ("3509502", "19")

    def test_city_wide_zip_keeps_street_and_neighborhood_empty(
        self, viacep: ViaCepGetSpy
    ) -> None:
        """CEP geral de cidade é endereço válido, com os campos de rua vazios e os demais preenchidos."""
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
        address = AddressService().lookup("12400000")

        # Then
        assert address == ZipAddress(
            zip="12400000",
            street="",
            complement="",
            unit="",
            neighborhood="",
            city="Pindamonhangaba",
            state="SP",
            state_name="São Paulo",
            region="Sudeste",
            ibge_code="3538006",
            area_code="12",
        )


class TestAddressMapper:
    def test_response_has_exactly_the_eleven_fields(self) -> None:
        """Nada de `gia`, `siafi`, `cep` ou coordenadas: só os campos do contrato, todos texto."""
        # Given
        address = ZipAddress(
            zip="01001000",
            street="Praça da Sé",
            complement="lado ímpar",
            unit="U1",
            neighborhood="Sé",
            city="São Paulo",
            state="SP",
            state_name="São Paulo",
            region="Sudeste",
            ibge_code="3550308",
            area_code="11",
        )

        # When
        response = AddressMapper.to_response(address)

        # Then
        assert response == {
            "zip": "01001000",
            "street": "Praça da Sé",
            "complement": "lado ímpar",
            "unit": "U1",
            "neighborhood": "Sé",
            "city": "São Paulo",
            "state": "SP",
            "state_name": "São Paulo",
            "region": "Sudeste",
            "ibge_code": "3550308",
            "area_code": "11",
        }
