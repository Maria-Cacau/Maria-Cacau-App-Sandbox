"""`ErrorMapper.from_response`: o erro do backend chega à tela com o mesmo código e a mesma mensagem.

Cenários:
- corpo estruturado: código, mensagem do usuário e mensagem técnica iguais às do backend;
- corpo JSON com campos faltando: cada campo ausente cai no seu padrão, os presentes são mantidos;
- corpo que não é JSON (vazio, HTML): erro genérico `HTTP<status>`.

Fora deste arquivo: a montagem do corpo no backend (`test_server.py`, `test_mapper.py`).
"""

import pytest

from maria_cacau.core.network import HTTPResponse, HTTPResponseError
from maria_cacau.features._shared.error_mapper import ErrorMapper


def failure(status: int, body: bytes) -> HTTPResponseError:
    return HTTPResponseError(status, HTTPResponse(status, {}, body))


class TestErrorMapperFromResponse:
    @pytest.mark.parametrize(
        ("body", "code", "user", "dev"),
        [
            (b'{"code": "DS10", "user_message": "Planilha n\\u00e3o encontrada.", "dev_message": "Spreadsheet not found."}',
             "DS10", "Planilha não encontrada.", "Spreadsheet not found."),
            (b'{"code": "DS14", "user_message": "Limite.", "dev_message": "Quota."}', "DS14", "Limite.", "Quota."),
        ],
    )
    def test_structured_body_keeps_code_and_messages(self, body: bytes, code: str, user: str, dev: str) -> None:
        """Os três campos do backend chegam intactos, qualquer que seja o conteúdo."""
        # Given
        error = failure(404, body)

        # When
        model = ErrorMapper.from_response(error)

        # Then
        assert (model.code, model.user_message, model.dev_message) == (code, user, dev)

    def test_empty_json_object_uses_defaults(self) -> None:
        """JSON sem campos: código `NET`, mensagem genérica e `HTTP <status>` no detalhe."""
        # Given
        error = failure(502, b"{}")

        # When
        model = ErrorMapper.from_response(error)

        # Then
        assert (model.code, model.user_message, model.dev_message) == ("NET", "Erro inesperado.", "HTTP 502")

    @pytest.mark.parametrize(
        ("body", "expected"),
        [
            (b'{"user_message": "U", "dev_message": "D"}', ("NET", "U", "D")),
            (b'{"code": "C", "dev_message": "D"}', ("C", "Erro inesperado.", "D")),
            (b'{"code": "C", "user_message": "U"}', ("C", "U", "HTTP 500")),
        ],
    )
    def test_each_missing_field_falls_back_alone(self, body: bytes, expected: tuple) -> None:
        """Um campo ausente não apaga os outros dois."""
        # Given
        error = failure(500, body)

        # When
        model = ErrorMapper.from_response(error)

        # Then
        assert (model.code, model.user_message, model.dev_message) == expected

    @pytest.mark.parametrize(("status", "body"), [(500, b""), (502, b"<html>Bad Gateway</html>"), (404, b"not json")])
    def test_unstructured_body_becomes_generic_http_error(self, status: int, body: bytes) -> None:
        """Sem JSON, o usuário recebe a mensagem genérica e o código leva o status."""
        # Given
        error = failure(status, body)

        # When
        model = ErrorMapper.from_response(error)

        # Then
        assert model.code == f"HTTP{status}"
        assert model.user_message == "Erro ao buscar os dados. Tente novamente."

    @pytest.mark.parametrize("body", [b"[]", b'"erro"', b"null", b"42"])
    def test_json_that_is_not_an_object_becomes_generic_http_error(self, body: bytes) -> None:
        """JSON válido que não é um objeto também é corpo não estruturado."""
        # Given
        error = failure(500, body)

        # When
        model = ErrorMapper.from_response(error)

        # Then
        assert model.code == "HTTP500"
        assert model.user_message == "Erro ao buscar os dados. Tente novamente."
