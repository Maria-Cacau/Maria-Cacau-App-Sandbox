"""`strip_accents`: remove os acentos e mantém o resto.

Cenários:
- acentos, cedilha e til saem; maiúsculas e espaços ficam;
- texto sem acento e vazio voltam iguais.
"""

import pytest

from maria_cacau_backend.utils import strip_accents


class TestStripAccents:
    @pytest.mark.parametrize(
        ("raw", "expected"),
        [
            ("João", "Joao"),
            ("Conceição Ünal", "Conceicao Unal"),
            ("ÁÉÍÓÚ àèìòù âêô ãõ", "AEIOU aeiou aeo ao"),
            ("Maria", "Maria"),
            ("", ""),
        ],
    )
    def test_removes_only_the_accents(self, raw: str, expected: str) -> None:
        """A Meta compara o nome sem acento; o resto do texto não muda."""
        # Given / When
        text = strip_accents(raw)

        # Then
        assert text == expected
