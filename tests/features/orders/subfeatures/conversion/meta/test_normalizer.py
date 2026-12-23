"""`build_user_data`: bloco `user_data` da Meta, com hash SHA-256.

Cenários:
- pedido completo: cada campo normalizado e com hash (e-mail minúsculo, telefone com 55, nome sem
  acento, CEP só dígitos, cidade sem UF, país `br`);
- nome: primeiro nome e resto como sobrenome; uma palavra só não gera sobrenome;
- UF: o CEP decide, a UF digitada na cidade só vale sem CEP válido;
- campo vazio, só com espaços ou ausente nunca é enviado (nem o hash de texto vazio).

Fora deste arquivo: as funções de `backend/utils` (têm os próprios testes).
"""

import hashlib

import pytest

from maria_cacau_backend.data_source import SheetCols
from maria_cacau_backend.features.orders.subfeatures.conversion.meta import (
    build_user_data,
)


def sha(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def user_order(**cells: str) -> dict[str, str]:
    return {
        SheetCols.CUSTOMER_EMAIL: "cliente@example.com",
        SheetCols.CUSTOMER_PHONE: "11 90000-0001",
        SheetCols.CUSTOMER_NAME: "Maria Silva",
        SheetCols.ADDRESS_ZIP: "01310-100",
        SheetCols.ADDRESS_CITY: "São Paulo - SP",
        **cells,
    }


class TestBuildUserData:
    def test_complete_order_hashes_every_field(self) -> None:
        """Cada dado vai normalizado e com hash, sob o nome de campo que a Meta espera."""
        # Given
        order = user_order()

        # When
        data = build_user_data(order)

        # Then
        assert data == {
            "em": sha("cliente@example.com"),
            "ph": sha("5511900000001"),
            "fn": sha("maria"),
            "ln": sha("silva"),
            "zp": sha("01310100"),
            "ct": sha("saopaulo"),
            "st": sha("sp"),
            "country": sha("br"),
        }

    @pytest.mark.parametrize("raw", ["Cliente@Example.COM", "  cliente@example.com  "])
    def test_email_is_lowercase_and_trimmed(self, raw: str) -> None:
        """O mesmo e-mail digitado de outro jeito gera o mesmo hash."""
        # Given
        order = user_order(**{SheetCols.CUSTOMER_EMAIL: raw})

        # When
        data = build_user_data(order)

        # Then
        assert data["em"] == sha("cliente@example.com")

    @pytest.mark.parametrize(
        ("name", "first", "last"),
        [
            ("José Conceição", "jose", "conceicao"),
            ("MARIA SILVA", "maria", "silva"),
            ("Maria da Silva", "maria", "da silva"),
        ],
    )
    def test_name_is_first_word_and_the_rest(
        self, name: str, first: str, last: str
    ) -> None:
        """Nome sem acento e minúsculo; tudo depois do 1º espaço é o sobrenome."""
        # Given
        order = user_order(**{SheetCols.CUSTOMER_NAME: name})

        # When
        data = build_user_data(order)

        # Then
        assert (data["fn"], data["ln"]) == (sha(first), sha(last))

    def test_single_word_name_has_no_last_name(self) -> None:
        """Sem sobrenome o campo `ln` não vai."""
        # Given
        order = user_order(**{SheetCols.CUSTOMER_NAME: "Maria"})

        # When
        data = build_user_data(order)

        # Then
        assert data["fn"] == sha("maria")
        assert "ln" not in data

    def test_zip_state_wins_over_typed_state(self) -> None:
        """CEP de São Paulo e cidade digitada como RJ: vale o estado do CEP."""
        # Given
        order = user_order(**{SheetCols.ADDRESS_CITY: "Rio de Janeiro - RJ"})

        # When
        data = build_user_data(order)

        # Then
        assert data["st"] == sha("sp")
        assert data["ct"] == sha("riodejaneiro")

    @pytest.mark.parametrize("zip_code", ["", "0131", "abc"])
    def test_typed_state_is_used_without_a_valid_zip(self, zip_code: str) -> None:
        """Sem CEP que dê estado, a UF digitada na cidade entra."""
        # Given
        order = user_order(
            **{
                SheetCols.ADDRESS_ZIP: zip_code,
                SheetCols.ADDRESS_CITY: "Rio de Janeiro - RJ",
            }
        )

        # When
        data = build_user_data(order)

        # Then
        assert data["st"] == sha("rj")

    def test_state_by_full_name_without_zip(self) -> None:
        """Estado por extenso na cidade também vira sigla."""
        # Given
        order = user_order(
            **{
                SheetCols.ADDRESS_ZIP: "",
                SheetCols.ADDRESS_CITY: "Manhuaçu - Minas Gerais",
            }
        )

        # When
        data = build_user_data(order)

        # Then
        assert data["st"] == sha("mg")
        assert data["ct"] == sha("manhuacu")

    def test_no_state_without_zip_and_without_typed_state(self) -> None:
        """Sem CEP e sem UF digitada o estado não é enviado."""
        # Given
        order = user_order(
            **{SheetCols.ADDRESS_ZIP: "", SheetCols.ADDRESS_CITY: "São Paulo"}
        )

        # When
        data = build_user_data(order)

        # Then
        assert "st" not in data

    @pytest.mark.parametrize(
        ("column", "key"),
        [
            (SheetCols.CUSTOMER_EMAIL, "em"),
            (SheetCols.CUSTOMER_PHONE, "ph"),
            (SheetCols.CUSTOMER_NAME, "fn"),
            (SheetCols.ADDRESS_ZIP, "zp"),
            (SheetCols.ADDRESS_CITY, "ct"),
        ],
    )
    @pytest.mark.parametrize("empty", ["", "   "])
    def test_empty_field_is_never_sent(
        self, column: SheetCols, key: str, empty: str
    ) -> None:
        """Campo vazio sai do bloco; mandar o hash de texto vazio contaminaria a correspondência."""
        # Given
        order = user_order(**{column: empty})

        # When
        data = build_user_data(order)

        # Then
        assert key not in data
        assert sha("") not in data.values()

    def test_missing_columns_leave_only_the_country(self) -> None:
        """Pedido sem nenhuma coluna de contato manda só o país."""
        # Given / When
        data = build_user_data({})

        # Then
        assert data == {"country": sha("br")}

    @pytest.mark.parametrize("phone", ["sem telefone", "55", "+55", "+55 "])
    def test_phone_without_a_number_is_not_sent(self, phone: str) -> None:
        """Telefone sem número, mesmo com o código do país digitado, não vai como `5555`."""
        # Given
        order = user_order(**{SheetCols.CUSTOMER_PHONE: phone})

        # When
        data = build_user_data(order)

        # Then
        assert "ph" not in data

    def test_double_space_does_not_leak_into_the_last_name(self) -> None:
        """Dois espaços entre os nomes não mudam o sobrenome enviado."""
        # Given
        order = user_order(**{SheetCols.CUSTOMER_NAME: "Maria  Silva"})

        # When
        data = build_user_data(order)

        # Then
        assert data["ln"] == sha("silva")
