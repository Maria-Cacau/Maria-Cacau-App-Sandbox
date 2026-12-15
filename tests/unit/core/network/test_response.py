"""`HTTPResponse`: sucesso por faixa de status e decodificação do corpo.

Cenários:
- `is_success` nas bordas da faixa 2xx: 199, 200, 299, 300 e erros comuns;
- `json()` devolve o objeto do corpo; corpo vazio ou não-JSON levanta `ValueError`.

Fora deste arquivo: o que o chamador faz com a resposta de erro (`test_api.py`).
"""

import pytest

from maria_cacau.core.network import HTTPResponse


def response(status_code: int = 200, body: bytes = b"") -> HTTPResponse:
    return HTTPResponse(status_code=status_code, headers={}, body=body)


class TestHTTPResponse:
    @pytest.mark.parametrize(
        ("status", "success"),
        [(100, False), (199, False), (200, True), (201, True), (204, True), (299, True),
         (300, False), (302, False), (400, False), (404, False), (500, False), (-200, False)],
    )
    def test_is_success_only_for_2xx(self, status: int, success: bool) -> None:
        """Só a faixa 200 a 299 é sucesso."""
        # Given / When / Then
        assert response(status).is_success is success

    @pytest.mark.parametrize(
        ("body", "expected"),
        [(b'{"a": 1}', {"a": 1}), ('{"nome": "João"}'.encode(), {"nome": "João"})],
    )
    def test_json_decodes_body(self, body: bytes, expected: dict) -> None:
        """O corpo em bytes vira o objeto, com acentos preservados."""
        # Given / When / Then
        assert response(body=body).json() == expected

    @pytest.mark.parametrize("body", [b"", b"<html>erro</html>"])
    def test_json_of_non_json_body_raises_value_error(self, body: bytes) -> None:
        """Corpo vazio ou que não é JSON levanta `ValueError`, que o mapeador de erros trata."""
        # Given / When / Then
        with pytest.raises(ValueError):
            response(body=body).json()
