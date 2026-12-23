"""`normalize_phone`: só dígitos, com o código do país.

Cenários:
- formatação (espaços, hífen, parênteses, +) removida;
- número sem o 55 ganha o 55; número com o 55 não ganha de novo;
- nunca acrescenta o nono dígito;
- começando com 55, o tamanho decide: 12 e 13 dígitos já têm o código do país, 10, 11 e 14 não;
- sem número (vazio, sem dígitos, só o código do país) devolve vazio.

Fora deste arquivo: o telefone vazio fora do `user_data` (normalizer da Meta).
"""

import pytest

from maria_cacau_backend.utils import normalize_phone


class TestNormalizePhone:
    @pytest.mark.parametrize(
        ("raw", "expected"),
        [
            ("11 90000-0001", "5511900000001"),
            ("(11) 90000-0001", "5511900000001"),
            ("+55 11 90000-0001", "5511900000001"),
            ("5511900000001", "5511900000001"),
            ("11900000001", "5511900000001"),
            ("51 99999-0000", "5551999990000"),
            ("+55 54 99999-0000", "5554999990000"),
        ],
    )
    def test_digits_with_country_code(self, raw: str, expected: str) -> None:
        """A Meta pede só dígitos e com o código do país."""
        # Given / When
        phone = normalize_phone(raw)

        # Then
        assert phone == expected

    @pytest.mark.parametrize(
        ("raw", "expected"),
        [
            ("11 8888-7777", "551188887777"),
            ("31 9999-8888", "553199998888"),
        ],
    )
    def test_never_adds_the_ninth_digit(self, raw: str, expected: str) -> None:
        """Número fixo ou de DDD sem nono dígito fica como está registrado."""
        # Given / When
        phone = normalize_phone(raw)

        # Then
        assert phone == expected

    @pytest.mark.parametrize(
        "raw", ["", "   ", "sem telefone", "55", "+55", "+55 ", "(55)"]
    )
    def test_without_a_number_the_result_is_empty(self, raw: str) -> None:
        """Sem dígito algum, ou só com o código do país, não há número a devolver."""
        # Given / When
        phone = normalize_phone(raw)

        # Then
        assert phone == ""

    @pytest.mark.parametrize(
        ("raw", "expected"),
        [
            ("5599990000", "555599990000"),
            ("55999990000", "5555999990000"),
            ("551199990000", "551199990000"),
            ("5511999990000", "5511999990000"),
            ("55119999900001", "5555119999900001"),
        ],
    )
    def test_length_decides_whether_55_is_the_country_code(
        self, raw: str, expected: str
    ) -> None:
        """Começando com 55, só 12 ou 13 dígitos já trazem o código do país; 10, 11 e 14 ganham outro 55."""
        # Given / When
        phone = normalize_phone(raw)

        # Then
        assert phone == expected

    def test_area_code_55_still_gets_the_country_code(self) -> None:
        """Cliente do DDD 55 sem o código do país precisa ganhar o 55 na frente."""
        # Given / When
        phone = normalize_phone("(55) 99999-0000")

        # Then
        assert phone == "5555999990000"
