"""`normalize_decimal`: número brasileiro para o formato inglês.

Cenários:
- vírgula decimal vira ponto; ponto de milhar sai (um ou mais);
- inteiro e vazio ficam como estão.
"""

import pytest

from maria_cacau_backend.utils import normalize_decimal


class TestNormalizeDecimal:
    @pytest.mark.parametrize(
        ("raw", "expected"),
        [
            ("99,90", "99.90"),
            ("1.234,56", "1234.56"),
            ("1.234.567,8", "1234567.8"),
            ("100", "100"),
            ("0,00", "0.00"),
            ("", ""),
        ],
    )
    def test_brazilian_to_english_format(self, raw: str, expected: str) -> None:
        """O total da planilha vem como `1.234,56` e precisa virar número."""
        # Given / When
        value = normalize_decimal(raw)

        # Then
        assert value == expected
