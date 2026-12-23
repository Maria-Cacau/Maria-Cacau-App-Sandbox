"""`HTTPResponse`: leitura da resposta que o back devolve ao app.

Cenários:
- `is_success`: só o intervalo 200-299; 199 e 300 ficam de fora, 200 e 299 dentro, e 404 e 500 não valem;
- `json`: o corpo em bytes vira o objeto, com acentos preservados.

Fora deste arquivo: o conteúdo de cada resposta (testes de cada rota) e `HTTPRequest`, que só guarda dados.
"""

import pytest

from maria_cacau_backend import HTTPResponse


class TestHTTPResponseIsSuccess:
    @pytest.mark.parametrize(
        ("status", "expected"),
        [
            (199, False),
            (200, True),
            (204, True),
            (299, True),
            (300, False),
            (404, False),
            (500, False),
        ],
    )
    def test_only_2xx_is_success(self, status: int, expected: bool) -> None:
        """Sucesso é 200 até 299, as duas pontas incluídas."""
        # Given
        response = HTTPResponse(status_code=status, headers={}, body=b"")

        # When
        result = response.is_success

        # Then
        assert result is expected


class TestHTTPResponseJson:
    def test_body_is_decoded(self) -> None:
        """O corpo em bytes vira o objeto, com acento preservado."""
        # Given
        body = '{"cidade": "São Paulo", "total": 25}'.encode()
        response = HTTPResponse(status_code=200, headers={}, body=body)

        # When
        result = response.json()

        # Then
        assert result == {"cidade": "São Paulo", "total": 25}

    def test_other_body_gives_other_object(self) -> None:
        """O resultado acompanha o corpo, não um valor fixo."""
        # Given
        response = HTTPResponse(status_code=200, headers={}, body=b'{"a": [1, 2]}')

        # When
        result = response.json()

        # Then
        assert result == {"a": [1, 2]}
