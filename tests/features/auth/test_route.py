"""Rotas de autenticação: `POST /auth` e `DELETE /auth`.

Cenários:
- `POST /auth` entrega ao serviço as credenciais e o id da planilha do corpo e responde 201 sem corpo;
- corpo sem planilha entrega `None` no lugar; objeto vazio entrega `None` nos dois; corpo ausente também.
- `DELETE /auth` chama a desconexão e responde 204;
- falha do serviço responde o status do erro;
- a rota funciona com a fonte de dados ainda não configurada (é ela que configura).

Fora deste arquivo: o que o serviço faz com as credenciais e o texto dos erros.
"""

import pytest

from maria_cacau_backend import Environment, HTTPMethod, HTTPRequest
from maria_cacau_backend._server import BackendServer
from maria_cacau_backend.data_source.errors._errors import CredentialsFormatError
from maria_cacau_backend.features.auth import route
from tests.mocks.network import CallSpy


def post_auth(body: dict | None):
    return BackendServer(Environment.TEST).execute(
        HTTPRequest(path="/auth", method=HTTPMethod.POST, body=body)
    )


class TestAuthRoute:
    @pytest.mark.parametrize(
        ("credentials", "sheet_id"),
        [
            ({"client_email": "a@b.c"}, "sheet-1"),
            ({"client_email": "x@y.z"}, "sheet-2"),
        ],
    )
    def test_connect_passes_body_to_service(
        self, monkeypatch, credentials: dict, sheet_id: str
    ) -> None:
        """Credenciais e id chegam ao serviço como vieram, e a resposta é 201 sem corpo."""
        # Given
        spy = CallSpy()
        monkeypatch.setattr(route, "_service", spy)

        # When
        response = post_auth({"credentials": credentials, "sheet_id": sheet_id})

        # Then
        assert spy.calls == [("connect", (credentials, sheet_id))]
        assert (response.status_code, response.body) == (201, b"")

    def test_connect_without_sheet_passes_none(self, monkeypatch) -> None:
        """Só credenciais: o id da planilha chega vazio."""
        # Given
        spy = CallSpy()
        monkeypatch.setattr(route, "_service", spy)

        # When
        response = post_auth({"credentials": {"a": 1}})

        # Then
        assert spy.calls == [("connect", ({"a": 1}, None))]
        assert response.status_code == 201

    def test_connect_with_empty_object_passes_none_for_both(self, monkeypatch) -> None:
        """Objeto vazio: o serviço decide e recebe vazio nos dois campos."""
        # Given
        spy = CallSpy()
        monkeypatch.setattr(route, "_service", spy)

        # When
        post_auth({})

        # Then
        assert spy.calls == [("connect", (None, None))]

    def test_connect_without_body_passes_none_for_both(self, monkeypatch) -> None:
        """Sem corpo nenhum, o serviço decide: recebe vazio nos dois campos."""
        # Given
        spy = CallSpy()
        monkeypatch.setattr(route, "_service", spy)

        # When
        post_auth(None)

        # Then
        assert spy.calls == [("connect", (None, None))]

    def test_disconnect_answers_204(self, monkeypatch) -> None:
        """Desconectar chama o serviço e responde 204 sem corpo."""
        # Given
        spy = CallSpy()
        monkeypatch.setattr(route, "_service", spy)

        # When
        response = BackendServer(Environment.TEST).execute(
            HTTPRequest(path="/auth", method=HTTPMethod.DELETE)
        )

        # Then
        assert spy.calls == [("disconnect", ())]
        assert (response.status_code, response.body) == (204, b"")

    def test_service_failure_answers_error_status(self, monkeypatch) -> None:
        """Credencial inválida recusada pelo serviço responde 422 com o código do erro."""
        # Given
        monkeypatch.setattr(route, "_service", CallSpy(error=CredentialsFormatError()))

        # When
        response = post_auth({"credentials": {}})

        # Then
        assert (response.status_code, response.json()["code"]) == (422, "DS04")
